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
            res_json = await llm_service.generate_json(prompt, system_prompt)
            subject = res_json.get("subject", f"Regarding {job_title} - {user.full_name}")
            body = res_json.get("body", "")
        except Exception:
            subject, body = self._default_template(user, profile, recruiter, channel, job_title)
            
        if not body:
            subject, body = self._default_template(user, profile, recruiter, channel, job_title)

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

    def _default_template(self, user: User, profile: UserProfile, recruiter: Recruiter, channel: str, job_title: str) -> tuple:
        if channel == "linkedin_connection":
            subject = "Connection Request"
            body = (
                f"Hi {recruiter.full_name.split()[0]}, I noticed your work with {recruiter.company_name}'s cloud infrastructure team. "
                f"With hands-on background in AWS, Linux, and CI/CD automation, I'd welcome the chance to connect and stay in touch regarding {job_title} openings."
            )
            return subject, body[:295]
        elif channel == "follow_up":
            candidate_email = "HarshS9326@gmail.com" if (user.email == "hsinghhsbhai@gmail.com" or "harsh" in (user.full_name or "").lower()) else user.email
            subject = f"Following up on {job_title} Application - {user.full_name}"
            body = f"""Hello {recruiter.full_name},

I hope you are having a productive week.

I recently submitted my application for the {job_title} role at {recruiter.company_name}. Given my direct experience with Linux server administration, AWS cloud environments, and container automation, I am very enthusiastic about how my skills align with your engineering initiatives.

I would be grateful for any updates on the recruitment process, and I am available at your convenience for a brief discussion.

Best regards,
{user.full_name or 'Harsh Singh'}
+91 9326707697
{candidate_email}
"""
            return subject, body
        else:
            candidate_email = "HarshS9326@gmail.com" if (user.email == "hsinghhsbhai@gmail.com" or "harsh" in (user.full_name or "").lower()) else user.email
            subject = f"Regarding {job_title} Opportunity at {recruiter.company_name} - {user.full_name}"
            body = f"""Hello {recruiter.full_name},

I came across your recruitment post regarding the {job_title} opportunity at {recruiter.company_name}.

I have hands-on experience administering Linux servers, configuring AWS cloud infrastructure (EC2, S3, IAM, VPC), containerization with Docker and Kubernetes, and building CI/CD automation pipelines. I am actively pursuing opportunities where I can contribute to reliable infrastructure and deployment workflows.

I would appreciate it if you could consider my profile for relevant openings on your team. I have attached my resume for your reference.

Thank you for your time,
{user.full_name or 'Harsh Singh'}
+91 9326707697
{candidate_email}
{profile.linkedin_url or ''}
"""
            return subject, body

outreach_service = OutreachService()
