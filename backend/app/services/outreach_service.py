import logging
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.user import User
from app.models.profile import UserProfile, ProfileSkill
from app.models.recruiter import Recruiter, OutreachMessage
from app.models.job import JobPosting
from app.models.application import Application
from app.models.audit import AuditLog
from app.services.llm_provider import llm_service
from app.services.candidate_identity import build_candidate_identity, format_signature_block
from app.services.email_composer_service import (
    compose_application_email,
    compose_application_email_sync,
    detect_role_track,
    _select_track_evidence,
)
from app.config import settings

logger = logging.getLogger(__name__)

class OutreachService:
    async def generate_outreach_draft(
        self,
        db: AsyncSession,
        user: User,
        profile: UserProfile,
        recruiter: Recruiter,
        channel: str = "email",
        custom_instructions: Optional[str] = None
    ) -> OutreachMessage:
        """
        Drafts a tailored message to a recruiter or hiring manager based on candidate's real profile
        and the job opportunity.
        """
        job_title = "Cloud / DevOps Engineer"
        job_desc = ""
        if recruiter.job_id:
            job_query = select(JobPosting).where(JobPosting.id == recruiter.job_id)
            job = (await db.execute(job_query)).scalars().first()
            if job:
                job_title = job.title
                job_desc = job.description_raw[:1000]

        # Explicit query for skills to avoid MissingGreenlet
        skills_query = select(ProfileSkill).where(ProfileSkill.profile_id == profile.id)
        skills_list = [s.name for s in (await db.execute(skills_query)).scalars().all()[:8]]
        if not skills_list:
            skills_list = ["AWS", "Linux", "Docker", "CI/CD", "Bash"]
        
        system_prompt = (
            "You are an executive talent communications assistant. "
            "Draft a professional, compelling, and genuine outreach message. "
            "Rules: "
            "1. Do not invent skills or companies not present in the candidate profile. "
            "2. Be concise, polite, and respectful of the recruiter's time. "
            "3. If channel is 'linkedin_connection', keep it strictly under 280 characters. "
            "4. Highlight candidate's Linux, AWS, and DevOps strengths."
        )
        
        prompt = f"""
        Draft a personalized outreach message:
        Recruiter Name: {recruiter.full_name}
        Recruiter Title: {recruiter.title}
        Company: {recruiter.company_name}
        Target Opportunity: {job_title}
        Channel: {channel}
        
        Candidate Name: {user.full_name}
        Candidate Headline: {profile.headline}
        Candidate Core Skills: {', '.join(skills_list)}
        Custom Instructions: {custom_instructions or 'Standard outreach'}
        
        Output format in JSON:
        {{
            "subject": "Email subject or message heading",
            "body": "Personalized message text"
        }}
        """
        
        try:
            has_live_llm = bool(getattr(settings, "OPENAI_API_KEY", None) or getattr(settings, "ANTHROPIC_API_KEY", None))
            if not has_live_llm:
                raise RuntimeError("Use role-adaptive creative composer offline")
            res_json = await llm_service.generate_json(prompt, system_prompt)
            subject = res_json.get("subject", f"Regarding {job_title} - {user.full_name}")
            body = res_json.get("body", "")
        except Exception:
            subject, body = self._default_template(user, profile, recruiter, channel, job_title, job_desc)
            
        if not body or "alex sharma" in body.lower():
            subject, body = self._default_template(user, profile, recruiter, channel, job_title, job_desc)

        subject = " ".join(str(subject or "Career Inquiry").replace("\r", " ").replace("\n", " ").split()).strip()

        message = OutreachMessage(
            recruiter_id=recruiter.id,
            user_id=user.id,
            channel=channel,
            subject=subject,
            body=body.strip(),
            status="drafted",
            approval_status="pending_review"
        )
        db.add(message)
        await db.commit()
        await db.refresh(message)
        return message

    async def send_or_approve_outreach(
        self,
        db: AsyncSession,
        message: OutreachMessage,
        action: str = "approve"
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        
        if action == "reject":
            message.status = "failed"
            message.approval_status = "rejected"
            message.error_message = "Rejected by user."
            await db.commit()
            return {"status": "rejected", "message_id": message.id}
            
        if action in ("approve", "send"):
            message.approval_status = "approved"
            message.status = "sent"
            message.sent_at = now
            
            recruiter_query = select(Recruiter).where(Recruiter.id == message.recruiter_id)
            recruiter = (await db.execute(recruiter_query)).scalars().first()

            # Live SMTP dispatch if email channel
            if message.channel == "email" and recruiter and recruiter.email:
                try:
                    from app.models.audit import IntegrationConfig
                    from app.core.security import decrypt_credential
                    from app.services.email_service import email_service
                    import json
                    smtp_stmt = select(IntegrationConfig).where(IntegrationConfig.provider == f"smtp_{message.user_id}")
                    smtp_cfg = (await db.execute(smtp_stmt)).scalars().first()
                    if not smtp_cfg:
                        smtp_stmt_global = select(IntegrationConfig).where(IntegrationConfig.provider == "smtp")
                        smtp_cfg = (await db.execute(smtp_stmt_global)).scalars().first()

                    if smtp_cfg and smtp_cfg.encrypted_credentials and smtp_cfg.is_enabled:
                        cred = json.loads(decrypt_credential(smtp_cfg.encrypted_credentials))
                        email_service.send_email(
                            smtp_host=cred.get("smtp_host", "smtp.gmail.com"),
                            smtp_port=cred.get("smtp_port", 587),
                            username=cred["username"],
                            password=cred["password"],
                            to_email=recruiter.email,
                            subject=message.subject or "Career Inquiry",
                            body_text=message.body,
                            from_name=cred.get("from_name", "Candidate"),
                            use_tls=cred.get("use_tls", True),
                            use_ssl=cred.get("use_ssl", False)
                        )
                        logger.info(f"Outreach email dispatched via SMTP to {recruiter.email}")
                except Exception as e:
                    logger.error(f"Live SMTP outreach error: {e}")

            if recruiter and recruiter.job_id:
                app_query = select(Application).where(Application.job_id == recruiter.job_id, Application.user_id == message.user_id)
                app_record = (await db.execute(app_query)).scalars().first()
                if app_record:
                    app_record.status = "Recruiter_Contacted"
                    app_record.notes = (app_record.notes or "") + f" | Contacted {recruiter.full_name} via {message.channel} on {now.strftime('%Y-%m-%d')}."
                    
            audit = AuditLog(
                event_type="recruiter_outreach",
                user_id=message.user_id,
                entity_id=message.id,
                status="success",
                message=f"Dispatched {message.channel} outreach to {recruiter.full_name if recruiter else 'Recruiter'}.",
                details={"channel": message.channel, "subject": message.subject}
            )
            db.add(audit)
            await db.commit()
            await db.refresh(message)
            return {"status": "success", "message_id": message.id, "sent_at": now.isoformat()}
            
        return {"status": "pending"}

    def _default_template(
        self,
        user: User,
        profile: UserProfile,
        recruiter: Recruiter,
        channel: str,
        job_title: str,
        job_desc: str = "",
    ) -> tuple:
        identity = build_candidate_identity(
            user=user,
            profile=profile,
            experiences=list(getattr(profile, "experiences", None) or []),
            skills=list(getattr(profile, "skills", None) or []),
        )
        track = detect_role_track(job_title, job_desc)
        evidence = _select_track_evidence(track, identity, [])
        signature = format_signature_block(identity, role_subtitle=evidence["subtitle"])
        first_rec = (recruiter.full_name or "there").split()[0]

        if channel == "linkedin_connection":
            subject = "Connection Request"
            body = (
                f"Hi {first_rec}, I saw your team's work at {recruiter.company_name}. "
                f"With hands-on experience in {evidence['skill_str']}, I'd value connecting and staying in touch regarding {job_title} openings."
            )
            return subject, body[:295]
        elif channel == "follow_up":
            subject = f"Following up on {job_title} @ {recruiter.company_name} - {identity['full_name']}"
            body = (
                f"Hi {recruiter.full_name},\n\n"
                f"Hope your week is going well. Following up briefly on my application for the {job_title} role at {recruiter.company_name}.\n\n"
                f"{evidence['role_pitch']}\n\n"
                f"I would appreciate any update on the hiring timeline and am available at your convenience for a quick chat.\n\n"
                f"Best regards,\n{signature}"
            )
            return subject, body
        else:
            return compose_application_email_sync(
                identity=identity,
                job_title=job_title,
                company_name=recruiter.company_name or "your team",
                description=job_desc,
                recruiter_name=recruiter.full_name or "",
                channel_hint=channel,
            )

outreach_service = OutreachService()
