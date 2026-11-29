import os
import logging
from typing import Dict, Any, List
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from reportlab.lib import colors

from app.config import settings

logger = logging.getLogger(__name__)

class DocumentGenerator:
    """
    Generates pristine, 100% ATS-friendly PDF and DOCX resume documents.
    ATS Rules followed:
    - Standard letter size, 0.6 inch margins.
    - Single column linear flow (no multi-column tables or text boxes).
    - Standard fonts (Helvetica for PDF, Calibri/Arial for DOCX).
    - Clear hierarchical section headings (EXPERIENCE, SKILLS, EDUCATION, CERTIFICATIONS).
    - Uncluttered bullet points for parseability.
    """
    
    @staticmethod
    def generate_docx(resume_data: Dict[str, Any], output_path: str) -> str:
        doc = Document()
        # Page margins
        for section in doc.sections:
            section.top_margin = Inches(0.6)
            section.bottom_margin = Inches(0.6)
            section.left_margin = Inches(0.6)
            section.right_margin = Inches(0.6)
            
        # Header / Name
        name_p = doc.add_paragraph()
        name_run = name_p.add_run(resume_data.get("full_name", "Cloud & DevOps Engineer"))
        name_run.font.size = Pt(20)
        name_run.font.bold = True
        name_run.font.name = "Calibri"
        name_p.paragraph_format.space_after = Pt(2)
        
        # Contact Line
        contacts = []
        if resume_data.get("email"): contacts.append(resume_data["email"])
        if resume_data.get("phone"): contacts.append(resume_data["phone"])
        if resume_data.get("location"): contacts.append(resume_data["location"])
        if resume_data.get("linkedin_url"): contacts.append(resume_data["linkedin_url"])
        if resume_data.get("github_url"): contacts.append(resume_data["github_url"])
        
        contact_p = doc.add_paragraph(" | ".join(contacts))
        contact_p.paragraph_format.space_after = Pt(10)
        
        # Professional Summary
        doc.add_heading("PROFESSIONAL SUMMARY", level=1)
        summary_p = doc.add_paragraph(resume_data.get("targeted_summary", ""))
        summary_p.paragraph_format.space_after = Pt(10)
        
        # Technical Skills
        doc.add_heading("TECHNICAL SKILLS", level=1)
        skills_grouped = resume_data.get("highlighted_skills", [])
        if isinstance(skills_grouped, list):
            for skill_cat in skills_grouped:
                cat_name = skill_cat.get("category", "Core Competencies")
                skill_list = skill_cat.get("skills", [])
                skill_str = ", ".join(skill_list) if isinstance(skill_list, list) else str(skill_list)
                p = doc.add_paragraph()
                r_cat = p.add_run(f"{cat_name}: ")
                r_cat.bold = True
                p.add_run(skill_str)
                p.paragraph_format.space_after = Pt(2)
        
        doc.add_paragraph().paragraph_format.space_after = Pt(6)
        
        # Professional Experience
        doc.add_heading("PROFESSIONAL EXPERIENCE", level=1)
        for exp in resume_data.get("optimized_experience", []):
            role_p = doc.add_paragraph()
            title_run = role_p.add_run(exp.get("title", ""))
            title_run.bold = True
            role_p.add_run(f" | {exp.get('company', '')}")
            if exp.get("location"):
                role_p.add_run(f" ({exp.get('location')})")
            dates = f" — {exp.get('start_date', '')} - {exp.get('end_date', 'Present')}"
            r_date = role_p.add_run(dates)
            r_date.italic = True
            role_p.paragraph_format.space_after = Pt(2)
            
            for bp in exp.get("bullet_points", []):
                bp_p = doc.add_paragraph(bp, style="List Bullet")
                bp_p.paragraph_format.space_after = Pt(2)
                
            doc.add_paragraph().paragraph_format.space_after = Pt(4)
            
        # Certifications
        certs = resume_data.get("certifications", [])
        if certs:
            doc.add_heading("CERTIFICATIONS", level=1)
            for cert in certs:
                cp = doc.add_paragraph(style="List Bullet")
                c_run = cp.add_run(f"{cert.get('name', '')} - {cert.get('issuer', '')}")
                c_run.bold = True
                if cert.get("issue_date"):
                    cp.add_run(f" ({cert.get('issue_date')})")
                cp.paragraph_format.space_after = Pt(2)
                
        # Education
        edus = resume_data.get("educations", [])
        if edus:
            doc.add_heading("EDUCATION", level=1)
            for edu in edus:
                ep = doc.add_paragraph()
                e_run = ep.add_run(f"{edu.get('degree', '')} in {edu.get('field_of_study', '')}")
                e_run.bold = True
                ep.add_run(f" | {edu.get('institution', '')}")
                if edu.get("start_year") or edu.get("end_year"):
                    ep.add_run(f" ({edu.get('start_year', '')} - {edu.get('end_year', '')})")
                ep.paragraph_format.space_after = Pt(2)
                
        doc.save(output_path)
        return output_path

    @staticmethod
    def generate_pdf(resume_data: Dict[str, Any], output_path: str) -> str:
        doc = SimpleDocTemplate(
            output_path,
            pagesize=letter,
            leftMargin=36,
            rightMargin=36,
            topMargin=36,
            bottomMargin=36
        )
        
        styles = getSampleStyleSheet()
        
        # Custom Clean ATS Styles
        name_style = ParagraphStyle(
            'ATSName',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=18,
            leading=22,
            textColor=colors.HexColor("#1A202C")
        )
        contact_style = ParagraphStyle(
            'ATSContact',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#4A5568")
        )
        section_style = ParagraphStyle(
            'ATSSection',
            parent=styles['Heading2'],
            fontName='Helvetica-Bold',
            fontSize=11,
            leading=14,
            textColor=colors.HexColor("#2B6CB0"),
            spaceBefore=10,
            spaceAfter=4
        )
        body_style = ParagraphStyle(
            'ATSBody',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#2D3748")
        )
        job_header_style = ParagraphStyle(
            'ATSJobHeader',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#1A202C")
        )
        bullet_style = ParagraphStyle(
            'ATSBullet',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=9,
            leading=12.5,
            leftIndent=14,
            firstLineIndent=-10,
            textColor=colors.HexColor("#2D3748"),
            spaceAfter=3
        )
        
        story = []
        
        # Name
        full_name = resume_data.get("full_name", "Cloud & DevOps Engineer")
        story.append(Paragraph(full_name, name_style))
        story.append(Spacer(1, 4))
        
        # Contacts
        contacts = []
        if resume_data.get("email"): contacts.append(resume_data["email"])
        if resume_data.get("phone"): contacts.append(resume_data["phone"])
        if resume_data.get("location"): contacts.append(resume_data["location"])
        if resume_data.get("linkedin_url"): contacts.append(resume_data["linkedin_url"])
        if resume_data.get("github_url"): contacts.append(resume_data["github_url"])
        
        story.append(Paragraph(" &bull; ".join(contacts), contact_style))
        story.append(Spacer(1, 6))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E0"), spaceBefore=2, spaceAfter=8))
        
        # Professional Summary
        story.append(Paragraph("PROFESSIONAL SUMMARY", section_style))
        story.append(Paragraph(resume_data.get("targeted_summary", ""), body_style))
        story.append(Spacer(1, 6))
        
        # Technical Skills
        story.append(Paragraph("TECHNICAL SKILLS", section_style))
        skills_grouped = resume_data.get("highlighted_skills", [])
        if isinstance(skills_grouped, list):
            for skill_cat in skills_grouped:
                cat_name = skill_cat.get("category", "Core Competencies")
                skill_list = skill_cat.get("skills", [])
                skill_str = ", ".join(skill_list) if isinstance(skill_list, list) else str(skill_list)
                story.append(Paragraph(f"<b>{cat_name}:</b> {skill_str}", body_style))
        story.append(Spacer(1, 6))
        
        # Experience
        story.append(Paragraph("PROFESSIONAL EXPERIENCE", section_style))
        for exp in resume_data.get("optimized_experience", []):
            role_header = f"<b>{exp.get('title', '')}</b> | {exp.get('company', '')}"
            if exp.get("location"):
                role_header += f" ({exp.get('location')})"
            role_header += f" <font color='#718096'>({exp.get('start_date', '')} – {exp.get('end_date', 'Present')})</font>"
            story.append(Paragraph(role_header, job_header_style))
            story.append(Spacer(1, 3))
            
            for bp in exp.get("bullet_points", []):
                story.append(Paragraph(f"&bull; {bp}", bullet_style))
            story.append(Spacer(1, 4))
            
        # Certifications
        certs = resume_data.get("certifications", [])
        if certs:
            story.append(Paragraph("CERTIFICATIONS", section_style))
            for cert in certs:
                cert_text = f"&bull; <b>{cert.get('name', '')}</b> — {cert.get('issuer', '')}"
                if cert.get("issue_date"):
                    cert_text += f" ({cert.get('issue_date')})"
                story.append(Paragraph(cert_text, bullet_style))
            story.append(Spacer(1, 6))
            
        # Education
        edus = resume_data.get("educations", [])
        if edus:
            story.append(Paragraph("EDUCATION", section_style))
            for edu in edus:
                edu_text = f"<b>{edu.get('degree', '')}</b> in {edu.get('field_of_study', '')} | {edu.get('institution', '')}"
                if edu.get("start_year") or edu.get("end_year"):
                    edu_text += f" ({edu.get('start_year', '')} – {edu.get('end_year', '')})"
                story.append(Paragraph(edu_text, body_style))
                
        doc.build(story)
        return output_path

document_generator = DocumentGenerator()
