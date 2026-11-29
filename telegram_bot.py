import os
import re
import time
import logging
import urllib.parse
import httpx
from typing import Optional, Dict, Any

from models import SessionLocal, Job, Contact, Application, SendLog
from extractor import parse_job_post
from resume_service import generate_tailored_resume
from email_service import compose_application_email, send_smtp_email

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("telegram_bot")

# Load .env file
env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
if os.path.exists(env_path):
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ[k.strip()] = v.strip().strip('"').strip("'")

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "").strip()
TELEGRAM_API = f"https://api.telegram.org/bot{TOKEN}"

def send_telegram_message(chat_id: int, text: str, reply_markup: Optional[dict] = None) -> dict:
    if not TOKEN:
        return {}
    url = f"{TELEGRAM_API}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        with httpx.Client(timeout=10) as client:
            res = client.post(url, json=payload)
            return res.json()
    except Exception as e:
        logger.error(f"Error sending message: {e}")
        return {}

def send_telegram_document(chat_id: int, file_path: str, caption: str = "") -> dict:
    if not TOKEN or not os.path.exists(file_path):
        return {}
    url = f"{TELEGRAM_API}/sendDocument"
    try:
        with open(file_path, "rb") as f:
            files = {"document": (os.path.basename(file_path), f, "application/pdf")}
            data = {"chat_id": chat_id, "caption": caption}
            with httpx.Client(timeout=20) as client:
                res = client.post(url, data=data, files=files)
                return res.json()
    except Exception as e:
        logger.error(f"Error sending document: {e}")
        return {}

def process_job_text_or_url(chat_id: int, raw_input: str):
    send_telegram_message(chat_id, "⚡ <b>Received!</b> Scraping job posting & tailoring 1-page ATS resume for Harsh Singh...")

    db = SessionLocal()
    try:
        parsed = parse_job_post(raw_input)
        title = parsed["title"]
        company = parsed["company"]
        fit_score = parsed["fit_score"]
        emails = parsed["emails"]
        apply_links = parsed["apply_links"]

        # Save to DB
        job = Job(
            company=company,
            title=title,
            location="Mumbai / Remote, India",
            work_mode="Remote",
            jd_clean_text=raw_input,
            fit_score=fit_score,
            status="AWAITING_APPROVAL"
        )
        db.add(job)
        db.flush()

        for e in emails:
            db.add(Contact(job_id=job.id, type="EMAIL", value=e))
        for l in apply_links:
            db.add(Contact(job_id=job.id, type="LINK", value=l))
        db.flush()

        # Build Tailored PDF Resume
        pdf_path = generate_tailored_resume(company, title)

        # Compose HR-friendly Email adhering to Harsh Singh's master prompt
        email_data = compose_application_email(
            company=company,
            role=title,
            subject_override=parsed.get("required_subject", ""),
            location="Mumbai / Remote",
            role_type="infra"
        )

        app_rec = Application(
            job_id=job.id,
            method="EMAIL" if emails else "LINK",
            resume_path=pdf_path,
            subject=email_data["subject"],
            body_text=email_data["body_text"],
            body_html=email_data["body_html"],
            status="AWAITING_APPROVAL"
        )
        db.add(app_rec)
        db.commit()

        # 1. Send Tailored PDF Document to chat
        send_telegram_document(
            chat_id=chat_id,
            file_path=pdf_path,
            caption=f"📄 <b>Tailored 1-Page ATS Resume</b> for {company} ({title})"
        )

        # 2. Prepare Direct Gmail Compose URL
        recipient = emails[0] if emails else "recruiter@company.com"
        gmail_url = f"https://mail.google.com/mail/?view=cm&fs=1&to={urllib.parse.quote(recipient)}&su={urllib.parse.quote(email_data['subject'])}&body={urllib.parse.quote(email_data['body_text'])}"

        # 3. Inline Action Buttons
        inline_keyboard = {
            "inline_keyboard": [
                [
                    {"text": "🚀 Send via SMTP (Default)", "callback_data": f"smtp:{job.id}"},
                    {"text": "✉️ Open in Gmail Web", "url": gmail_url}
                ]
            ]
        }
        if apply_links:
            inline_keyboard["inline_keyboard"].append([
                {"text": "🔗 Open Career / Apply Page", "url": apply_links[0]}
            ])

        # 4. Send Summary & Pitch to Telegram
        summary_msg = f"""🎯 <b>Job Processed!</b>
<b>Company:</b> {company}
<b>Role:</b> {title}
<b>Match Score:</b> {fit_score}% FIT (Linux Admin, KVM, Docker, Python)
<b>Recruiter Email:</b> {recipient}

✉️ <b>Tailored Email Pitch (Harsh Singh):</b>
<code>Subject: {email_data['subject']}

{email_data['body_text']}</code>

<i>Click below to dispatch via SMTP with PDF attached, or open in Gmail:</i>"""

        send_telegram_message(chat_id, summary_msg, reply_markup=inline_keyboard)

    except Exception as e:
        logger.error(f"Error processing job: {e}")
        send_telegram_message(chat_id, f"❌ <b>Error processing job:</b> {str(e)}")
    finally:
        db.close()

def handle_callback_query(callback: dict):
    cb_id = callback["id"]
    data = callback.get("data", "")
    chat_id = callback["message"]["chat"]["id"]

    if data.startswith("smtp:"):
        job_id = data.split(":")[1]
        db = SessionLocal()
        try:
            job = db.query(Job).filter(Job.id == job_id).first()
            if not job or not job.applications:
                send_telegram_message(chat_id, "❌ Application not found.")
                return

            app_rec = job.applications[0]
            emails = [c.value for c in job.contacts if c.type == "EMAIL"]
            if not emails:
                send_telegram_message(chat_id, "⚠️ No recruiter email found for this job to send via SMTP. Please use the career apply link.")
                return

            pwd = SMTP_PASSWORD or os.getenv("SMTP_PASSWORD", "")
            if not pwd:
                send_telegram_message(chat_id, "⚠️ No SMTP Password configured in backend. Please set <code>SMTP_PASSWORD</code> or use the <b>Open in Gmail Web</b> button.")
                return

            res = send_smtp_email(
                to_email=emails[0],
                subject=app_rec.subject,
                body_text=app_rec.body_text,
                body_html=app_rec.body_html,
                resume_pdf_path=app_rec.resume_path,
                smtp_password=pwd
            )

            if res.get("success"):
                job.status = "SENT"
                app_rec.status = "SENT"
                db.add(SendLog(recipient_email=emails[0], company_name=job.company))
                db.commit()
                send_telegram_message(chat_id, f"✅ <b>Successfully Dispatched via SMTP!</b>\n\nSent to: <code>{emails[0]}</code>\nSubject: {app_rec.subject}\nResume PDF attached.\nCheck your Gmail 'Sent' folder.")
            else:
                send_telegram_message(chat_id, f"❌ <b>SMTP Dispatch Failed:</b>\n{res.get('error')}\n\nPlease click <b>Open in Gmail Web</b> to send.")
        finally:
            db.close()

def run_telegram_bot_loop():
    if not TOKEN:
        logger.warning("No TELEGRAM_BOT_TOKEN set. Telegram bot is idle waiting for token.")
        return

    logger.info("Starting Telegram Bot listener loop...")
    offset = 0

    while True:
        try:
            url = f"{TELEGRAM_API}/getUpdates"
            params = {"offset": offset, "timeout": 25}
            with httpx.Client(timeout=30) as client:
                res = client.get(url, params=params)
                if res.status_code == 200:
                    updates = res.json().get("result", [])
                    for u in updates:
                        offset = u["update_id"] + 1

                        # Handle button clicks
                        if "callback_query" in u:
                            handle_callback_query(u["callback_query"])
                            continue

                        # Handle messages
                        if "message" in u:
                            msg = u["message"]
                            chat_id = msg["chat"]["id"]
                            text = msg.get("text") or msg.get("caption") or ""

                            if text.startswith("/start") or text.startswith("/help"):
                                send_telegram_message(
                                    chat_id,
                                    "👋 <b>Welcome to Harsh Singh's Autonomous Job Assistant!</b>\n\n"
                                    "Simply <b>share or paste any LinkedIn job link, post text, or career URL</b> here.\n\n"
                                    "The bot will automatically:\n"
                                    "1. Scrape the job posting\n"
                                    "2. Score match against your Linux & Cloud background\n"
                                    "3. Generate a tailored 1-page ATS PDF resume\n"
                                    "4. Generate a 90-word HR-friendly email pitch\n"
                                    "5. Send the PDF & 1-click dispatch buttons right to you!"
                                )
                                continue

                            if text.strip():
                                process_job_text_or_url(chat_id, text)

        except Exception as e:
            logger.error(f"Telegram polling error: {e}")
            time.sleep(3)
        time.sleep(1)

if __name__ == "__main__":
    run_telegram_bot_loop()
