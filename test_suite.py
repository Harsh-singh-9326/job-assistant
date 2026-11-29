import os
import uuid
import unittest
import datetime
from pypdf import PdfReader
from fastapi.testclient import TestClient

from models import init_db, SessionLocal, RawItem, Job, Contact, Application, SendLog
from extractor import extract_emails, extract_urls, is_job_post, check_post_age, evaluate_fit, parse_job_post
from resume_service import generate_tailored_resume
from email_service import compose_application_email, create_mime_message
from app import app

class TestJobAssistantEngine(unittest.TestCase):

    def setUp(self):
        init_db()
        self.client = TestClient(app)

    def test_01_obfuscated_email_extraction(self):
        sample = """
        Reach out to us:
        1. Standard: harsh.support@cloudscale.io
        2. Obfuscated bracket: founder [at] nextgeninfra [dot] tech
        3. Obfuscated parens: careers(at)startuphub.com
        4. Word obfuscated: hr at devopscorp dot com
        """
        emails = extract_emails(sample)
        self.assertIn("harsh.support@cloudscale.io", emails)
        self.assertIn("founder@nextgeninfra.tech", emails)
        self.assertIn("careers@startuphub.com", emails)
        self.assertIn("hr@devopscorp.com", emails)
        self.assertEqual(len(emails), 4)

    def test_02_url_classification(self):
        sample = """
        Apply via our ATS at https://jobs.lever.co/apex/1234 or visit our site at https://apex.io.
        Also see form: https://forms.gle/abcdef123
        """
        urls = extract_urls(sample)
        apply_links = [u["url"] for u in urls if u["is_apply"]]
        self.assertIn("https://jobs.lever.co/apex/1234", apply_links)
        self.assertIn("https://forms.gle/abcdef123", apply_links)
        non_apply = [u["url"] for u in urls if not u["is_apply"]]
        self.assertIn("https://apex.io", non_apply)

    def test_03_date_gate_warning(self):
        old_post = "We are hiring! Note: posted 3 weeks ago for Linux Administrator."
        fresh_post = "Urgent requirement posted yesterday for DevOps Engineer."
        
        _, is_old, _ = check_post_age(old_post)
        self.assertTrue(is_old, "Post from 3 weeks ago must trigger >14 days gate.")

        _, is_fresh_old, is_unknown = check_post_age(fresh_post)
        self.assertFalse(is_fresh_old)

    def test_04_fit_evaluator(self):
        good_jd = """
        Hiring a Linux Administrator!
        Requirements:
        - 1-2 years experience
        - Solid Linux, KVM, Docker, Python scripting, and AWS knowledge.
        - Experience maintaining virtual machines and backup servers is a plus.
        """
        score, reasons, mismatches = evaluate_fit(good_jd, "Linux Administrator")
        self.assertGreaterEqual(score, 80, "DevOps/Linux role with matching skills should score >= 80%")
        self.assertEqual(len(mismatches), 0)

        bad_jd = """
        Looking for a Lead Architect with 8+ years of experience in Enterprise Java and Oracle DB.
        """
        bad_score, _, bad_mismatches = evaluate_fit(bad_jd, "Lead Architect")
        self.assertLess(bad_score, 60)
        self.assertGreater(len(bad_mismatches), 0)

    def test_05_tailored_resume_exact_1_page_qa(self):
        pdf_path = generate_tailored_resume("CloudFlow Technologies", "DevOps Engineer")
        self.assertTrue(os.path.exists(pdf_path))
        
        # Verify page count is strictly 1
        reader = PdfReader(pdf_path)
        self.assertEqual(len(reader.pages), 1, "Tailored PDF must fit exactly on 1 page A4.")
        
        # Verify selectable text contains key confirmed metrics
        text = reader.pages[0].extract_text()
        self.assertIn("800+", text)
        self.assertIn("Oct 2025", text)
        self.assertIn("HARSH SINGH", text.upper())

    def test_06_email_composition_and_mime(self):
        comp = compose_application_email("CloudFlow", "DevOps Engineer")
        self.assertIn("Application for DevOps Engineer - Harsh Singh", comp["subject"])
        self.assertIn("800+ production virtual machines", comp["body_text"])
        self.assertIn("https://harshsingh9326.lovable.app/", comp["body_text"])

        # Test MIME building
        pdf_path = generate_tailored_resume("CloudFlow", "DevOps Engineer")
        mime = create_mime_message("recruiter@cloudflow.io", comp["subject"], comp["body_text"], comp["body_html"], pdf_path)
        self.assertEqual(mime["To"], "recruiter@cloudflow.io")
        self.assertEqual(mime["Subject"], comp["subject"])

    def test_07_end_to_end_ingest_and_approval_flow(self):
        unique_id = uuid.uuid4().hex[:6]
        post_text = f"""
        Company Alpha-{unique_id} is hiring!
        Role: Linux & Cloud Support Engineer
        Location: Remote (India)
        Experience: 1-2 years
        Skills required: Linux, Docker, KVM, Python, Bash, AWS.
        Send your resume to: hiring_{unique_id} [at] alpha{unique_id} [dot] com
        """
        # Ingest
        resp = self.client.post("/api/ingest", json={"raw_text": post_text, "source_type": "paste"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "success")
        job_id = data["job_id"]

        # Approve
        app_resp = self.client.post(f"/api/approve/{job_id}")
        self.assertEqual(app_resp.status_code, 200)
        app_data = app_resp.json()
        self.assertEqual(app_data["status"], "ok")
        self.assertIn("gmail_compose_url", app_data)

        # Anti-collision check: try to approve same email within 30 days
        dup_resp = self.client.post(f"/api/approve/{job_id}")
        self.assertEqual(dup_resp.status_code, 400)
        self.assertIn("30-day anti-spam guard", dup_resp.json()["detail"])

if __name__ == "__main__":
    unittest.main()
