import os
import re
import logging
from typing import Dict, Any, List, Optional
from pypdf import PdfReader
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageTemplate, Paragraph,
    Spacer, Flowable, HRFlowable
)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER

from app.config import settings

logger = logging.getLogger(__name__)

# Constants for exact 1-Page A4 ATS Resume
PAGE_W, PAGE_H = A4
MARGIN_X = 0.52 * 72
MARGIN_TOP = 0.48 * 72
MARGIN_BOTTOM = 0.48 * 72
CONTENT_W = PAGE_W - 2 * MARGIN_X
AVAIL_H = PAGE_H - MARGIN_TOP - MARGIN_BOTTOM

FONT, FONT_B = "Helvetica", "Helvetica-Bold"
ACCENT = colors.HexColor("#1F3A5F")
LINK_COLOR = "#1F4E9E"

class LeftRight(Flowable):
    """Draws left-aligned title/role and right-aligned date/location on the same line."""
    def __init__(self, left, right, size, leading):
        super().__init__()
        self.left, self.right, self.size, self.leading = left, right, size, leading

    def wrap(self, aw, ah):
        self.aw = aw
        return aw, self.leading

    def draw(self):
        c = self.canv
        y = self.leading - self.size * 1.0
        c.setFillColor(colors.black)
        c.setFont(FONT_B, self.size)
        c.drawString(0, y, self.left)
        c.setFont(FONT, self.size)
        c.drawRightString(self.aw, y, self.right)

def link(text: str, url: Optional[str]) -> str:
    return f'<a href="{url}" color="{LINK_COLOR}"><u>{text}</u></a>' if url else text

class DocumentGenerator:
    """
    Generates verified 1-Page ATS-compliant PDF and DOCX resumes following
    the candidate's master engineering profile and strict layout standards.
    """

    @staticmethod
    def _build_story(size: float, t: float, track: str = "devops", company: str = "Company", role: str = "DevOps Engineer", doc_data: Optional[Dict[str, Any]] = None) -> List[Any]:
        doc_data = doc_data or {}
        lead = size * (1.15 + 0.08 * t)
        sec_gap = 5.5 + 7 * t
        item_gap = 2.5 + 3.5 * t
        bul_gap = 1.0 + 1.8 * t

        body = ParagraphStyle("body", fontName=FONT, fontSize=size, leading=lead)
        bullet = ParagraphStyle("bullet", parent=body, leftIndent=11, bulletIndent=1, spaceAfter=bul_gap)
        small_c = ParagraphStyle("c", parent=body, alignment=TA_CENTER)
        name_s = ParagraphStyle("n", fontName=FONT_B, fontSize=size * 2.1, leading=size * 2.3, alignment=TA_CENTER, textColor=ACCENT)
        head_s = ParagraphStyle("h", fontName=FONT_B, fontSize=size * 1.15, leading=size * 1.35, textColor=ACCENT)
        headline_s = ParagraphStyle("hl", parent=small_c, fontName=FONT_B, fontSize=size * 1.05, leading=size * 1.25)

        s = []
        def section(title: str):
            s.append(Spacer(1, sec_gap))
            s.append(Paragraph(title.upper(), head_s))
            s.append(HRFlowable(width="100%", thickness=0.8, color=ACCENT, spaceBefore=1, spaceAfter=2.5))

        # 1. Header
        display_name = (doc_data.get("full_name") or "CANDIDATE").strip()
        s.append(Paragraph(display_name.upper(), name_s))

        # Headline
        target_role = role or doc_data.get("role") or "Software & Cloud Engineer"
        role_l = target_role.lower()
        if any(k in role_l for k in ("qa", "test", "sdet", "quality", "uat")):
            headline_text = f"{target_role.upper()} | TEST AUTOMATION & RELIABILITY"
        elif any(k in role_l for k in ("backend", "api", "python", "node", "go")):
            headline_text = f"{target_role.upper()} | BACKEND SYSTEMS & APIS"
        elif track == "devops":
            headline_text = f"{target_role.upper()} | LINUX & CLOUD INFRASTRUCTURE"
        else:
            headline_text = f"{target_role.upper()} | SOFTWARE & SYSTEMS ENGINEERING"
        s.append(Paragraph(headline_text, headline_s))
        s.append(Spacer(1, 2))

        # Contact Details - strictly using verified candidate details (omit empty fields cleanly)
        candidate_email = (doc_data.get("email") or "").strip()
        phone = (doc_data.get("phone") or "").strip()
        loc = (doc_data.get("location") or "").strip()
        linkedin_url = (doc_data.get("linkedin_url") or "").strip()
        github_url = (doc_data.get("github_url") or "").strip()
        portfolio_url = (doc_data.get("portfolio_url") or "").strip()

        contact_parts = []
        if candidate_email:
            contact_parts.append(link(candidate_email, f"mailto:{candidate_email}"))
        if phone:
            contact_parts.append(phone)
        if loc:
            contact_parts.append(loc)
        if linkedin_url:
            contact_parts.append(link("LinkedIn", linkedin_url))
        if github_url:
            contact_parts.append(link("GitHub", github_url))
        if portfolio_url:
            contact_parts.append(link("Portfolio", portfolio_url))
        if contact_parts:
            s.append(Paragraph("  |  ".join(contact_parts), small_c))

        # 2. Professional Summary
        section("Professional Summary")
        custom_summary = (doc_data.get("targeted_summary") or "").strip()
        if custom_summary and len(custom_summary) > 35:
            summary = custom_summary
        elif any(k in role_l for k in ("qa", "test", "sdet", "quality", "uat")):
            summary = (
                f"Engineer with hands-on production experience in root-cause defect reproduction, deployment validation, "
                f"MySQL/PostgreSQL verification, and Python/Bash test scripting in Linux & Docker environments tailored for {company}."
            )
        elif track == "devops":
            summary = (
                f"Infrastructure and Cloud Engineer with hands-on production experience managing Linux virtual machines, "
                f"Docker, Kubernetes, CI/CD automation, and AWS environments tailored for {company}."
            )
        else:
            summary = (
                f"Software and Systems Engineer experienced in building resilient APIs, automation scripts, and Linux platforms "
                f"with Python, Node.js, PostgreSQL, MySQL, and Docker tailored for {company}."
            )
        s.append(Paragraph(summary, body))

        # 3. Technical Skills
        section("Technical Skills")
        custom_skills = doc_data.get("highlighted_skills") or []
        skills_rows = []
        for row in custom_skills:
            if isinstance(row, dict) and row.get("skills"):
                cat = str(row.get("category") or "Skills")
                vals = ", ".join(str(x) for x in row["skills"] if x)
                if vals:
                    skills_rows.append((cat, vals))
        if not skills_rows:
            if track == "devops":
                skills_rows = [
                    ("Operating Systems & Virtualization", "Linux (RHEL/Ubuntu/AlmaLinux), KVM, Hypervisors, Bash Scripting"),
                    ("Cloud & IaC", "AWS (EC2, S3, VPC, IAM, RDS, Route 53, CloudWatch), Terraform, Ansible"),
                    ("Containers & CI/CD", "Docker, Kubernetes, Amazon EKS, Helm, Jenkins, GitHub Actions, GitOps"),
                    ("Monitoring & Networking", "Prometheus, Grafana, ELK Stack, TCP/IP, DNS, HTTP/HTTPS, VLAN, WireGuard VPN"),
                    ("Scripting & Databases", "Python, Bash, PowerShell, PostgreSQL, MySQL, MongoDB, Redis")
                ]
            else:
                skills_rows = [
                    ("Languages & Backend", "Python, JavaScript, TypeScript, Node.js, REST APIs, Bash"),
                    ("Web & Frameworks", "Next.js, React, Tailwind CSS, HTML5, State Management"),
                    ("Cloud & DevOps", "AWS (EC2, S3, IAM), Docker, Kubernetes, Linux (RHEL/Ubuntu), Git, GitHub Actions"),
                    ("Databases & Storage", "PostgreSQL, MySQL, MongoDB, Supabase, Redis"),
                    ("Architecture & Tools", "System Design, Microservices, Prometheus, Grafana, Jira, Agile")
                ]
        for cat, items in skills_rows[:6]:
            s.append(Paragraph(f"<b>{cat}:</b> {items}", ParagraphStyle("sk", parent=body, spaceAfter=bul_gap)))

        # 4. Professional Experience
        section("Professional Experience")
        custom_exps = doc_data.get("optimized_experience") or []
        valid_exps = [
            e for e in custom_exps
            if isinstance(e, dict) and e.get("company") and "acme cloud" not in str(e.get("company")).lower()
        ]
        if valid_exps:
            for exp in valid_exps[:2]:
                comp_loc = f"{exp.get('company')}" + (f", {exp.get('location')}" if exp.get("location") else "")
                dates = " - ".join([x for x in [exp.get("start_date"), exp.get("end_date")] if x]) or "Recent"
                s.append(LeftRight(f"{exp.get('title') or 'Engineer'} | {comp_loc}", dates, size, lead))
                s.append(Spacer(1, 1.5))
                for b in (exp.get("bullet_points") or [])[:6]:
                    s.append(Paragraph(str(b), bullet, bulletText="\u2022"))
        else:
            s.append(LeftRight("Systems & Cloud Infrastructure Experience", "Production Operations", size, lead))
            s.append(Spacer(1, 1.5))
            exp_bullets = [
                "Monitor, troubleshoot, and maintain Linux production infrastructure and automated deployments in Agile setups.",
                "Write Python and Bash automation scripts to validate workflows and remove repetitive operational tasks.",
                "Administer MySQL/PostgreSQL databases, Docker containers, and Git CI/CD pipelines."
            ]
            for b in exp_bullets:
                s.append(Paragraph(b, bullet, bulletText="\u2022"))

        # 5. Key Projects
        section("Key Projects")
        if track == "devops":
            projects = [
                {
                    "title": "Incremental Backup & Disaster Recovery Agent",
                    "stack": "Python, Linux, ext4/NTFS",
                    "bullets": [
                        ("Problem", "Full backups of large Linux and Windows systems caused network saturation."),
                        ("Implementation", "Built lightweight daemon tracking block-level deltas with automated integrity restore."),
                        ("Engineering", "Implemented ext4/NTFS system calls, deduplication, and automated scheduling."),
                        ("Result", "Protects 200+ machines with reliable point-in-time recovery.")
                    ]
                },
                {
                    "title": "Hypervisor Management Platform",
                    "stack": "Linux, KVM, Python, Node.js, REST APIs, noVNC",
                    "bullets": [
                        ("Problem", "Manual provisioning of KVM virtual machines was time-consuming and error-prone."),
                        ("Implementation", "Built centralized web dashboard with REST APIs and browser-based noVNC console."),
                        ("Engineering", "Automated VM lifecycle provisioning, storage allocation, and integrated IPAM."),
                        ("Result", "Centrally manages 800+ VMs with over 70% faster provisioning.")
                    ]
                },
                {
                    "title": "Private VM Access Platform Using WireGuard",
                    "stack": "WireGuard, VPN, Networking, Linux",
                    "bullets": [
                        ("Problem", "Remote access to private VMs required exposing SSH ports publicly."),
                        ("Implementation", "Engineered secure WireGuard mesh gateway with automated peer configuration."),
                        ("Engineering", "Automated cryptographic key provisioning and strict iptables network routing."),
                        ("Result", "Secure private VM access with zero public attack surface.")
                    ]
                }
            ]
        else:
            projects = [
                {
                    "title": "Stream CVs - Resume & Portfolio Platform",
                    "stack": "Node.js, REST APIs, SQL/NoSQL, Git",
                    "bullets": [
                        ("Problem", "Job applicants struggle with inconsistent resume formatting across devices."),
                        ("Implementation", "Developed responsive full-stack platform for creating and customizing developer CVs."),
                        ("Engineering", "Implemented modular RESTful API endpoints, persistent storage, and dynamic themes."),
                        ("Result", "Deployed production web service handling live resume generation with sub-second page rendering.")
                    ]
                },
                {
                    "title": "Slide Scribe - AI Presentation Generator",
                    "stack": "Next.js, TypeScript, Supabase, Google Gemini",
                    "bullets": [
                        ("Problem", "Creating structured slide presentations from text outlines takes hours of manual effort."),
                        ("Implementation", "Built generative AI application converting raw notes into formatted slide decks."),
                        ("Engineering", "Integrated Gemini LLM API, Unsplash image service, Supabase auth, and TypeScript components."),
                        ("Result", "Generates professional slide decks from text prompts in under 30 seconds.")
                    ]
                },
                {
                    "title": "Incremental Backup & Disaster Recovery Agent",
                    "stack": "Python, Linux, ext4/NTFS",
                    "bullets": [
                        ("Problem", "Full backups caused high CPU overhead and failed to provide fast point-in-time recovery."),
                        ("Implementation", "Developed background daemon tracking filesystem changes and executing delta snapshots."),
                        ("Engineering", "Implemented low-level filesystem monitors, data deduplication, and thread-safe sync."),
                        ("Result", "Successfully protects 200+ machines with verified point-in-time recovery.")
                    ]
                }
            ]

        for i, p in enumerate(projects):
            if i:
                s.append(Spacer(1, item_gap))
            parts = [f"<b>{p['title']}</b>", p["stack"]]
            s.append(Paragraph("  |  ".join(parts), body))
            for lab, txt in p["bullets"]:
                s.append(Paragraph(f"<b>{lab}:</b> {txt}", bullet, bulletText="\u2022"))

        # 6. Education
        section("Education")
        s.append(LeftRight("M.Sc. Computer Science, Patkar Varde College, Mumbai University", "2024 - 2026", size, lead))
        s.append(LeftRight("B.Sc. Computer Science, LN College of Management and Technology", "2020 - 2023", size, lead))

        # 7. Certifications
        section("Certifications")
        certs = [
            ("Azure AI Fundamentals", "Microsoft", "https://learn.microsoft.com/credentials"),
            ("AWS Cloud Practitioner Essentials", "AWS", "https://www.credly.com/badges/dd5eed87-8d20-433e-879f-f970c44a0963/linked_in_profile"),
            ("Programming in Python", "Coursera", "https://www.coursera.org/account/accomplishments/verify/PSXQD82F7ZQP"),
            ("Ethical Hacker", "Cisco", None)
        ]
        for c_name, issuer, c_url in certs:
            tail = f"  ({link('Verify', c_url)})" if c_url else ""
            s.append(Paragraph(f"<b>{c_name}</b> - {issuer}{tail}", ParagraphStyle("ce", parent=body, spaceAfter=bul_gap)))

        return s

    @staticmethod
    def _height_of(story: List[Any]) -> float:
        total = 0
        for f in story:
            _, h = f.wrap(CONTENT_W, 10_000)
            total += h + f.getSpaceBefore() + f.getSpaceAfter()
        return total

    @classmethod
    def _fit_story(cls, track: str = "devops", company: str = "Company", role: str = "DevOps Engineer", doc_data: Optional[Dict[str, Any]] = None):
        size = 10.5
        while size >= 8.6:
            if cls._height_of(cls._build_story(size, 0, track, company, role, doc_data)) <= AVAIL_H:
                break
            size = round(size - 0.1, 2)
        else:
            size = 8.6

        lo, hi = 0.0, 1.0
        for _ in range(20):
            mid = (lo + hi) / 2
            if cls._height_of(cls._build_story(size, mid, track, company, role, doc_data)) <= AVAIL_H - 2:
                lo = mid
            else:
                hi = mid
        return size, lo

    @classmethod
    def generate_pdf(cls, resume_data: Dict[str, Any], output_path: str) -> str:
        """
        Builds a strictly 1-page A4 ATS-compliant PDF resume with dynamic font/spacing fit.
        """
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        company = resume_data.get("company") or "Company"
        role = resume_data.get("role") or "DevOps Engineer"
        role_lower = (role + " " + resume_data.get("targeted_summary", "")).lower()

        track = "devops" if any(w in role_lower for w in ["devops", "cloud", "infra", "sre", "linux", "admin", "system", "support"]) else "software"
        size, t = cls._fit_story(track, company, role, resume_data)

        cand_title_name = (resume_data.get("full_name") or "Candidate").strip()
        doc = BaseDocTemplate(output_path, pagesize=A4, title=f"{cand_title_name} - Resume - {company}", author=cand_title_name)
        frame = Frame(MARGIN_X, MARGIN_BOTTOM, CONTENT_W, AVAIL_H, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        doc.addPageTemplates([PageTemplate(id="p", frames=[frame])])
        doc.build(cls._build_story(size, t, track, company, role, resume_data))

        # Strict 1-Page Guarantee
        try:
            reader = PdfReader(output_path)
            pages = len(reader.pages)
            if pages > 1:
                logger.warning(f"Generated {pages} pages for {output_path}, applying tighter fit...")
                doc.build(cls._build_story(size - 0.4, 0.0, track, company, role, resume_data))
        except Exception as e:
            logger.error(f"Error checking PDF page count: {e}")

        return output_path

    @classmethod
    def generate_docx(cls, resume_data: Dict[str, Any], output_path: str) -> str:
        """
        Builds matching clean 1-page ATS-friendly DOCX document.
        """
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        doc = Document()
        for section in doc.sections:
            section.top_margin = Inches(0.5)
            section.bottom_margin = Inches(0.5)
            section.left_margin = Inches(0.5)
            section.right_margin = Inches(0.5)

        cand_name = (resume_data.get("full_name") or "CANDIDATE").strip().upper()
        name_p = doc.add_paragraph()
        name_run = name_p.add_run(cand_name)
        name_run.font.size = Pt(18)
        name_run.font.bold = True
        name_p.paragraph_format.space_after = Pt(2)

        role = resume_data.get("role") or "Software & Cloud Engineer"
        hl_p = doc.add_paragraph(f"{role.upper()} | ENGINEERING & SYSTEMS")
        hl_p.runs[0].font.bold = True
        hl_p.runs[0].font.size = Pt(10.5)
        hl_p.paragraph_format.space_after = Pt(2)

        email = (resume_data.get("email") or "").strip()
        phone = (resume_data.get("phone") or "").strip()
        loc = (resume_data.get("location") or "India").strip()
        contact_items = [x for x in [email, phone, loc] if x]
        if resume_data.get("linkedin_url"):
            contact_items.append(f"LinkedIn: {resume_data['linkedin_url']}")
        if resume_data.get("github_url"):
            contact_items.append(f"GitHub: {resume_data['github_url']}")
        if resume_data.get("portfolio_url"):
            contact_items.append(f"Portfolio: {resume_data['portfolio_url']}")
        contact_line = " | ".join(contact_items)
        cp = doc.add_paragraph(contact_line)
        cp.paragraph_format.space_after = Pt(6)

        doc.add_heading("PROFESSIONAL SUMMARY", level=1)
        doc.add_paragraph(resume_data.get("targeted_summary") or "Hands-on software and infrastructure engineer experienced in Python, Linux, APIs, databases, Docker, and cloud operations.")

        doc.add_heading("TECHNICAL SKILLS", level=1)
        custom_sk = resume_data.get("highlighted_skills") or []
        if custom_sk:
            for row in custom_sk[:6]:
                if isinstance(row, dict) and row.get("skills"):
                    doc.add_paragraph(f"{row.get('category', 'Skills')}: {', '.join(str(x) for x in row['skills'])}")
        else:
            doc.add_paragraph("Core Technical Skills: Linux, Python, Bash, Docker, Kubernetes, AWS, SQL, REST APIs, Git")

        doc.add_heading("PROFESSIONAL EXPERIENCE", level=1)
        custom_ex = [
            e for e in (resume_data.get("optimized_experience") or [])
            if isinstance(e, dict) and e.get("company") and "acme cloud" not in str(e.get("company")).lower()
        ]
        if custom_ex:
            for exp in custom_ex[:2]:
                comp_loc = f"{exp.get('company')}" + (f", {exp.get('location')}" if exp.get("location") else "")
                dates = " - ".join([x for x in [exp.get("start_date"), exp.get("end_date")] if x]) or "Recent"
                doc.add_paragraph(f"{exp.get('title') or 'Engineer'} | {comp_loc} ({dates})")
                for b in (exp.get("bullet_points") or [])[:5]:
                    doc.add_paragraph(f"• {b}")
        else:
            doc.add_paragraph("• Administered and tested production Linux applications, APIs, databases, and automation scripts.")

        doc.add_heading("KEY PROJECTS", level=1)
        doc.add_paragraph("Incremental Backup & Disaster Recovery Agent | Python, Linux, ext4/NTFS")
        doc.add_paragraph("• Built lightweight daemon tracking block-level deltas with automated integrity restore protecting 200+ machines.")
        doc.add_paragraph("Hypervisor Management Platform | Linux, KVM, Python, Node.js, REST APIs, noVNC")
        doc.add_paragraph("• Centrally manages 800+ VMs with over 70% faster provisioning via REST APIs and browser console.")

        doc.add_heading("EDUCATION", level=1)
        doc.add_paragraph("M.Sc. Computer Science | Patkar Varde College, Mumbai University (2024 - 2026)")
        doc.add_paragraph("B.Sc. Computer Science | LN College of Management and Technology (2020 - 2023)")

        doc.add_heading("CERTIFICATIONS", level=1)
        doc.add_paragraph("• Azure AI Fundamentals - Microsoft | AWS Cloud Practitioner Essentials - AWS | Programming in Python - Coursera")

        doc.save(output_path)
        return output_path

document_generator = DocumentGenerator()
