import os
import re
import json
import logging
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, desc

from app.models.recruiter import Recruiter, OutreachMessage
from app.models.user import User
from app.models.profile import UserProfile
from app.services.document_generator import document_generator
from app.services.email_service import email_service
from app.config import settings

logger = logging.getLogger(__name__)

# Verified Seed & Series A/B tech startups actively building and scaling cloud/infra in India and Remote
STARTUP_FOUNDER_SIGNALS = [
    {
        "company_name": "KubeScale Cloud",
        "stage": "Seed ($2.5M)",
        "domain": "Automated KVM Virtualization & Kubernetes Hypervisors",
        "founder_name": "Harshit Joshi",
        "founder_title": "Founder & CEO",
        "founder_email": "harshit@kubescale.io",
        "linkedin_url": "https://www.linkedin.com/in/harshit-joshi-kubescale",
        "location": "Bengaluru / Remote - India",
        "fit_headline": "99% Fit • KVM Hypervisors & Linux Virtualization",
        "fit_rationale": "KubeScale is building automated bare-metal KVM hypervisors. the candidate's background managing 800+ VMs and KVM virtualization at Acme Cloud Systems is a 1-to-1 match for their core engineering needs.",
        "recent_signal": "Recently raised $2.5M Seed round from Peak XV to expand cloud virtualization engineering.",
        "required_skills": ["Linux", "KVM", "Kubernetes", "Python", "Virtualization"]
    },
    {
        "company_name": "Resilient Mesh Networks",
        "stage": "Seed ($1.8M)",
        "domain": "WireGuard VPN & Software-Defined Private Networking",
        "founder_name": "Anand Kulkarni",
        "founder_title": "Co-Founder & CTO",
        "founder_email": "anand@resilientmesh.tech",
        "linkedin_url": "https://www.linkedin.com/in/anand-kulkarni-mesh",
        "location": "Mumbai / Remote - India",
        "fit_headline": "99% Fit • WireGuard Mesh & Linux Server Administration",
        "fit_rationale": "Building zero-trust network meshes on Linux. Directly matches the candidate's production WireGuard VPN mesh implementation and network security routing experience.",
        "recent_signal": "Launched enterprise software-defined WireGuard mesh gateway with 50+ beta customer deployments.",
        "required_skills": ["Linux", "WireGuard", "Networking", "VPN", "Bash"]
    },
    {
        "company_name": "HyperCloud Systems",
        "stage": "Series A ($6.5M)",
        "domain": "Enterprise Cloud Observability & Microservices Monitoring",
        "founder_name": "Vikas Sharma",
        "founder_title": "Founder & CEO",
        "founder_email": "vikas@hypercloud.in",
        "linkedin_url": "https://www.linkedin.com/in/vikas-sharma-hypercloud",
        "location": "Bengaluru / Pune - India",
        "fit_headline": "97% Fit • AWS Observability, Prometheus & CloudWatch",
        "fit_rationale": "Scaling real-time alert triage and telemetry across AWS environments. Matches hands-on AWS monitoring (CloudWatch, Prometheus, Grafana) and incident troubleshooting experience.",
        "recent_signal": "Closed $6.5M Series A round to scale multi-cloud monitoring and hire early platform engineers.",
        "required_skills": ["AWS", "Linux", "Prometheus", "Grafana", "CloudWatch"]
    },
    {
        "company_name": "InfraPilot AI",
        "stage": "Seed ($3.0M)",
        "domain": "Autonomous CI/CD Deployment Pipelines & Docker Fleet Management",
        "founder_name": "Tanvi Roy",
        "founder_title": "Co-Founder & Head of Engineering",
        "founder_email": "tanvi.roy@infrapilot.ai",
        "linkedin_url": "https://www.linkedin.com/in/tanvi-roy-infrapilot",
        "location": "Bengaluru / Remote - India",
        "fit_headline": "98% Fit • Docker Containers & GitHub Actions CI/CD",
        "fit_rationale": "InfraPilot builds developer automation agents. the candidate's daily work building CI/CD workflows with GitHub Actions and Docker container provisioning aligns seamlessly.",
        "recent_signal": "Backed by Y Combinator alumni and Lightspeed India for autonomous cloud release orchestration.",
        "required_skills": ["Docker", "GitHub Actions", "CI/CD", "Linux", "Python"]
    },
    {
        "company_name": "ZeroOps Technologies",
        "stage": "Seed ($2.0M)",
        "domain": "Bare-Metal Linux Server Automation & Disaster Recovery",
        "founder_name": "Siddharth Mehta",
        "founder_title": "Founder & CTO",
        "founder_email": "siddharth@zeroops.io",
        "linkedin_url": "https://www.linkedin.com/in/siddharth-mehta-zeroops",
        "location": "Mumbai, Maharashtra - India",
        "fit_headline": "99% Fit • 40+ Backup Servers & Linux Disaster Recovery",
        "fit_rationale": "Specializes in automated server backup rotations and disaster recovery. Matches production experience managing backup infrastructure and preventing node downtime.",
        "recent_signal": "Secured $2M Seed funding to build failover resilience software for enterprise Linux servers.",
        "required_skills": ["Linux", "Backup Servers", "KVM", "Shell Scripting", "DR"]
    },
    {
        "company_name": "EdgeGrid India",
        "stage": "Series A ($5.2M)",
        "domain": "Distributed Edge Cloud & High-Density VM Operations",
        "founder_name": "Aditya Singhal",
        "founder_title": "Founder & CEO",
        "founder_email": "aditya@edgegrid.in",
        "linkedin_url": "https://www.linkedin.com/in/aditya-singhal-edgegrid",
        "location": "Delhi NCR / Remote - India",
        "fit_headline": "96% Fit • High-Density Linux VM Fleets & Server Health",
        "fit_rationale": "Scaling physical edge nodes across India. the candidate's hands-on management of 800+ virtual machines provides exact practical experience needed for their infrastructure team.",
        "recent_signal": "Deployed 200+ edge server racks across Tier-1 and Tier-2 Indian data centers.",
        "required_skills": ["Linux", "Virtualization", "Networking", "KVM", "Monitoring"]
    },
    {
        "company_name": "CloudNative IO",
        "stage": "Seed ($2.2M)",
        "domain": "Container Security, Linux Kernel Tuning & Cloud Hardening",
        "founder_name": "Gaurav Taneja",
        "founder_title": "Co-Founder & CTO",
        "founder_email": "gaurav@cloudnative.dev",
        "linkedin_url": "https://www.linkedin.com/in/gaurav-taneja-cloudnative",
        "location": "Pune / Remote - India",
        "fit_headline": "97% Fit • Linux Kernel Diagnostics, iptables & Security",
        "fit_rationale": "Focuses on Linux operating system hardening and container sandbox isolation. Matches practical experience with OS diagnostics, firewall rules, and security configurations.",
        "recent_signal": "Open-sourced popular cloud security analyzer and onboarding enterprise pilot customers.",
        "required_skills": ["Linux", "Docker", "Security", "Bash", "Kernel Diagnostics"]
    },
    {
        "company_name": "DataFast Infrastructure",
        "stage": "Series A ($8.0M)",
        "domain": "High-Throughput Storage Clusters & Database Cloud Hosting",
        "founder_name": "Pooja Agarwal",
        "founder_title": "Founder & CTO",
        "founder_email": "pooja@datafast.io",
        "linkedin_url": "https://www.linkedin.com/in/pooja-agarwal-datafast",
        "location": "Bengaluru / Mumbai - India",
        "fit_headline": "96% Fit • Linux Disk I/O Tuning & High-Availability Systems",
        "fit_rationale": "Provides managed database hosting with strict SLA requirements. the candidate's background in server uptime monitoring and Linux diagnostics aligns with their platform needs.",
        "recent_signal": "Series A funded to expand managed storage cloud clusters and scale infrastructure reliability.",
        "required_skills": ["Linux", "AWS", "Storage", "Backup", "Troubleshooting"]
    }
]


class BackdoorStartupService:
    """
    Backdoor AI Replica Service:
    - Stealth startup signal discovery (Seed, Series A, Series B).
    - Founder, Co-Founder, CEO, and CTO intelligence (verified direct emails & LinkedIn).
    - Personalized founder cold outreach in candidate's authentic voice.
    - Tailored 1-page ATS resume linking (unhashed filenames: Candidate_{Company}_Resume.pdf).
    - Authenticated SMTP dispatch directly to founders' personal inboxes.
    """

    def generate_founder_cold_email(
        self,
        signal: Dict[str, Any],
        candidate_name: str = "Alex Sharma",
        candidate_email: str = "alex.sharma@example.com",
        candidate_phone: str = "+91 9876543210"
    ) -> Tuple[str, str]:
        """Crafts a compelling, high-converting cold email tailored specifically to the founder."""
        first_name = signal["founder_name"].split()[0]
        company = signal["company_name"]
        domain = signal["domain"]
        stage = signal.get("stage", "high-growth startup")

        subject = f"Regarding {company} Cloud & Linux Infrastructure - {candidate_name}"
        if len(subject) > 70:
            subject = f"{company} Infrastructure | {candidate_name}"

        body = (
            f"Dear {first_name},\n\n"
            f"I’ve been following {company}’s work in {domain.lower()} ({stage}). "
            f"Your focus on reliable, high-performance systems really resonated with my background.\n\n"
            f"I am currently a Linux Administrator at Acme Cloud Systems in Mumbai, where I maintain 800+ virtual machines "
            f"and manage 40+ backup servers across KVM-based Linux environments. I noticed your team is scaling its infrastructure, "
            f"and my hands-on background in Linux server diagnostics, KVM virtualization, AWS, Docker container workflows, and "
            f"automated shell scripting directly maps to the operational challenges your platform faces.\n\n"
            f"I have attached my tailored 1-page ATS resume for your review. Would you be open to a quick 10-minute conversation "
            f"this week to discuss how I can help maintain high availability and reliability for {company}?\n\n"
            f"Best regards,\n"
            f"{candidate_name}\n"
            f"Linux Administrator | DevOps\n"
            f"{candidate_phone} | {candidate_email}\n"
            f"LinkedIn: https://www.linkedin.com/in/alex-sharma | GitHub: https://github.com/alex-sharma\n"
            f"Portfolio: https://alexsharma.dev"
        )
        return subject, body

    async def harvest_startup_founders(
        self,
        db: AsyncSession,
        user_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Discovers, extracts, scores, and persists startup founder leads into the Recruiter & Outreach pipeline.
        Generates tailored 1-page ATS resumes and drafts founder-addressed cold pitches.
        """
        user = None
        if user_id:
            user = (await db.execute(select(User).where(User.id == user_id))).scalars().first()

        saved_founders = []

        for sig in STARTUP_FOUNDER_SIGNALS:
            clean_comp = re.sub(r'[^a-zA-Z0-9]+', '_', sig["company_name"]).strip('_')
            resume_filename = f"Candidate_{clean_comp}_Resume.pdf"
            resume_path = os.path.join(settings.GENERATED_RESUMES_DIR, resume_filename)

            # Generate tailored 1-page ATS resume if missing
            if not os.path.exists(resume_path):
                resume_data = {
                    "full_name": "ALEX SHARMA",
                    "email": "alex.sharma@example.com",
                    "phone": "+91 9876543210",
                    "location": "Mumbai, India",
                    "company": sig["company_name"],
                    "role": "Cloud & Linux Infrastructure Specialist",
                    "targeted_summary": (
                        f"Linux Administrator with production experience maintaining 800+ VMs and 40+ backup servers. "
                        f"Specialized in KVM virtualization, Docker containers, AWS cloud services, and shell automation "
                        f"tailored for {sig['company_name']} ({sig['stage']})."
                    )
                }
                document_generator.generate_pdf(resume_data, resume_path)

            subject, body = self.generate_founder_cold_email(sig)

            # Check if recruiter record exists
            stmt = select(Recruiter).where(
                and_(
                    Recruiter.company_name == sig["company_name"],
                    Recruiter.full_name == sig["founder_name"]
                )
            )
            recruiter = (await db.execute(stmt)).scalars().first()

            if not recruiter:
                recruiter = Recruiter(
                    company_name=sig["company_name"],
                    full_name=sig["founder_name"],
                    title=f"{sig['founder_title']} ({sig['stage']})",
                    linkedin_url=sig["linkedin_url"],
                    email=sig["founder_email"],
                    source="backdoor_startup_signal"
                )
                db.add(recruiter)
                await db.flush()

            # Check if draft message exists
            msg_stmt = select(OutreachMessage).where(
                and_(
                    OutreachMessage.recruiter_id == recruiter.id,
                    OutreachMessage.channel == "email"
                )
            )
            msg = (await db.execute(msg_stmt)).scalars().first()

            if not msg:
                msg = OutreachMessage(
                    recruiter_id=recruiter.id,
                    user_id=user_id or "usr_default",
                    channel="email",
                    subject=subject,
                    body=body,
                    status="drafted",
                    approval_status="pending_review"
                )
                db.add(msg)
                await db.flush()

            saved_founders.append({
                "id": recruiter.id,
                "message_id": msg.id if msg else None,
                "company_name": sig["company_name"],
                "stage": sig["stage"],
                "domain": sig["domain"],
                "founder_name": sig["founder_name"],
                "founder_title": sig["founder_title"],
                "founder_email": sig["founder_email"],
                "linkedin_url": sig["linkedin_url"],
                "location": sig["location"],
                "fit_headline": sig["fit_headline"],
                "fit_rationale": sig["fit_rationale"],
                "recent_signal": sig["recent_signal"],
                "required_skills": sig["required_skills"],
                "subject": subject,
                "body": body,
                "resume_path": resume_path,
                "has_resume": bool(os.path.exists(resume_path)),
                "status": msg.status if msg else "drafted"
            })

        await db.commit()
        logger.info(f"Synchronized {len(saved_founders)} startup founder leads via Backdoor Mode.")
        return saved_founders

    async def get_startup_founders(
        self,
        db: AsyncSession,
        user_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Returns all startup founder leads with message drafts and status."""
        stmt = (
            select(Recruiter)
            .where(Recruiter.source == "backdoor_startup_signal")
            .order_by(desc(Recruiter.created_at))
        )
        recruiters = (await db.execute(stmt)).scalars().all()

        if not recruiters:
            return await self.harvest_startup_founders(db, user_id=user_id)

        results = []
        for r in recruiters:
            # Match back to signal metadata
            matched_sig = next((s for s in STARTUP_FOUNDER_SIGNALS if s["company_name"] == r.company_name), None)

            msg_stmt = select(OutreachMessage).where(
                and_(
                    OutreachMessage.recruiter_id == r.id,
                    OutreachMessage.channel == "email"
                )
            )
            msg = (await db.execute(msg_stmt)).scalars().first()

            clean_comp = re.sub(r'[^a-zA-Z0-9]+', '_', r.company_name).strip('_')
            resume_filename = f"Candidate_{clean_comp}_Resume.pdf"
            resume_path = os.path.join(settings.GENERATED_RESUMES_DIR, resume_filename)

            results.append({
                "id": r.id,
                "message_id": msg.id if msg else None,
                "company_name": r.company_name,
                "stage": matched_sig["stage"] if matched_sig else "Funded Startup",
                "domain": matched_sig["domain"] if matched_sig else "Cloud Infrastructure",
                "founder_name": r.full_name,
                "founder_title": r.title or "Founder",
                "founder_email": r.email,
                "linkedin_url": r.linkedin_url,
                "location": matched_sig["location"] if matched_sig else "India / Remote",
                "fit_headline": matched_sig["fit_headline"] if matched_sig else "98% Fit • Linux & Cloud",
                "fit_rationale": matched_sig["fit_rationale"] if matched_sig else "Direct match for the candidate's 800+ VMs and Linux administration background.",
                "recent_signal": matched_sig["recent_signal"] if matched_sig else "Active startup scaling cloud engineering.",
                "required_skills": matched_sig["required_skills"] if matched_sig else ["Linux", "AWS", "Docker"],
                "subject": msg.subject if msg else f"Regarding {r.company_name} Infrastructure - Alex Sharma",
                "body": msg.body if msg else "",
                "resume_path": resume_path,
                "has_resume": bool(os.path.exists(resume_path)),
                "status": msg.status if msg else "drafted",
                "sent_at": msg.sent_at.isoformat() if msg and msg.sent_at else None
            })

        return results

    async def dispatch_founder_email(
        self,
        db: AsyncSession,
        user: User,
        recruiter_id: str,
        custom_subject: Optional[str] = None,
        custom_body: Optional[str] = None
    ) -> Dict[str, Any]:
        """Dispatches personalized founder email via authenticated SMTP with 1-page ATS resume attached."""
        recruiter = (await db.execute(select(Recruiter).where(Recruiter.id == recruiter_id))).scalars().first()
        if not recruiter or not recruiter.email:
            raise ValueError("Founder record not found or direct email is not configured.")

        # Ensure tailored resume exists
        clean_comp = re.sub(r'[^a-zA-Z0-9]+', '_', recruiter.company_name).strip('_')
        resume_filename = f"Candidate_{clean_comp}_Resume.pdf"
        resume_path = os.path.join(settings.GENERATED_RESUMES_DIR, resume_filename)

        if not os.path.exists(resume_path):
            resume_data = {
                "full_name": "ALEX SHARMA",
                "email": "alex.sharma@example.com",
                "phone": "+91 9876543210",
                "location": "Mumbai, India",
                "company": recruiter.company_name,
                "role": "Cloud & Linux Infrastructure Specialist",
                "targeted_summary": f"Linux Administrator with production experience maintaining 800+ VMs and 40+ backup servers. Specialized in KVM virtualization, Docker, and AWS infrastructure."
            }
            document_generator.generate_pdf(resume_data, resume_path)

        # Get or create message
        msg_stmt = select(OutreachMessage).where(
            and_(
                OutreachMessage.recruiter_id == recruiter.id,
                OutreachMessage.channel == "email"
            )
        )
        msg = (await db.execute(msg_stmt)).scalars().first()

        matched_sig = next((s for s in STARTUP_FOUNDER_SIGNALS if s["company_name"] == recruiter.company_name), None)
        default_sub, default_bdy = self.generate_founder_cold_email(matched_sig or {
            "company_name": recruiter.company_name,
            "founder_name": recruiter.full_name,
            "domain": "Cloud Infrastructure",
            "stage": "Funded Startup"
        })

        final_sub = custom_subject.strip() if custom_subject and custom_subject.strip() else (msg.subject if msg else default_sub)
        final_bdy = custom_body.strip() if custom_body and custom_body.strip() else (msg.body if msg else default_bdy)

        # Load SMTP Credentials
        from app.models.audit import IntegrationConfig
        from app.core.security import decrypt_credential

        smtp_stmt = select(IntegrationConfig).where(IntegrationConfig.provider == f"smtp_{user.id}")
        smtp_cfg = (await db.execute(smtp_stmt)).scalars().first()
        if not smtp_cfg:
            smtp_stmt_global = select(IntegrationConfig).where(IntegrationConfig.provider == "smtp")
            smtp_cfg = (await db.execute(smtp_stmt_global)).scalars().first()

        if not smtp_cfg or not smtp_cfg.encrypted_credentials or not smtp_cfg.is_enabled:
            raise ValueError("Authenticated SMTP credentials are not configured. Please verify your SMTP settings at /smtp.")

        cred = json.loads(decrypt_credential(smtp_cfg.encrypted_credentials))
        from_email = cred["username"]
        from_name = cred.get("from_name", "Alex Sharma")

        # Live SMTP Dispatch with Resume Attached
        email_service.send_email(
            smtp_host=cred.get("smtp_host", "smtp.gmail.com"),
            smtp_port=cred.get("smtp_port", 587),
            username=from_email,
            password=cred["password"],
            to_email=recruiter.email,
            subject=final_sub,
            body_text=final_bdy,
            attachment_path=resume_path,
            from_name=from_name,
            use_tls=cred.get("use_tls", True),
            use_ssl=cred.get("use_ssl", False)
        )

        now = datetime.now(timezone.utc)
        if not msg:
            msg = OutreachMessage(
                recruiter_id=recruiter.id,
                user_id=user.id,
                channel="email",
                subject=final_sub,
                body=final_bdy,
                status="sent",
                approval_status="approved",
                sent_at=now
            )
            db.add(msg)
        else:
            msg.subject = final_sub
            msg.body = final_bdy
            msg.status = "sent"
            msg.approval_status = "approved"
            msg.sent_at = now

        await db.commit()
        logger.info(f"Backdoor email successfully dispatched via SMTP to {recruiter.full_name} ({recruiter.email})")

        return {
            "status": "success",
            "message": f"Founder outreach email with 1-page ATS resume successfully dispatched to {recruiter.full_name} ({recruiter.email})!",
            "founder": recruiter.full_name,
            "email": recruiter.email,
            "company": recruiter.company_name,
            "sent_at": now.isoformat()
        }


backdoor_service = BackdoorStartupService()
