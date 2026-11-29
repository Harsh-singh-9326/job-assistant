import os
import json
from docx import Document
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

os.makedirs("/home/ubuntu/autonomous-job-agent/backend/tests/fixtures/resumes", exist_ok=True)

# 1. Generate Verified Test Candidate Resume (PDF)
pdf_path = "/home/ubuntu/autonomous-job-agent/backend/tests/fixtures/resumes/alex_mercer_resume.pdf"
c = canvas.Canvas(pdf_path, pagesize=letter)
c.drawString(50, 750, "Alex Mercer")
c.drawString(50, 735, "Email: alex.mercer@devops-agent.local | Phone: +1 (555) 345-6789 | Location: New York, NY")
c.drawString(50, 720, "LinkedIn: https://www.linkedin.com/in/alex-mercer-cloud | GitHub: https://github.com/alex-mercer")
c.drawString(50, 690, "PROFESSIONAL SUMMARY")
c.drawString(50, 675, "Cloud and DevOps Engineer with 3 years of hands-on experience in AWS infrastructure,")
c.drawString(50, 660, "Linux administration (Ubuntu, RHEL), Docker containerization, and Terraform automation.")
c.drawString(50, 630, "TECHNICAL SKILLS")
c.drawString(50, 615, "Cloud: AWS (EC2, S3, VPC, IAM, CloudWatch, Route53, RDS)")
c.drawString(50, 600, "DevOps & CI/CD: Docker, GitHub Actions, Terraform, Jenkins basics, Kubernetes basics")
c.drawString(50, 585, "Operating Systems & Scripting: Linux (Ubuntu, RHEL, CentOS), Bash Scripting, Python, Git")
c.drawString(50, 555, "PROFESSIONAL EXPERIENCE")
c.drawString(50, 540, "Cloud & DevOps Specialist | CloudScale Systems (2023 - Present)")
c.drawString(50, 525, "- Architected and deployed AWS VPC environments with multi-AZ EC2 and S3.")
c.drawString(50, 510, "- Automated infrastructure provisioning using Terraform modules and GitHub Actions.")
c.drawString(50, 495, "- Maintained production Ubuntu/RHEL Linux servers with 99.9% uptime.")
c.drawString(50, 470, "Junior Linux Administrator | DataCore Networks (2021 - 2023)")
c.drawString(50, 455, "- Managed user permissions, SSH security, and Bash shell scripts for server maintenance.")
c.drawString(50, 440, "- Configured iptables, systemd services, and automated daily backups.")
c.drawString(50, 410, "EDUCATION & CERTIFICATIONS")
c.drawString(50, 395, "B.S. in Computer Science - State University (2021)")
c.drawString(50, 380, "AWS Certified Solutions Architect - Associate (2023)")
c.save()

# 2. Generate Verified Test Candidate Resume (DOCX)
docx_path = "/home/ubuntu/autonomous-job-agent/backend/tests/fixtures/resumes/alex_mercer_resume.docx"
doc = Document()
doc.add_heading("Alex Mercer", level=0)
doc.add_paragraph("alex.mercer@devops-agent.local | +1 (555) 345-6789 | New York, NY | https://www.linkedin.com/in/alex-mercer-cloud")
doc.add_heading("PROFESSIONAL SUMMARY", level=1)
doc.add_paragraph("Cloud and DevOps Engineer with 3 years of hands-on experience in AWS infrastructure, Linux administration (Ubuntu, RHEL), Docker containerization, and Terraform automation.")
doc.add_heading("TECHNICAL SKILLS", level=1)
doc.add_paragraph("Cloud: AWS (EC2, S3, VPC, IAM, CloudWatch, Route53, RDS)\nDevOps: Docker, GitHub Actions, Terraform, Git\nLinux: Ubuntu, RHEL, Bash, Python")
doc.add_heading("EXPERIENCE", level=1)
doc.add_paragraph("Cloud & DevOps Specialist | CloudScale Systems (2023 - Present)\n- Deployed AWS infrastructure with Terraform\n- Automated CI/CD pipelines")
doc.add_heading("EDUCATION", level=1)
doc.add_paragraph("B.S. in Computer Science - State University (2021)")
doc.save(docx_path)

# 3. Generate Non-technical / Unqualified Resume (PDF)
non_tech_pdf = "/home/ubuntu/autonomous-job-agent/backend/tests/fixtures/resumes/chef_resume.pdf"
c2 = canvas.Canvas(non_tech_pdf, pagesize=letter)
c2.drawString(50, 750, "Chef Gordon")
c2.drawString(50, 735, "Email: gordon@bistro.local | Phone: +1 (555) 999-1234 | Location: Chicago, IL")
c2.drawString(50, 700, "PROFESSIONAL SUMMARY")
c2.drawString(50, 685, "Master Executive Chef with 10 years experience in French cuisine, menu design, and kitchen management.")
c2.drawString(50, 650, "SKILLS: Culinary Arts, Pastry, Sautéing, Wine Pairing, Food Safety")
c2.save()

print("Resumes successfully generated in fixtures/resumes/")
