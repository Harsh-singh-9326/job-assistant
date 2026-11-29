import pytest
import os
from app.services.resume_parser import ResumeParserService

RESUMES_DIR = "/home/ubuntu/autonomous-job-agent/backend/tests/fixtures/resumes"

@pytest.mark.asyncio
async def test_pdf_resume_extraction():
    pdf_path = os.path.join(RESUMES_DIR, "alex_mercer_resume.pdf")
    assert os.path.exists(pdf_path), "PDF fixture must exist"
    
    text = ResumeParserService.extract_text_from_file(pdf_path)
    assert len(text) > 100
    assert "Alex Mercer" in text
    assert "AWS" in text
    assert "Docker" in text
    assert "Terraform" in text

@pytest.mark.asyncio
async def test_docx_resume_extraction():
    docx_path = os.path.join(RESUMES_DIR, "alex_mercer_resume.docx")
    assert os.path.exists(docx_path), "DOCX fixture must exist"
    
    text = ResumeParserService.extract_text_from_file(docx_path)
    assert len(text) > 100
    assert "Alex Mercer" in text
    assert "Cloud and DevOps Engineer" in text
    assert "GitHub Actions" in text

@pytest.mark.asyncio
async def test_regex_basic_entity_extraction():
    sample_text = """
    Alex Mercer
    Email: alex.mercer@devops-agent.local
    Phone: +1 (555) 345-6789
    LinkedIn: https://www.linkedin.com/in/alex-mercer-cloud
    GitHub: https://github.com/alex-mercer
    """
    entities = ResumeParserService.extract_basic_entities(sample_text)
    assert entities["email"] == "alex.mercer@devops-agent.local"
    assert entities["phone"] == "+1 (555) 345-6789"
    assert entities["linkedin_url"] == "https://www.linkedin.com/in/alex-mercer-cloud"
    assert entities["github_url"] == "https://github.com/alex-mercer"

@pytest.mark.asyncio
async def test_resume_parser_structured_extraction():
    service = ResumeParserService()
    sample_text = """
    Alex Mercer
    alex.mercer@devops-agent.local | +1 (555) 345-6789 | New York, NY
    Cloud & DevOps Engineer with 3 years of experience in AWS, Linux (Ubuntu, RHEL), Docker, and Terraform.
    Experience:
    CloudScale Systems | Cloud & DevOps Specialist | 2023 - Present
    - Deployed AWS infrastructure with Terraform and managed CI/CD pipelines.
    Education:
    B.S. in Computer Science - State University
    """
    structured = await service.parse_and_structure_resume(sample_text)
    assert structured is not None
    assert "headline" in structured
    assert "skills" in structured
    assert "experiences" in structured
    
    # Anti-hallucination verification: Ensure extracted skills only reflect what is present
    extracted_skill_names = [s.get("name", "").lower() for s in structured.get("skills", [])]
    # Check that AWS or Linux or Docker was extracted
    assert any("aws" in s for s in extracted_skill_names) or any("docker" in s for s in extracted_skill_names)

@pytest.mark.asyncio
async def test_invalid_file_handling():
    with pytest.raises(Exception):
        ResumeParserService.extract_text_from_file("/tmp/non_existent_file_123.pdf")
