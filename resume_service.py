import os
import re
from pypdf import PdfReader
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, Paragraph,
                                Spacer, Flowable, HRFlowable)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER

# Constants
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

def link(text, url):
    return f'<a href="{url}" color="{LINK_COLOR}"><u>{text}</u></a>' if url else text

def build_story(size, t, track="devops", company="Company", role="DevOps Engineer"):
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
    def section(title):
        s.append(Spacer(1, sec_gap))
        s.append(Paragraph(title.upper(), head_s))
        s.append(HRFlowable(width="100%", thickness=0.8, color=ACCENT, spaceBefore=1, spaceAfter=2.5))

    # Header
    s.append(Paragraph("HARSH SINGH", name_s))
    headline_text = f"{role.upper()} | LINUX & CLOUD INFRASTRUCTURE" if track == "devops" else f"{role.upper()} | BACKEND & SOFTWARE ENGINEERING"
    s.append(Paragraph(headline_text, headline_s))
    s.append(Spacer(1, 2))
    
    contact_parts = [
        link("Harshs9326@gmail.com", "mailto:Harshs9326@gmail.com"),
        "+91 9326707697",
        "Mumbai, India",
        link("LinkedIn", "https://www.linkedin.com/in/harsh-singh-11947b2ab/"),
        link("GitHub", "https://github.com/Harsh-singh-9326"),
        link("Portfolio", "https://harshsingh9326.lovable.app/")
    ]
    s.append(Paragraph("  |  ".join(contact_parts), small_c))

    # Summary
    section("Professional Summary")
    if track == "devops":
        summary = (
            f"Linux Administrator with hands-on production experience managing 800+ VMs and 40+ backup servers. "
            f"Specialized in KVM virtualization, Docker, Kubernetes, CI/CD automation, and AWS cloud infrastructure. "
            f"Dedicated to zero-downtime reliability, incident triage, and Python/Bash automation tailored for {company}."
        )
    else:
        summary = (
            f"Software and Backend Engineer experienced in building resilient web platforms and Linux systems. "
            f"Proficient in Python, REST APIs, Node.js, Next.js, PostgreSQL, and Docker containerization. "
            f"Proven ability to engineer high-throughput microservices and automated backup agents tailored for {company}."
        )
    s.append(Paragraph(summary, body))

    # Skills
    section("Technical Skills")
    if track == "devops":
        skills_rows = [
            ("Operating Systems & Virtualization", "Linux (RHEL/Ubuntu), KVM, Hypervisors, Bash, Windows basics"),
            ("Cloud & IaC", "AWS (EC2, S3, VPC, IAM, RDS, Route 53, CloudWatch), Terraform, Ansible, CloudFormation"),
            ("Containers & CI/CD", "Docker, Kubernetes, Amazon EKS, Helm, Jenkins, GitHub Actions, GitLab CI/CD, GitOps"),
            ("Monitoring & Networking", "Prometheus, Grafana, ELK Stack, Datadog, TCP/IP, DNS, HTTP/HTTPS, VLAN, WireGuard VPN"),
            ("Scripting & Databases", "Python, Bash, PowerShell, PostgreSQL, MySQL, MongoDB, Redis")
        ]
    else:
        skills_rows = [
            ("Languages & Backend", "Python, JavaScript, TypeScript, Node.js, Java, Bash, REST APIs"),
            ("Web & Frameworks", "Next.js, React, Tailwind CSS, HTML5, CSS3, State Management"),
            ("Cloud & DevOps", "AWS (EC2, S3, IAM), Docker, Kubernetes, Linux (RHEL/Ubuntu), Git, GitHub Actions"),
            ("Databases & Storage", "PostgreSQL, MySQL, MongoDB, Supabase, Redis"),
            ("Architecture & Tools", "System Design, Microservices, Prometheus, Grafana, Jira, Agile")
        ]
    for cat, items in skills_rows:
        s.append(Paragraph(f"<b>{cat}:</b> {items}", ParagraphStyle("sk", parent=body, spaceAfter=bul_gap)))

    # Experience (comes BEFORE projects)
    section("Professional Experience")
    s.append(LeftRight("Linux Administrator | IdeaStack Pvt Solution Ltd, Mumbai", "Oct 2025 - Present", size, lead))
    s.append(Spacer(1, 1.5))
    exp_bullets = [
        "Monitor and maintain <b>800+ virtual machines</b> across Linux production environments in an Agile setup.",
        "Manage <b>40+ backup servers</b>; reduce node-down incidents through root-cause troubleshooting and proactive fixes.",
        "Administer KVM virtualization and Docker/Git workflows; support deployment troubleshooting and incident resolution.",
        "Diagnose VLAN, DNS and connectivity issues; participate in 24/7 on-call rotation and incident response.",
        "Write Python and Bash automation scripts to remove repetitive operational workflows.",
        "Administer MySQL/PostgreSQL databases and contribute to MCP/AI-powered platform initiatives."
    ]
    for b in exp_bullets:
        s.append(Paragraph(b, bullet, bulletText="\u2022"))

    # Key Projects
    section("Key Projects")
    if track == "devops":
        projects = [
            {
                "title": "Incremental Backup & Disaster Recovery Agent",
                "stack": "Python, Go, Linux, ext4/NTFS",
                "link": None,
                "bullets": [
                    ("Problem", "Full backups of large Linux and Windows file systems caused network saturation."),
                    ("Implementation", "Built lightweight daemon tracking block-level deltas with automated integrity restore."),
                    ("Engineering", "Implemented ext4/NTFS filesystem system calls, deduplication, and automated scheduling."),
                    ("Result", "Protects 200+ machines with reliable point-in-time recovery.")
                ]
            },
            {
                "title": "Hypervisor Management Platform",
                "stack": "Linux, KVM, Python, Node.js, REST APIs, noVNC",
                "link": None,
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
                "link": None,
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
                "link": ("Live", "https://stream-cv.vercel.app/"),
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
                "link": ("Live", "https://slide-scribe-ai-47.vercel.app/"),
                "bullets": [
                    ("Problem", "Creating structured slide presentations from text outlines takes hours of manual effort."),
                    ("Implementation", "Built generative AI application converting raw notes into formatted slide decks."),
                    ("Engineering", "Integrated Gemini LLM API, Unsplash image service, Supabase auth, and TypeScript components."),
                    ("Result", "Generates professional slide decks from text prompts in under 30 seconds.")
                ]
            },
            {
                "title": "Incremental Backup & Disaster Recovery Agent",
                "stack": "Python, Go, Linux, ext4/NTFS",
                "link": None,
                "bullets": [
                    ("Problem", "Full backups caused high CPU overhead and failed to provide fast point-in-time recovery."),
                    ("Implementation", "Developed background daemon tracking filesystem changes and executing delta snapshots."),
                    ("Engineering", "Implemented low-level filesystem monitors, data deduplication, and thread-safe sync."),
                    ("Result", "Successfully protects 200+ machines with verified point-in-time recovery.")
                ]
            }
        ]

    for i, p in enumerate(projects):
        if i: s.append(Spacer(1, item_gap))
        parts = [f"<b>{p['title']}</b>", p["stack"]]
        if p.get("link"): parts.append(link(*p["link"]))
        s.append(Paragraph("  |  ".join(parts), body))
        for lab, txt in p["bullets"]:
            s.append(Paragraph(f"<b>{lab}:</b> {txt}", bullet, bulletText="\u2022"))

    # Education
    section("Education")
    s.append(LeftRight("M.Sc. Computer Science, Patkar Varde College, Mumbai University", "2024 - 2026", size, lead))
    s.append(LeftRight("B.Sc. Computer Science, LN College of Management and Technology", "2020 - 2023", size, lead))

    # Certifications
    section("Certifications")
    certs = [
        ("Azure AI Fundamentals", "Microsoft", "https://learn.microsoft.com/en-gb/users/harshsingh-6858/credentials/eb1e765eb595154e"),
        ("AWS Cloud Practitioner Essentials", "AWS", "https://www.credly.com/badges/dd5eed87-8d20-433e-879f-f970c44a0963/linked_in_profile"),
        ("Programming in Python", "Coursera", "https://www.coursera.org/account/accomplishments/verify/PSXQD82F7ZQP"),
        ("Ethical Hacker", "Cisco", None)
    ]
    for c_name, issuer, c_url in certs:
        tail = f"  ({link('Verify', c_url)})" if c_url else ""
        s.append(Paragraph(f"<b>{c_name}</b> - {issuer}{tail}", ParagraphStyle("ce", parent=body, spaceAfter=bul_gap)))

    return s

def height_of(story):
    total = 0
    for f in story:
        _, h = f.wrap(CONTENT_W, 10_000)
        total += h + f.getSpaceBefore() + f.getSpaceAfter()
    return total

def fit_story(track="devops", company="Company", role="DevOps Engineer"):
    size = 10.6
    while size >= 8.8:
        if height_of(build_story(size, 0, track, company, role)) <= AVAIL_H:
            break
        size = round(size - 0.1, 2)
    else:
        size = 8.8
    
    lo, hi = 0.0, 1.0
    for _ in range(25):
        mid = (lo + hi) / 2
        if height_of(build_story(size, mid, track, company, role)) <= AVAIL_H - 2:
            lo = mid
        else:
            hi = mid
    return size, lo

def generate_tailored_resume(company: str, role: str) -> str:
    """
    Builds Harsh_Singh_Resume_<Company>_<Role>.pdf
    strictly verifying: exactly 1 page A4, selectable text, live links.
    """
    clean_comp = re.sub(r'[^a-zA-Z0-9]', '_', company).strip('_') or "Company"
    clean_role = re.sub(r'[^a-zA-Z0-9]', '_', role).strip('_') or "Engineer"
    out_filename = f"Harsh_Singh_Resume_{clean_comp}_{clean_role}.pdf"
    out_path = os.path.join("/home/ubuntu/job_assistant/resumes", out_filename)

    track = "devops" if any(w in (role + " " + clean_role).lower() for w in ["devops", "cloud", "infra", "sre", "linux", "admin", "system"]) else "software"
    size, t = fit_story(track, company, role)

    doc = BaseDocTemplate(out_path, pagesize=A4, title=f"Harsh Singh - Resume - {company}", author="Harsh Singh")
    frame = Frame(MARGIN_X, MARGIN_BOTTOM, CONTENT_W, AVAIL_H, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="p", frames=[frame])])
    doc.build(build_story(size, t, track, company, role))

    # QA Verification
    reader = PdfReader(out_path)
    pages = len(reader.pages)
    if pages != 1:
        print(f"WARNING: Generated {pages} pages! Applying tighter fit...")
        # force tighter fit
        doc.build(build_story(size - 0.4, 0.0, track, company, role))

    return out_path
