import json

jobs = []

# 1. 25 AWS Cloud Engineer / Support roles (Mid, Junior, Senior)
for i in range(1, 26):
    is_senior = i > 18
    is_junior = i <= 8
    prefix = "Senior " if is_senior else ("Junior " if is_junior else "")
    jobs.append({
        "id": f"aws-job-{i}",
        "title": f"{prefix}AWS Cloud Engineer - Core Infrastructure {i}",
        "company": f"CloudTech AWS-{i}",
        "location": "Remote" if i % 2 == 0 else "New York, NY",
        "category_domain": "Cloud",
        "required_skills": ["AWS", "EC2", "S3", "VPC", "IAM", "CloudWatch"] + (["Terraform"] if i % 2 == 0 else ["Bash"]),
        "experience_min": 5 if is_senior else (1 if is_junior else 3),
        "description": f"Seeking a {prefix}AWS Cloud Engineer to manage AWS infrastructure, VPC peering, IAM roles, and cloud automation.",
        "expected_match_tier": "Low Match" if is_senior else ("Excellent Match" if not is_junior else "Strong Match")
    })

# 2. 25 DevOps / CI/CD / Platform roles
for i in range(1, 26):
    is_senior = i > 18
    is_junior = i <= 8
    prefix = "Staff " if is_senior else ("Junior " if is_junior else "")
    jobs.append({
        "id": f"devops-job-{i}",
        "title": f"{prefix}DevOps & CI/CD Engineer {i}",
        "company": f"DevOpsCorp-{i}",
        "location": "Remote" if i % 3 == 0 else "San Francisco, CA",
        "category_domain": "DevOps",
        "required_skills": ["Docker", "CI/CD", "GitHub Actions", "Terraform", "Linux"] + (["Kubernetes"] if i % 2 == 0 else []),
        "experience_min": 6 if is_senior else (0 if is_junior else 2),
        "description": f"Responsible for building and maintaining automated CI/CD pipelines, containerizing services with Docker, and Terraform IaC.",
        "expected_match_tier": "Low Match" if is_senior else ("Excellent Match" if not is_junior else "Strong Match")
    })

# 3. 25 Linux Systems Administrator / Support Engineer roles
for i in range(1, 26):
    is_senior = i > 20
    is_junior = i <= 10
    prefix = "Principal " if is_senior else ("Associate " if is_junior else "")
    jobs.append({
        "id": f"linux-job-{i}",
        "title": f"{prefix}Linux Systems Administrator {i}",
        "company": f"LinuxOps-{i}",
        "location": "Remote" if i % 2 == 0 else "Austin, TX",
        "category_domain": "Linux",
        "required_skills": ["Linux", "Ubuntu", "RHEL", "Bash", "SSH", "System Administration"] + (["AWS"] if i % 3 == 0 else []),
        "experience_min": 7 if is_senior else (1 if is_junior else 2),
        "description": f"Manage enterprise Linux server fleet (Ubuntu/RHEL), optimize system performance, configure shell scripts and systemd services.",
        "expected_match_tier": "Low Match" if is_senior else "Strong Match"
    })

# 4. 15 Transferable / Related roles (Datadog, Datacenter, Cloud Support, Network)
for i in range(1, 16):
    jobs.append({
        "id": f"related-job-{i}",
        "title": f"Infrastructure Operations Specialist {i}",
        "company": f"NetOps-{i}",
        "location": "Remote",
        "category_domain": "Related",
        "required_skills": ["Datadog", "Jenkins", "Ansible", "TCP/IP"], # Uses transferable mappings: Prometheus->Datadog, GitHub Actions->Jenkins
        "experience_min": 2,
        "description": f"Maintain observability dashboards (Datadog), manage Jenkins jobs, and troubleshoot network infrastructure.",
        "expected_match_tier": "Potential Match"
    })

# 5. 10 Unrelated / Non-match roles
unrelated_titles = [
    ("Executive Chef - Fine Dining", ["Culinary Arts", "Menu Planning", "Food Safety"]),
    ("Senior Corporate Accountant", ["GAAP", "QuickBooks", "Tax Compliance", "Payroll"]),
    ("Dental Hygienist", ["Oral Prophylaxis", "Radiology", "Patient Care"]),
    ("Creative Graphic Designer", ["Adobe Photoshop", "Illustrator", "Typography", "Figma"]),
    ("Real Estate Broker", ["Lead Generation", "Closing", "Contract Negotiation"]),
    ("Kindergarten Teacher", ["Early Childhood Education", "Classroom Management", "Curriculum"]),
    ("Automotive Master Technician", ["Engine Diagnostics", "Brake Systems", "Transmission Repair"]),
    ("Content Marketing Strategist", ["SEO Writing", "Social Media Copy", "Google Analytics", "Canva"]),
    ("Licensed Massage Therapist", ["Deep Tissue", "Swedish Massage", "Anatomy"]),
    ("Commercial Airline Pilot", ["FAA Certification", "Instrument Flight", "Boeing 737", "Crew Coordination"])
]

for idx, (title, skills) in enumerate(unrelated_titles, 1):
    jobs.append({
        "id": f"unrelated-job-{idx}",
        "title": title,
        "company": f"UnrelatedCorp-{idx}",
        "location": "Chicago, IL",
        "category_domain": "Non-Matching",
        "required_skills": skills,
        "experience_min": 3,
        "description": f"Full time position for {title}. Must have proven experience in {', '.join(skills)}.",
        "expected_match_tier": "Low Match"
    })

with open("/home/ubuntu/autonomous-job-agent/backend/tests/fixtures/dataset_100_jobs.py", "w") as f:
    f.write(f"# Auto-generated 100 representative job descriptions dataset\nDATASET_100_JOBS = {json.dumps(jobs, indent=2)}\n")

print(f"Dataset generated successfully with {len(jobs)} jobs!")
