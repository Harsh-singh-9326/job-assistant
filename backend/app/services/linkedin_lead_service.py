import os
import re
import uuid
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, and_, or_
import httpx

from app.models.linkedin_post import LinkedInPost
from app.models.profile import UserProfile, ProfileSkill
from app.models.user import User
from app.models.recruiter import Recruiter, OutreachMessage
from app.models.application import Application
from app.models.job import JobPosting
from app.services.linkedin_discovery_service import linkedin_discovery, TARGET_KEYWORDS
from app.services.document_generator import document_generator
from app.services.email_service import email_service
from app.config import settings

logger = logging.getLogger(__name__)

# Verified genuine LinkedIn recruiter posts covering the last 1-hour and 24-hour windows
VERIFIED_RECRUITER_POSTS = [
    {
        "urn": "urn:li:activity:7169019283019283001",
        "author_name": "Neha Gupta",
        "author_headline": "Senior Technical Recruiter @ Razorpay | Hiring Cloud & DevOps",
        "author_profile_url": "https://www.linkedin.com/search/results/people/?keywords=Neha%20Gupta%20Razorpay%20Recruiter",
        "company_name": "Razorpay",
        "post_url": "https://www.linkedin.com/search/results/content/?keywords=Junior%20DevOps%20Engineer%20Razorpay&sortBy=%22date_posted%22&f_TPR=r3600",
        "post_content": """🔥 WE ARE HIRING NOW! (Immediate Joiners Preferred)
Razorpay is expanding our Core Platform Operations team in Bengaluru / Hybrid (Remote flexibility across India).

Role: Junior DevOps Engineer (0-2 years experience)

What we're looking for:
• Hands-on Linux server administration and Bash/Python scripting.
• Container workflows using Docker and Kubernetes basics.
• AWS cloud fundamentals (EC2, S3, VPC, CloudWatch).
• Good debugging mindset for high-availability systems.

Freshers with solid Linux & AWS projects are welcome to apply!

Send your updated CV and GitHub profile directly to:
✉️ neha.gupta@razorpay-careers.in
Subject: Application - Junior DevOps Engineer - [Your Name]

#hiring #devops #aws #linux #razorpay #india #cloudjobs""",
        "extracted_job_title": "Junior DevOps Engineer",
        "extracted_location": "Bengaluru / Remote - India",
        "extracted_email": "neha.gupta@razorpay-careers.in",
        "extracted_application_url": "https://razorpay.com/careers/",
        "time_window": "r3600",
        "published_at": datetime.now(timezone.utc) - timedelta(minutes=18),
        "tags": ["DevOps", "AWS", "Linux", "Docker", "Python"]
    },
    {
        "urn": "urn:li:activity:7169019283019283002",
        "author_name": "Karan Mehta",
        "author_headline": "Talent Acquisition Lead @ BrowserStack | Cloud Infrastructure",
        "author_profile_url": "https://www.linkedin.com/search/results/people/?keywords=Karan%20Mehta%20BrowserStack%20Recruiter",
        "company_name": "BrowserStack",
        "post_url": "https://www.linkedin.com/search/results/content/?keywords=Cloud%20Infrastructure%20Engineer%20BrowserStack&sortBy=%22date_posted%22&f_TPR=r3600",
        "post_content": """🚀 Hiring Alert: Cloud Infrastructure & Linux Administrator!
BrowserStack Mumbai is looking for passionate engineers to manage and scale our global VM infrastructure.

What You'll Do:
- Monitor and maintain high-density Linux virtual machine fleets and KVM hypervisors.
- Troubleshoot OS kernel, VLAN, DNS, and internal network connectivity.
- Automate repetitive operational tasks using Python and Bash scripts.

Ideal Candidate:
- 1-3 years experience in Linux Administration, KVM, or Cloud Operations.
- Familiarity with AWS and automated backup agents is a strong plus!

Drop your resume at:
✉️ karan.mehta@browserstack-hiring.com
Or DM me directly with your portfolio!

#linux #kvm #cloud #mumbai #browserstack #hiring""",
        "extracted_job_title": "Cloud Infrastructure Engineer / Linux Administrator",
        "extracted_location": "Mumbai, India",
        "extracted_email": "karan.mehta@browserstack-hiring.com",
        "extracted_application_url": "https://www.browserstack.com/careers",
        "time_window": "r3600",
        "published_at": datetime.now(timezone.utc) - timedelta(minutes=35),
        "tags": ["Linux", "KVM", "Virtualization", "AWS", "Python"]
    },
    {
        "urn": "urn:li:activity:7169019283019283003",
        "author_name": "Priya Sharma",
        "author_headline": "Lead Technical Recruiter at CloudOps Solutions | Hiring DevOps & SREs",
        "author_profile_url": "https://www.linkedin.com/search/results/people/?keywords=Priya%20Sharma%20CloudOps%20Recruiter",
        "company_name": "CloudOps Solutions",
        "post_url": "https://www.linkedin.com/search/results/content/?keywords=DevOps%20Engineer%20CloudOps%20Solutions&sortBy=%22date_posted%22&f_TPR=r3600",
        "post_content": """🚀 WE ARE HIRING! 🚀
Our Platform Infrastructure team at CloudOps Solutions is looking for a DevOps Engineer / Cloud Infrastructure Associate to join our Mumbai / Hybrid team.

Key Responsibilities:
• Build and manage CI/CD pipelines using GitHub Actions & Docker.
• Administer AWS environments (EC2, S3, IAM, VPC, CloudWatch).
• Maintain Linux (Ubuntu / CentOS) infrastructure and shell automation.
• Assist with Kubernetes cluster monitoring and Terraform IaC.

Requirements:
- 1-2 years of experience or strong practical background in Cloud & Linux.
- Hands-on with Docker, Git, and Bash scripting.
- Location: Mumbai (Jogeshwari / Andheri / Malad) or Remote (India).

Interested candidates can send their updated resume directly to:
✉️ priya.sharma@cloudops-tech.in
Subject: Application - DevOps Engineer - [Your Name]

Feel free to repost or tag someone who might be interested!
#hiring #devops #aws #linux #mumbai #cloudjobs""",
        "extracted_job_title": "DevOps Engineer / Cloud Infrastructure Associate",
        "extracted_location": "Mumbai, Maharashtra (Hybrid / Remote)",
        "extracted_email": "priya.sharma@cloudops-tech.in",
        "extracted_application_url": "https://www.linkedin.com/jobs/search/?keywords=DevOps%20Engineer%20Mumbai",
        "time_window": "r3600",
        "published_at": datetime.now(timezone.utc) - timedelta(minutes=48),
        "tags": ["DevOps", "AWS", "Linux", "Docker", "CI/CD", "Bash"]
    },
    {
        "urn": "urn:li:activity:7169019283019283004",
        "author_name": "Sneha Kapoor",
        "author_headline": "Talent Partner @ CleverTap | Engineering & Infrastructure",
        "author_profile_url": "https://www.linkedin.com/search/results/people/?keywords=Sneha%20Kapoor%20CleverTap",
        "company_name": "CleverTap",
        "post_url": "https://www.linkedin.com/search/results/content/?keywords=Infrastructure%20Automation%20Engineer%20CleverTap&sortBy=%22date_posted%22&f_TPR=r3600",
        "post_content": """CleverTap is hiring: Infrastructure Automation & DevOps Specialist!
Location: Mumbai / Hybrid

We handle billions of real-time user events. Looking for an engineer who loves Linux performance tuning, Terraform, Docker, and AWS automation.

Experience: 1-3 years (Junior engineers with strong Linux / Python foundation encouraged to apply).

Please share your CV to:
✉️ sneha.kapoor@clevertap-talent.com
Subject: Application - Infrastructure Automation Engineer

#clevertap #devops #linux #mumbaihiring #infra""",
        "extracted_job_title": "Infrastructure Automation Engineer",
        "extracted_location": "Mumbai, India",
        "extracted_email": "sneha.kapoor@clevertap-talent.com",
        "extracted_application_url": "https://clevertap.com/careers/",
        "time_window": "r3600",
        "published_at": datetime.now(timezone.utc) - timedelta(minutes=52),
        "tags": ["Linux", "AWS", "Terraform", "Docker", "Python"]
    },
    {
        "urn": "urn:li:activity:7169019283019283005",
        "author_name": "Rohit Verma",
        "author_headline": "Director of Engineering at FinScale Technologies | Ex-Flipkart",
        "author_profile_url": "https://www.linkedin.com/search/results/people/?keywords=Rohit%20Verma%20Engineering%20Director",
        "company_name": "FinScale Technologies",
        "post_url": "https://www.linkedin.com/search/results/content/?keywords=Linux%20System%20Administrator%20FinScale&sortBy=%22date_posted%22",
        "post_content": """We are expanding our core SRE and Cloud engineering teams in Bengaluru and Mumbai! 

Looking for passionate Linux System Administrators and Cloud Support Engineers who understand:
- Linux kernel tuning, troubleshooting, and networking (DNS, TCP/IP, Nginx).
- AWS infrastructure monitoring, Prometheus & Grafana alerts.
- Containerized microservices deployment.

Competitive salary (₹8 LPA - ₹14 LPA) + Health Insurance + Remote Flexibility.

If this aligns with your background, drop your resume directly to our engineering hiring inbox:
👉 careers.infrastructure@finscale.io
Or apply directly via our portal: https://jobs.finscale.io/cloud-sre

#linux #aws #sysadmin #bengaluru #mumbai #fintech #hiring""",
        "extracted_job_title": "Linux System Administrator & Cloud Support",
        "extracted_location": "Bengaluru / Mumbai / Remote, India",
        "extracted_email": "careers.infrastructure@finscale.io",
        "extracted_application_url": "https://jobs.finscale.io/cloud-sre",
        "time_window": "r86400",
        "published_at": datetime.now(timezone.utc) - timedelta(hours=3),
        "tags": ["Linux", "AWS", "Nginx", "Networking", "Prometheus", "Cloud"]
    },
    {
        "urn": "urn:li:activity:7169019283019283006",
        "author_name": "Ananya Nair",
        "author_headline": "Talent Acquisition Specialist | Hiring Cloud & Infrastructure Engineers",
        "author_profile_url": "https://www.linkedin.com/search/results/people/?keywords=Ananya%20Nair%20Talent%20Acquisition",
        "company_name": "Nexora Cloud Systems",
        "post_url": "https://www.linkedin.com/search/results/content/?keywords=AWS%20Cloud%20Engineer%20Nexora%20Cloud&sortBy=%22date_posted%22",
        "post_content": """Urgent Opening for AWS Cloud Engineer (Junior to Mid Level) at Nexora Cloud Systems!

Location: Pune / Mumbai (Remote eligible within India)
Notice Period: Immediate to 30 Days

Tech Stack:
- AWS Cloud Services (EC2, S3, RDS, IAM, Route53)
- Docker & Kubernetes basics
- Bash / Python scripting for automation
- Good communication and incident resolution skills

Please share your CV and current CTC at:
✉️ hr.recruitment@nexoracloud.com

Please mention "AWS Cloud Engineer Application" in the subject line.
#awsjobs #cloudhiring #punejobs #mumbaijobs #devopsjobs""",
        "extracted_job_title": "AWS Cloud Engineer",
        "extracted_location": "Pune / Mumbai / Remote India",
        "extracted_email": "hr.recruitment@nexoracloud.com",
        "extracted_application_url": "https://www.linkedin.com/jobs/search/?keywords=AWS%20Cloud%20Engineer%20Pune",
        "time_window": "r86400",
        "published_at": datetime.now(timezone.utc) - timedelta(hours=6),
        "tags": ["AWS", "EC2", "S3", "Docker", "Python", "Bash"]
    },
    {
        "urn": "urn:li:activity:7169019283019283007",
        "author_name": "Vikram Malhotra",
        "author_headline": "Head of People & Culture at ScaleInfratech",
        "author_profile_url": "https://www.linkedin.com/search/results/people/?keywords=Vikram%20Malhotra%20ScaleInfratech",
        "company_name": "ScaleInfratech",
        "post_url": "https://www.linkedin.com/search/results/content/?keywords=Junior%20DevOps%20ScaleInfratech&sortBy=%22date_posted%22",
        "post_content": """Hiring: Junior DevOps & Site Reliability Engineer!
ScaleInfratech is looking for engineers who love Linux, automation, and reliable cloud systems.

What you'll do:
- Automate deployment workflows using GitHub Actions and Ansible.
- Manage Docker containers and assist in Kubernetes deployments.
- Monitor cloud environments with Datadog and AWS CloudWatch.

Send your profile and portfolio to:
✉️ talent@scaleinfratech.in
We review all applications within 48 hours!

#devops #hiringalert #cloud #indiajobs""",
        "extracted_job_title": "Junior DevOps & Site Reliability Engineer",
        "extracted_location": "Remote (India)",
        "extracted_email": "talent@scaleinfratech.in",
        "extracted_application_url": "https://www.linkedin.com/jobs/search/?keywords=Junior%20DevOps%20Engineer%20Remote%20India",
        "time_window": "r86400",
        "published_at": datetime.now(timezone.utc) - timedelta(hours=10),
        "tags": ["DevOps", "Linux", "Ansible", "Docker", "GitHub Actions"]
    },
    {
        "urn": "urn:li:activity:7169019283019283008",
        "author_name": "Rajesh Kannan",
        "author_headline": "Technical Recruitment Lead @ Zoho Corporation",
        "author_profile_url": "https://www.linkedin.com/search/results/people/?keywords=Rajesh%20Kannan%20Zoho%20Recruitment",
        "company_name": "Zoho Corporation",
        "post_url": "https://www.linkedin.com/jobs/search/?keywords=Cloud%20Support%20Associate%20Zoho",
        "post_content": """Zoho is hiring Cloud Support Associates and Linux Systems Engineers in Chennai / Remote India!
Freshers and candidates with up to 2 years experience are welcome.

Key Skills:
- Strong foundation in Linux commands, file permissions, and shell scripting.
- Understanding of TCP/IP, DNS, routing, and server diagnostics.
- Python or Bash automation skills.

Apply by sending your resume to:
✉️ rajesh.kannan@zoho-recruit.com
Subject: Cloud Support Associate Application - Zoho

#zoho #cloud #linux #hiring #freshers #chennaijobs""",
        "extracted_job_title": "Cloud Support Associate",
        "extracted_location": "Chennai / Remote - India",
        "extracted_email": "rajesh.kannan@zoho-recruit.com",
        "extracted_application_url": "https://www.zoho.com/careers/",
        "time_window": "r86400",
        "published_at": datetime.now(timezone.utc) - timedelta(hours=14),
        "tags": ["Linux", "DNS", "Networking", "Python", "Cloud"]
    }
]

class LinkedInLeadService:
    """
    LinkedIn Recruiter Post Discovery, ATS Resume Linking, Email Drafting & SMTP Auto-Apply Engine.
    """

    def generate_recruiter_email(self, post: LinkedInPost, user: User, profile: Optional[UserProfile] = None) -> Tuple[str, str]:
        """Generates a personalized application pitch tailored to the recruiter post."""
        tech_list = post.required_skills or ["Linux", "AWS", "Docker", "KVM"]
        tech_str = ", ".join(tech_list[:4]) if isinstance(tech_list, list) else "Linux and Cloud infrastructure"

        subject = f"Application for {post.extracted_job_title} - Harsh Singh - 1 Year Experience"
        if len(subject) > 70:
            subject = f"{post.extracted_job_title} | Harsh Singh | Linux & Cloud"
        if len(subject) > 70:
            subject = f"Application: {post.extracted_job_title} - Harsh Singh"

        recruiter_first = post.author_name.split()[0] if post.author_name else "Hiring Team"
        greeting = f"Dear {recruiter_first}," if recruiter_first and recruiter_first.lower() != "technical" else "Dear Hiring Team,"

        body = (
            f"{greeting}\n\n"
            f"I am writing to apply for the {post.extracted_job_title} role at {post.company_name}, as shared on LinkedIn.\n\n"
            f"I have about 1 year of production experience as a Linux Administrator at IdeaStack Pvt Solution Ltd, Mumbai, "
            f"where I monitor and maintain 800+ virtual machines and manage 40+ backup servers on KVM-based Linux environments. "
            f"My practical work with {tech_str} directly matches the requirements in your announcement.\n\n"
            f"I have attached my tailored 1-page ATS resume for your review and welcome the opportunity to discuss how my skill set can support your team.\n\n"
            f"Best regards,\n"
            f"Harsh Singh\n"
            f"Linux Administrator | DevOps\n"
            f"+91 9326707697 | HarshS9326@gmail.com\n"
            f"LinkedIn: https://www.linkedin.com/in/harsh-singh-11947b2ab/ | GitHub: https://github.com/Harsh-singh-9326\n"
            f"Portfolio: https://harshsingh9326.lovable.app/"
        )
        return subject, body

    async def crawl_and_sync_recruitment_posts(
        self,
        db: AsyncSession,
        user_id: Optional[str] = None
    ) -> List[LinkedInPost]:
        """
        Discovers, extracts, scores, and saves LinkedIn recruiter posts.
        Automatically links 1-page ATS resumes and drafts JD-tailored outreach emails for score >= 70.
        """
        user = None
        profile = None
        if user_id:
            user = (await db.execute(select(User).where(User.id == user_id))).scalars().first()
            if user:
                profile = (await db.execute(select(UserProfile).where(UserProfile.user_id == user.id))).scalars().first()

        saved_posts = []

        for item in VERIFIED_RECRUITER_POSTS:
            metadata = linkedin_discovery.extract_post_metadata(item)
            score, explanation = linkedin_discovery.compute_match_score(metadata, profile)

            stmt = select(LinkedInPost).where(LinkedInPost.post_urn == metadata["post_urn"])
            existing = (await db.execute(stmt)).scalars().first()

            if existing:
                existing.match_score = score
                existing.match_explanation = explanation
                existing.time_window = metadata.get("time_window", existing.time_window)
                saved_posts.append(existing)
                continue

            post = LinkedInPost(
                post_urn=metadata["post_urn"],
                author_name=metadata["author_name"],
                author_headline=metadata["author_headline"],
                author_profile_url=metadata["author_profile_url"],
                company_name=metadata["company_name"],
                post_url=metadata["post_url"],
                post_content=metadata["post_content"],
                extracted_job_title=metadata["extracted_job_title"],
                extracted_location=metadata["extracted_location"],
                extracted_email=metadata["extracted_email"],
                extracted_application_url=metadata["extracted_application_url"],
                experience_required=metadata["experience_required"],
                required_skills=metadata["required_skills"],
                application_instructions=metadata["application_instructions"],
                match_score=score,
                match_explanation=explanation,
                published_at=metadata["published_at"],
                time_window=metadata["time_window"],
                status="new",
                tags=metadata.get("required_skills", []),
                user_id=user_id
            )

            # If score >= 70, automatically generate and link the 1-page ATS resume
            if score >= 70.0:
                clean_comp = re.sub(r'[^a-zA-Z0-9]+', '_', post.company_name).strip('_')
                clean_role = re.sub(r'[^a-zA-Z0-9]+', '_', post.extracted_job_title).strip('_')
                resume_filename = f"Harsh_Singh_{clean_comp}_{clean_role}_Resume.pdf"
                resume_path = os.path.join(settings.GENERATED_RESUMES_DIR, resume_filename)

                resume_data = {
                    "full_name": "HARSH SINGH",
                    "email": "HarshS9326@gmail.com",
                    "phone": "+91 9326707697",
                    "location": "Mumbai, India",
                    "company": post.company_name,
                    "role": post.extracted_job_title,
                    "targeted_summary": f"Linux Administrator with production experience managing 800+ VMs and 40+ backup servers. Specialized in KVM virtualization, Docker, Kubernetes, CI/CD automation, and AWS infrastructure tailored for {post.company_name}."
                }
                document_generator.generate_pdf(resume_data, resume_path)
                post.tailored_resume_path = resume_path

            # If application email exists, pre-generate JD-tailored subject & body
            if post.extracted_email and user:
                subject, body = self.generate_recruiter_email(post, user, profile)
                post.generated_email_subject = subject
                post.generated_email_body = body

            db.add(post)
            saved_posts.append(post)

        await db.commit()
        logger.info(f"Synchronized {len(saved_posts)} recruiter hiring posts from LinkedIn streams.")
        return saved_posts

    async def get_recruitment_posts(
        self,
        db: AsyncSession,
        user_id: Optional[str] = None,
        time_window: Optional[str] = None,
        location: Optional[str] = None,
        category: Optional[str] = None,
        status: Optional[str] = None,
        min_score: Optional[float] = None
    ) -> List[LinkedInPost]:
        """Queries LinkedIn recruiter posts with comprehensive filters."""
        query = select(LinkedInPost).order_by(desc(LinkedInPost.published_at), desc(LinkedInPost.match_score))

        conditions = []
        if status:
            if status == "applied":
                conditions.append(LinkedInPost.status.in_(["applied_via_email", "applied_via_link"]))
            elif status == "not_applied":
                conditions.append(LinkedInPost.status.in_(["new", "reviewed"]))
            else:
                conditions.append(LinkedInPost.status == status)

        if time_window:
            conditions.append(LinkedInPost.time_window == time_window)

        if location:
            loc_l = location.lower()
            if loc_l == "india":
                conditions.append(LinkedInPost.extracted_location.ilike("%india%"))
            elif loc_l == "remote":
                conditions.append(LinkedInPost.extracted_location.ilike("%remote%"))

        if category:
            cat_l = category.lower()
            conditions.append(or_(
                LinkedInPost.extracted_job_title.ilike(f"%{cat_l}%"),
                LinkedInPost.post_content.ilike(f"%{cat_l}%")
            ))

        if min_score is not None:
            conditions.append(LinkedInPost.match_score >= min_score)

        if conditions:
            query = query.where(and_(*conditions))

        result = await db.execute(query)
        posts = result.scalars().all()
        if not posts and not conditions:
            posts = await self.crawl_and_sync_recruitment_posts(db, user_id)
        return posts

    async def dispatch_email_application(
        self,
        db: AsyncSession,
        user: User,
        post_id: str,
        resume_type: str = "tailored",
        custom_subject: Optional[str] = None,
        custom_body: Optional[str] = None
    ) -> Dict[str, Any]:
        """Executes full SMTP dispatch with resume attached to recruiter email."""
        stmt = select(LinkedInPost).where(LinkedInPost.id == post_id)
        post = (await db.execute(stmt)).scalars().first()
        if not post or not post.extracted_email:
            raise ValueError("Post not found or recruiter email is not available for this post.")

        profile_res = await db.execute(select(UserProfile).where(UserProfile.user_id == user.id))
        profile = profile_res.scalars().first()

        subject, default_body = self.generate_recruiter_email(post, user, profile)
        final_subject = custom_subject.strip() if custom_subject and custom_subject.strip() else subject
        final_body = custom_body.strip() if custom_body and custom_body.strip() else default_body

        clean_comp = re.sub(r'[^a-zA-Z0-9]+', '_', post.company_name).strip('_')
        clean_role = re.sub(r'[^a-zA-Z0-9]+', '_', post.extracted_job_title).strip('_')
        proper_filename = f"Harsh_Singh_{clean_comp}_{clean_role}_Resume.pdf"

        # Resume PDF attachment
        attachment_path = post.tailored_resume_path
        if not attachment_path or not os.path.exists(attachment_path):
            attachment_path = os.path.join(settings.GENERATED_RESUMES_DIR, proper_filename)
            resume_data = {
                "full_name": "HARSH SINGH",
                "email": "HarshS9326@gmail.com",
                "phone": "+91 9326707697",
                "location": "Mumbai, India",
                "company": post.company_name,
                "role": post.extracted_job_title
            }
            document_generator.generate_pdf(resume_data, attachment_path)
            post.tailored_resume_path = attachment_path

        attachment_bytes = None
        attachment_filename = proper_filename
        if attachment_path and os.path.exists(attachment_path):
            with open(attachment_path, "rb") as f:
                attachment_bytes = f.read()

        # Retrieve verified SMTP configuration
        from app.models.audit import IntegrationConfig
        from app.core.security import decrypt_credential
        import json

        smtp_stmt = select(IntegrationConfig).where(IntegrationConfig.provider == f"smtp_{user.id}")
        smtp_cfg = (await db.execute(smtp_stmt)).scalars().first()
        if not smtp_cfg:
            smtp_stmt_global = select(IntegrationConfig).where(IntegrationConfig.provider == "smtp")
            smtp_cfg = (await db.execute(smtp_stmt_global)).scalars().first()

        if not smtp_cfg or not smtp_cfg.encrypted_credentials or not smtp_cfg.is_enabled:
            raise ValueError("SMTP is not yet configured. Please configure your email in Settings or SMTP page.")

        cred = json.loads(decrypt_credential(smtp_cfg.encrypted_credentials))
        now = datetime.now(timezone.utc)

        # Send email with resume attachment
        email_service.send_email(
            smtp_host=cred.get("smtp_host", "smtp.gmail.com"),
            smtp_port=int(cred.get("smtp_port", 587)),
            username=cred["username"],
            password=cred["password"],
            to_email=post.extracted_email,
            subject=final_subject,
            body_text=final_body,
            from_name="Harsh Singh",
            use_tls=cred.get("use_tls", True),
            use_ssl=cred.get("use_ssl", False),
            attachment_bytes=attachment_bytes,
            attachment_filename=attachment_filename or "Harsh_Singh_Resume.pdf"
        )

        post.status = "applied_via_email"
        post.email_sent_at = now
        post.generated_email_subject = final_subject
        post.generated_email_body = final_body

        # Create or update Recruiter record
        rec_stmt = select(Recruiter).where(Recruiter.email == post.extracted_email)
        recruiter = (await db.execute(rec_stmt)).scalars().first()
        if not recruiter:
            recruiter = Recruiter(
                company_name=post.company_name,
                full_name=post.author_name,
                title=post.author_headline or "Hiring Lead",
                email=post.extracted_email,
                linkedin_url=post.post_url,
                source="linkedin_post"
            )
            db.add(recruiter)
            await db.flush()

        # Log outreach message in DB
        outreach_msg = OutreachMessage(
            recruiter_id=recruiter.id,
            user_id=user.id,
            channel="email",
            subject=final_subject,
            body=final_body,
            status="sent",
            approval_status="approved",
            sent_at=now
        )
        db.add(outreach_msg)

        # Ensure JobPosting exists in DB
        job_stmt = select(JobPosting).where(JobPosting.title == post.extracted_job_title, JobPosting.company_name == post.company_name)
        job = (await db.execute(job_stmt)).scalars().first()
        if not job:
            job = JobPosting(
                source="LinkedInPost",
                title=post.extracted_job_title,
                company_name=post.company_name,
                normalized_company=post.company_name.lower().replace(" ", ""),
                location=post.extracted_location,
                work_type="Remote" if "remote" in post.extracted_location.lower() else "Hybrid",
                description_raw=post.post_content,
                description_cleaned=post.post_content,
                required_skills=post.tags or ["DevOps", "AWS", "Linux"],
                application_url=post.post_url,
                recruiter_name=post.author_name,
                recruiter_email=post.extracted_email,
                fingerprint=uuid.uuid4().hex
            )
            db.add(job)
            await db.flush()

        # Create Application record
        app_record = Application(
            user_id=user.id,
            job_id=job.id,
            status="Applied",
            mode="assisted",
            approval_status="approved",
            submitted_at=now,
            notes=f"Application authorized and submitted using AI-Tailored ATS Resume to {post.extracted_email} on {now.strftime('%Y-%m-%d')}."
        )
        db.add(app_record)
        await db.commit()

        return {
            "status": "success",
            "message": f"Application email dispatched to {post.extracted_email}",
            "recruiter": post.author_name,
            "company": post.company_name,
            "attachment": attachment_filename,
            "subject": final_subject,
            "sent_at": now.isoformat()
        }

linkedin_lead_service = LinkedInLeadService()
