import re
import smtplib
import ssl
import time
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

class EmailService:
    """
    SMTP Connection, Verification, and Live Dispatch Service.
    Supports Gmail App Passwords, Outlook/Office 365, Zoho, and custom SMTP relays.
    """

    def test_smtp_connection(
        self,
        smtp_host: str,
        smtp_port: int,
        username: str,
        password: str,
        use_tls: bool = True,
        use_ssl: bool = False,
        from_name: str = "AgentHunt AI",
        test_recipient: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Tests the SMTP server connection, authenticates, and sends a live verification test email.
        """
        start_time = time.time()
        smtp_host = (smtp_host or "").strip()
        username = (username or "").strip()
        # Clean password (strip spaces if user pasted a 16-char Google App Password like 'abcd efgh ijkl mnop')
        password = (password or "").replace(" ", "").strip()
        test_to = (test_recipient or username).strip()

        if not smtp_host:
            return {"status": "error", "message": "SMTP Host is required (e.g. smtp.gmail.com)."}
        if not username:
            return {"status": "error", "message": "SMTP Username/Email is required."}
        if not password:
            return {"status": "error", "message": "SMTP App Password is required."}

        server = None
        try:
            # 1. Connect
            if use_ssl or smtp_port == 465:
                context = ssl.create_default_context()
                server = smtplib.SMTP_SSL(smtp_host, smtp_port, context=context, timeout=15)
            else:
                server = smtplib.SMTP(smtp_host, smtp_port, timeout=15)
                server.ehlo()
                if use_tls:
                    context = ssl.create_default_context()
                    server.starttls(context=context)
                    server.ehlo()

            # 2. Authenticate
            server.login(username, password)

            # 3. Send Verification Email
            if test_to:
                msg = MIMEMultipart("alternative")
                msg["Subject"] = "✅ AgentHunt AI - SMTP Verification Successful"
                msg["From"] = f"{from_name} <{username}>"
                msg["To"] = test_to
                now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

                text_content = (
                    f"Hello,\n\n"
                    f"Your SMTP email configuration has been successfully verified by AgentHunt AI!\n\n"
                    f"• Verified Host: {smtp_host}:{smtp_port}\n"
                    f"• Sender Address: {username}\n"
                    f"• Verification Timestamp: {now_str}\n\n"
                    f"Your autonomous agent is now authorized to dispatch cold applications and recruiter outreach directly from your inbox.\n\n"
                    f"Best regards,\nAgentHunt AI System"
                )

                html_content = f"""
                <div style="font-family: Arial, sans-serif; max-width: 560px; margin: 0 auto; padding: 24px; border: 1px solid #e2e8f0; rounded-2xl; background: #ffffff;">
                    <div style="text-align: center; margin-bottom: 20px;">
                        <div style="display: inline-block; width: 48px; height: 48px; line-height: 48px; border-radius: 12px; background: #2563eb; color: #ffffff; font-size: 24px; font-weight: bold;">
                            AH
                        </div>
                        <h2 style="color: #0f172a; margin: 12px 0 4px 0; font-size: 20px;">SMTP Connection Verified!</h2>
                        <p style="color: #64748b; font-size: 13px; margin: 0;">Autonomous Recruitment Email Dispatcher</p>
                    </div>

                    <div style="background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 10px; padding: 14px; margin-bottom: 20px;">
                        <p style="color: #166534; font-size: 13px; margin: 0; font-weight: bold;">
                            ✓ Test email delivered successfully from your email account.
                        </p>
                    </div>

                    <table style="width: 100%; border-collapse: collapse; font-size: 13px; color: #334155; margin-bottom: 20px;">
                        <tr style="border-bottom: 1px solid #f1f5f9;">
                            <td style="padding: 8px 0; font-weight: bold; color: #64748b;">SMTP Host:</td>
                            <td style="padding: 8px 0; text-align: right; font-family: monospace;">{smtp_host}:{smtp_port}</td>
                        </tr>
                        <tr style="border-bottom: 1px solid #f1f5f9;">
                            <td style="padding: 8px 0; font-weight: bold; color: #64748b;">Sender Account:</td>
                            <td style="padding: 8px 0; text-align: right; font-weight: bold;">{username}</td>
                        </tr>
                        <tr>
                            <td style="padding: 8px 0; font-weight: bold; color: #64748b;">Verified At:</td>
                            <td style="padding: 8px 0; text-align: right;">{now_str}</td>
                        </tr>
                    </table>

                    <p style="font-size: 12px; color: #64748b; line-height: 1.5; margin: 0;">
                        You can now use 1-click email application and recruiter outreach features on AgentHunt AI. All emails will be sent directly through your authenticated SMTP credentials.
                    </p>
                </div>
                """

                msg.attach(MIMEText(text_content, "plain"))
                msg.attach(MIMEText(html_content, "html"))
                server.sendmail(username, [test_to], msg.as_string())

            latency = round((time.time() - start_time) * 1000, 1)
            return {
                "status": "success",
                "message": f"SMTP connection verified and test email delivered to {test_to}!",
                "latency_ms": latency,
                "verified_at": datetime.now(timezone.utc).isoformat(),
                "host": smtp_host,
                "port": smtp_port,
                "user": username
            }

        except smtplib.SMTPAuthenticationError as e:
            err_msg = str(e)
            if "gmail" in smtp_host.lower():
                helpful_tip = (
                    "Gmail Authentication Failed. Google requires a 16-character 'App Password' instead of your regular password. "
                    "Make sure 2-Step Verification is turned ON in your Google Account, then go to myaccount.google.com/apppasswords to generate an App Password."
                )
            else:
                helpful_tip = "Incorrect SMTP username or password. Please double-check your credentials."
            return {"status": "error", "message": helpful_tip, "technical_details": err_msg}

        except smtplib.SMTPConnectError as e:
            return {
                "status": "error",
                "message": f"Could not connect to {smtp_host}:{smtp_port}. Please check the host name and port.",
                "technical_details": str(e)
            }
        except Exception as e:
            logger.error(f"SMTP verification error: {e}")
            return {
                "status": "error",
                "message": f"SMTP Error: {str(e)}",
                "technical_details": str(e)
            }
        finally:
            if server:
                try:
                    server.quit()
                except Exception:
                    pass

    def send_email(
        self,
        smtp_host: str,
        smtp_port: int,
        username: str,
        password: str,
        to_email: str,
        subject: str,
        body_text: str,
        from_name: Optional[str] = None,
        use_tls: bool = True,
        use_ssl: bool = False,
        attachment_bytes: Optional[bytes] = None,
        attachment_filename: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Sends an email (with optional PDF resume attachment) to a recipient.
        """
        smtp_host = (smtp_host or "").strip()
        username = (username or "").strip()
        password = (password or "").replace(" ", "").strip()
        to_email = (to_email or "").strip()

        if not all([smtp_host, username, password, to_email]):
            raise ValueError("Incomplete SMTP credentials or recipient email address.")

        # Anti-ban daily send throttle per sender address
        from app.config import settings
        today_key = f"{username.lower()}:{datetime.now(timezone.utc).strftime('%Y-%m-%d')}"
        if not hasattr(self, "_daily_send_counts"):
            self._daily_send_counts: Dict[str, int] = {}
        sent_today = self._daily_send_counts.get(today_key, 0)
        max_per_day = getattr(settings, "SMTP_MAX_EMAILS_PER_DAY", 20)
        if sent_today >= max_per_day:
            raise ValueError(
                f"Daily anti-spam limit reached ({max_per_day} emails/day for {username}). "
                "Wait until tomorrow to protect your sender reputation."
            )

        server = None
        try:
            if use_ssl or smtp_port == 465:
                context = ssl.create_default_context()
                server = smtplib.SMTP_SSL(smtp_host, smtp_port, context=context, timeout=20)
            else:
                server = smtplib.SMTP(smtp_host, smtp_port, timeout=20)
                server.ehlo()
                if use_tls:
                    context = ssl.create_default_context()
                    server.starttls(context=context)
                    server.ehlo()

            server.login(username, password)

            # Strict RFC 5322 header sanitation: completely eliminate \r and \n from headers
            clean_subject = " ".join(str(subject or "Application").replace("\r", " ").replace("\n", " ").split()).strip()
            clean_from = " ".join(str(from_name or username).replace("\r", " ").replace("\n", " ").split()).strip()
            clean_to = "".join(str(to_email or "").replace("\r", "").replace("\n", "").split()).strip()

            msg = MIMEMultipart()
            msg["Subject"] = clean_subject
            msg["From"] = f"{clean_from} <{username}>"
            msg["To"] = clean_to

            msg.attach(MIMEText(body_text, "plain"))

            # Attachment
            if attachment_bytes and attachment_filename:
                # Sanitize filename: never include internal UUIDs, user IDs, or hash values
                clean_filename = attachment_filename
                if re.search(r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}', clean_filename) or re.search(r'_[0-9a-fA-F]{6,}\.', clean_filename):
                    # Replace hashes with clean candidate name
                    clean_filename = re.sub(r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}_?', '', clean_filename)
                    clean_filename = re.sub(r'_[0-9a-fA-F]{4,8}\.', '.', clean_filename)
                    safe_sender = re.sub(r'[^a-zA-Z0-9]+', '_', clean_from).strip('_') or "Candidate"
                    if clean_filename.startswith("Resume_"):
                        clean_filename = f"{safe_sender}_{clean_filename}"
                    if not clean_filename.endswith(".pdf"):
                        clean_filename = f"{safe_sender}_Resume.pdf"

                part = MIMEBase("application", "pdf")
                part.set_payload(attachment_bytes)
                encoders.encode_base64(part)
                part.add_header(
                    "Content-Disposition",
                    f'attachment; filename="{clean_filename}"'
                )
                msg.attach(part)

            server.sendmail(username, [to_email], msg.as_string())
            self._daily_send_counts[today_key] = sent_today + 1
            return {
                "status": "success",
                "to": to_email,
                "sent_at": datetime.now(timezone.utc).isoformat(),
                "daily_sent_count": sent_today + 1,
                "daily_limit": max_per_day,
            }
        finally:
            if server:
                try:
                    server.quit()
                except Exception:
                    pass

email_service = EmailService()
