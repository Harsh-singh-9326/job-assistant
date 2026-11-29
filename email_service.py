import os
import base64
import urllib.parse
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication

def compose_application_email(company: str, role: str, subject_override: str = "", location: str = "Mumbai", recruiter_name: str = "", role_type: str = "infra", requested_details: dict = None) -> dict:
    """
    Composes a 5-8 line, 80-130 word HR-friendly email strictly following Harsh Singh's master prompt.
    """
    if subject_override:
        subject = subject_override
    else:
        # Priority: under 70 chars, standard format
        subject = f"Application for {role} - Harsh Singh - 1 Year Experience"
        if len(subject) > 70:
            subject = f"{role} | Harsh Singh | Linux & Cloud"
            if len(subject) > 70:
                subject = f"Application: {role} - Harsh Singh"

    greeting = f"Dear {recruiter_name}," if recruiter_name and recruiter_name.lower() != "hiring team" else "Dear Hiring Team,"

    # Line 1: Purpose
    loc_str = f" ({location})" if location and location.lower() != "remote" else ""
    purpose = f"I am applying for the {role} position at {company}{loc_str}, as posted on LinkedIn."

    # Lines 2-3: Proof points matched to JD
    if role_type == "software":
        proof = (
            "I have about 1 year of experience as a Linux Administrator writing Python and Bash automation, "
            "and I have built full-stack projects: Slide Scribe (Next.js, TypeScript, Supabase, Gemini) "
            "and Stream CVs (Node.js, REST APIs)."
        )
        headline = "Software Engineer | Full-Stack"
    elif role_type == "entry":
        proof = (
            "I completed my M.Sc. in Computer Science (Mumbai University, 2024-2026) and have about 1 year of "
            "hands-on experience as a Linux Administrator managing 800+ virtual machines and 40+ backup servers. "
            "I built a Hypervisor Management Platform (Linux, KVM, Python) and an Incremental Backup & DR Agent protecting 200+ machines."
        )
        headline = "Graduate Trainee | Cloud Support"
    else:
        # Standard DevOps / Cloud / Linux Admin
        proof = (
            "I have about 1 year of experience as a Linux Administrator at IdeaStack Pvt Solution Ltd, Mumbai, "
            "where I monitor and maintain 800+ virtual machines and manage 40+ backup servers on KVM-based Linux environments. "
            "I also write Python and Bash automation and work with Docker and Git, which matches the skills in your job description."
        )
        headline = "Linux Administrator | DevOps"

    # Logistics line (only what post requested)
    logistics = ""
    if requested_details:
        parts = []
        if requested_details.get("notice_period"):
            parts.append(f"Notice period: {requested_details['notice_period']}")
        if requested_details.get("ctc"):
            parts.append(f"Current/Expected CTC: {requested_details['ctc']}")
        if parts:
            logistics = "\n" + " | ".join(parts)

    body_text = f"""{greeting}

{purpose}

{proof}{logistics}

I have attached my resume for your review. I would be glad to discuss how I can contribute to your team. Thank you for your time and consideration.

Best regards,
Harsh Singh
{headline}
+91 9326707697 | Harshs9326@gmail.com
LinkedIn: https://www.linkedin.com/in/harsh-singh-11947b2ab/ | GitHub: https://github.com/Harsh-singh-9326
"""

    body_html = f"""<div style="font-family: Arial, sans-serif; font-size: 14px; color: #1e293b; line-height: 1.5;">
<p>{greeting}</p>
<p>{purpose}</p>
<p>{proof}</p>
{f'<p><b>Requested Details:</b> {logistics.strip()}</p>' if logistics else ''}
<p>I have attached my resume for your review. I would be glad to discuss how I can contribute to your team. Thank you for your time and consideration.</p>
<p>Best regards,<br/>
<b>Harsh Singh</b><br/>
{headline}<br/>
+91 9326707697 | <a href="mailto:Harshs9326@gmail.com">Harshs9326@gmail.com</a><br/>
<a href="https://www.linkedin.com/in/harsh-singh-11947b2ab/">LinkedIn</a> | <a href="https://github.com/Harsh-singh-9326">GitHub</a> | <a href="https://harshsingh9326.lovable.app/">Portfolio</a>
</p>
</div>"""

    return {
        "subject": subject,
        "body_text": body_text.strip(),
        "body_html": body_html.strip()
    }

def create_mime_message(to_email: str, subject: str, body_text: str, body_html: str, resume_pdf_path: str) -> MIMEMultipart:
    """
    Builds RFC822 compliant MIME message with attached PDF resume.
    """
    msg = MIMEMultipart("mixed")
    msg["To"] = to_email
    msg["From"] = "Harsh Singh <Harshs9326@gmail.com>"
    msg["Subject"] = subject

    msg_alt = MIMEMultipart("alternative")
    msg_alt.attach(MIMEText(body_text, "plain", "utf-8"))
    msg_alt.attach(MIMEText(body_html, "html", "utf-8"))
    msg.attach(msg_alt)

    if resume_pdf_path and os.path.exists(resume_pdf_path):
        filename = os.path.basename(resume_pdf_path)
        with open(resume_pdf_path, "rb") as f:
            pdf_data = f.read()
        part = MIMEApplication(pdf_data, _subtype="pdf")
        part.add_header("Content-Disposition", "attachment", filename=filename)
        msg.attach(part)

    return msg

def send_smtp_email(to_email: str, subject: str, body_text: str, body_html: str, resume_pdf_path: str, smtp_host: str = None, smtp_port: int = None, smtp_user: str = None, smtp_password: str = None) -> dict:
    """
    Sends email via SMTP (e.g. Gmail smtp.gmail.com:587) with attachment.
    """
    host = smtp_host or os.getenv("SMTP_HOST", "smtp.gmail.com")
    port = int(smtp_port or os.getenv("SMTP_PORT", 587))
    user = smtp_user or os.getenv("SMTP_USER", "Harshs9326@gmail.com")
    password = smtp_password or os.getenv("SMTP_PASSWORD", "")

    if not password:
        return {
            "success": False,
            "error": "No SMTP Password configured. Please enter your Gmail App Password to send automatically, or use the 1-click Gmail Web Compose / Mailto button."
        }

    try:
        msg = create_mime_message(to_email, subject, body_text, body_html, resume_pdf_path)
        server = smtplib.SMTP(host, port, timeout=15)
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(user, password)
        server.sendmail(user, [to_email], msg.as_string())
        server.quit()
        return {"success": True, "message": f"Email successfully dispatched to {to_email} via SMTP!"}
    except Exception as e:
        return {"success": False, "error": f"SMTP dispatch failed: {str(e)}"}

def generate_mailto_url(to_email: str, subject: str, body_text: str) -> str:
    params = {
        "subject": subject,
        "body": body_text
    }
    return f"mailto:{to_email}?{urllib.parse.urlencode(params)}"
