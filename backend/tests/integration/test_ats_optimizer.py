import pytest
import os
from pypdf import PdfReader
from docx import Document
from app.services.ats_optimizer import ats_optimizer
from app.services.document_generator import document_generator
from app.models.job import JobPosting

@pytest.mark.asyncio
async def test_ats_resume_and_cover_letter_generation(test_db, verified_user_profile):
    user, profile = verified_user_profile
    job = JobPosting(
        source="test",
        title="AWS Cloud & Infrastructure Engineer",
        company_name="Vanguard Cloud Systems",
        location="Remote",
        description_raw="Seeking AWS Cloud Engineer with EC2, VPC, Terraform, and Linux administration skills.",
        required_skills=["AWS", "Terraform", "Linux", "Docker"],
        fingerprint="fp-vanguard-test-1"
    )
    test_db.add(job)
    await test_db.commit()

    tailored_resume = await ats_optimizer.optimize_for_job(
        db=test_db,
        user=user,
        profile=profile,
        job=job
    )
    assert tailored_resume is not None
    assert tailored_resume.pdf_path is not None
    assert tailored_resume.docx_path is not None
    assert os.path.exists(tailored_resume.pdf_path)
    assert os.path.exists(tailored_resume.docx_path)
    assert os.path.getsize(tailored_resume.pdf_path) > 1000
    assert os.path.getsize(tailored_resume.docx_path) > 1000

    # Verify PDF content and formatting
    reader = PdfReader(tailored_resume.pdf_path)
    pdf_text = "".join([p.extract_text() for p in reader.pages])
    assert "Alex Mercer" in pdf_text
    assert "PROFESSIONAL SUMMARY" in pdf_text
    assert "TECHNICAL SKILLS" in pdf_text
    assert "EXPERIENCE" in pdf_text or "PROFESSIONAL EXPERIENCE" in pdf_text

    # Verify DOCX content
    doc = Document(tailored_resume.docx_path)
    docx_text = "\n".join([p.text for p in doc.paragraphs])
    assert "Alex Mercer" in docx_text
    assert "CloudScale Systems" in docx_text

    # Verify Anti-Hallucination: candidate does NOT have 'Cobol' or 'Assembly'
    assert "Cobol" not in pdf_text
    assert "Assembly" not in pdf_text

@pytest.mark.asyncio
async def test_document_generator_standalone():
    sample_data = {
        "full_name": "Alex Mercer",
        "email": "alex.mercer@devops-agent.local",
        "phone": "+1 (555) 345-6789",
        "location": "New York, NY",
        "linkedin_url": "https://linkedin.com/in/alex-mercer",
        "github_url": "https://github.com/alex-mercer",
        "targeted_summary": "High-performing Cloud Engineer specialized in AWS and automated infrastructure.",
        "highlighted_skills": [
            {"category": "Cloud & DevOps", "skills": ["AWS", "Docker", "Terraform", "Linux"]}
        ],
        "optimized_experience": [
            {
                "company": "CloudScale Systems",
                "title": "Cloud Engineer",
                "location": "Remote",
                "start_date": "2023-01",
                "end_date": "Present",
                "bullet_points": ["Automated AWS infrastructure deployments using Terraform."]
            }
        ],
        "certifications": [{"name": "AWS Solutions Architect", "issuer": "AWS", "issue_date": "2023"}],
        "educations": [{"institution": "State University", "degree": "B.S. Computer Science", "end_year": "2021"}]
    }

    out_pdf = "/tmp/test_standalone_resume.pdf"
    out_docx = "/tmp/test_standalone_resume.docx"

    pdf_res = document_generator.generate_pdf(sample_data, out_pdf)
    docx_res = document_generator.generate_docx(sample_data, out_docx)

    assert os.path.exists(pdf_res) and os.path.getsize(pdf_res) > 500
    assert os.path.exists(docx_res) and os.path.getsize(docx_res) > 500
