import re
import os
import io
import pdfplumber
from pypdf import PdfReader
import docx

# Comprehensive Tech Skills Taxonomy with canonical naming & aliases
SKILL_TAXONOMY = {
    # Systems, Virtualization & OS
    "Linux": ["linux", "rhel", "ubuntu", "debian", "centos", "redhat", "unix", "posix"],
    "KVM": ["kvm", "qemu", "qemu-kvm", "kernel-based virtual machine"],
    "Virtualization": ["virtualization", "hypervisor", "hypervisors", "vmware", "esxi", "proxmox"],
    "Bash": ["bash", "shell", "shell scripting", "sh", "zsh"],
    "Windows Server": ["windows server", "windows basics", "powershell", "active directory"],
    
    # Cloud, Networking & Infrastructure
    "AWS": ["aws", "amazon web services", "ec2", "s3", "vpc", "iam", "rds", "route 53", "cloudwatch", "lambda", "eks"],
    "Azure": ["azure", "microsoft azure", "azure devops"],
    "GCP": ["gcp", "google cloud", "google cloud platform"],
    "Terraform": ["terraform", "tf"],
    "Ansible": ["ansible"],
    "CloudFormation": ["cloudformation"],
    "GitOps": ["gitops", "argocd", "argo-cd", "flux"],
    "WireGuard": ["wireguard", "wireguard vpn", "vpn"],
    "Networking": ["networking", "tcp/ip", "dns", "http/https", "http", "https", "vlan", "bridge networking", "load balancers", "ipam", "firewall", "iptables", "ssh"],
    
    # Containers & CI/CD
    "Docker": ["docker", "containerization", "containers", "dockerfile", "docker-compose"],
    "Kubernetes": ["kubernetes", "k8s", "helm", "kubectl"],
    "CI/CD": ["ci/cd", "ci-cd", "continuous integration", "continuous deployment"],
    "Jenkins": ["jenkins"],
    "GitHub Actions": ["github actions", "github action"],
    "GitLab CI/CD": ["gitlab ci", "gitlab ci/cd", "gitlab-ci"],
    "Git": ["git", "github", "gitlab", "bitbucket", "version control"],
    
    # Monitoring & Observability
    "Prometheus": ["prometheus"],
    "Grafana": ["grafana"],
    "ELK Stack": ["elk stack", "elk", "elasticsearch", "logstash", "kibana"],
    "Datadog": ["datadog"],
    "Monitoring": ["monitoring", "observability", "alerting", "metrics", "logs"],
    
    # Languages & Backend
    "Python": ["python", "python3", "py"],
    "Go": ["go", "golang"],
    "JavaScript": ["javascript", "js", "ecmascript"],
    "TypeScript": ["typescript", "ts"],
    "Node.js": ["nodejs", "node.js", "node"],
    "Java": ["java", "core java", "j2ee"],
    "C++": ["c++", "cpp"],
    "C#": ["c#", "csharp", ".net", "dotnet"],
    "REST APIs": ["rest api", "rest apis", "restful", "rest endpoints", "api design"],
    "FastAPI": ["fastapi"],
    "Flask": ["flask"],
    "Django": ["django"],
    "Express": ["express", "expressjs", "express.js"],
    "Next.js": ["nextjs", "next.js"],
    "React": ["react", "reactjs", "react.js"],
    "Tailwind CSS": ["tailwind", "tailwindcss"],
    
    # Databases & Storage
    "PostgreSQL": ["postgresql", "postgres", "psql"],
    "MySQL": ["mysql"],
    "MongoDB": ["mongodb", "mongo"],
    "Redis": ["redis"],
    "SQL": ["sql", "sqlite", "relational database"],
    "Filesystems": ["ext4", "ntfs", "zfs", "btrfs", "filesystem", "filesystems"],
    
    # Methodologies, AI & Tools
    "Agile": ["agile", "scrum", "kanban", "sprints", "jira"],
    "AI / LLMs": ["ai", "generative ai", "gemini", "chatgpt", "copilot", "claude", "llm", "llms"],
    "System Design": ["system design", "distributed systems", "high availability", "scalability", "disaster recovery"],
    "noVNC": ["novnc", "vnc"]
}

ALIAS_TO_SKILL = {}
for canonical, aliases in SKILL_TAXONOMY.items():
    ALIAS_TO_SKILL[canonical.lower()] = canonical
    for a in aliases:
        ALIAS_TO_SKILL[a.lower()] = canonical

SECTION_PATTERNS = {
    "summary": [
        r'\b(professional\s+summary|summary|profile|about\s+me|career\s+objective|objective|executive\s+summary)\b'
    ],
    "skills": [
        r'\b(technical\s+skills|skills\s*(?:&|and)?\s*competencies|tech\s+stack|core\s+competencies|technologies|skills)\b'
    ],
    "experience": [
        r'\b(professional\s+experience|work\s+experience|employment\s+history|work\s+history|experience|career\s+history|internships?)\b'
    ],
    "projects": [
        r'\b(key\s+projects|selected\s+projects|personal\s+projects|academic\s+projects|projects)\b'
    ],
    "education": [
        r'\b(education(?:al\s+background)?|academic\s+background|academics|qualifications?)\b'
    ],
    "certifications": [
        r'\b(certifications?|licenses?|credentials?|certificates?)\b'
    ]
}

def detect_section_header(line):
    line_clean = re.sub(r'^[#*\-=_~0-9.\s]+', '', line).strip()
    words = line_clean.split()
    # A section header is typically 1 to 5 words without colon-separated long lists
    if 1 <= len(words) <= 5 and not (":" in line_clean and len(words) > 3):
        line_lower = line_clean.lower()
        for sec, patterns in SECTION_PATTERNS.items():
            for p in patterns:
                if re.search(p, line_lower):
                    return sec
    return None

def extract_text_from_pdf(file_bytes):
    """
    Extracts text using pdfplumber with fallback to pypdf.
    Captures both raw glyph streams and embedded PDF hyperlink annotations.
    """
    text = ""
    hyperlinks = []
    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                t = page.extract_text(layout=True)
                if t: text += t + "\n"
                else: text += (page.extract_text() or "") + "\n"
                
                if hasattr(page, "hyperlinks") and page.hyperlinks:
                    for h in page.hyperlinks:
                        uri = h.get("uri")
                        if uri and uri not in hyperlinks: hyperlinks.append(uri)
                elif hasattr(page, "annots") and page.annots:
                    for a in page.annots:
                        uri = a.get("uri") or (a.get("A") and a.get("A").get("URI"))
                        if uri and uri not in hyperlinks: hyperlinks.append(uri)
    except Exception as e:
        print("pdfplumber extraction note:", e)

    # Fallback to pypdf
    if len(text.strip()) < 50 or len(hyperlinks) == 0:
        try:
            reader = PdfReader(io.BytesIO(file_bytes))
            for page in reader.pages:
                if len(text.strip()) < 50:
                    t = page.extract_text()
                    if t: text += t + "\n"
                annots = page.get("/Annots") or []
                for annot in annots:
                    obj = annot.get_object()
                    if obj and "/A" in obj and "/URI" in obj["/A"]:
                        uri = obj["/A"]["/URI"]
                        if uri and uri not in hyperlinks:
                            hyperlinks.append(uri)
        except Exception as e2:
            print("pypdf fallback note:", e2)

    return text, hyperlinks

def extract_text_from_docx(file_bytes):
    doc = docx.Document(io.BytesIO(file_bytes))
    full_text = []
    hyperlinks = []
    for p in doc.paragraphs:
        full_text.append(p.text)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                full_text.append(cell.text)
    try:
        for rel in doc.part.rels.values():
            if "hyperlink" in rel.reltype:
                hyperlinks.append(rel.target_ref)
    except Exception:
        pass
    return "\n".join(full_text), hyperlinks

def parse_contact_deep(text, hyperlinks=[]):
    contact = {
        "name": "",
        "email": "",
        "phone": "",
        "location": "",
        "linkedin": "",
        "github": "",
        "portfolio": "",
        "other_links": []
    }

    all_links = set(hyperlinks)
    # Match naked URLs and full protocol links
    url_matches = re.findall(r'(?:https?:\/\/)?(?:www\.)?([a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+(?:\/[^\s,;<>|)]+)?)', text)
    for u in url_matches:
        full_u = u if u.startswith("http") else "https://" + u
        all_links.add(full_u)

    INVALID_DOMAINS = ["b.sc", "m.sc", "node.js", "next.js", "react.js", "vue.js", "schemas.openxmlformats", "w3.org", "google.com"]
    for l in all_links:
        ll = l.lower()
        if any(inv in ll for inv in INVALID_DOMAINS):
            continue
        if "linkedin.com" in ll:
            contact["linkedin"] = l
        elif "github.com" in ll:
            contact["github"] = l
        elif any(ext in ll for ext in [".lovable.app", ".vercel.app", ".netlify.app", ".dev", ".me", ".io", "portfolio"]) and not contact["portfolio"]:
            contact["portfolio"] = l
        elif not any(x in ll for x in ["microsoft.com", "credly.com", "coursera.org", "cisco.com"]):
            contact["other_links"].append(l)

    # Email
    emails = re.findall(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+', text)
    if emails:
        contact["email"] = emails[0].strip()

    # Phone
    phones = re.findall(r'(?:\+?91[\s-]?)?[6-9]\d{9}|\+?\d{1,3}[-.\s]?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}', text)
    if phones:
        contact["phone"] = phones[0].strip()

    # Name: First 1-3 non-empty lines that don't contain contact tokens
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    for l in lines[:5]:
        if any(token in l.lower() for token in ["@", "http", "www", "github", "linkedin", "phone", "curriculum", "resume", "summary", "experience"]):
            continue
        words = re.findall(r'[a-zA-Z]+', l)
        if 2 <= len(words) <= 4:
            contact["name"] = " ".join(words)
            break

    # Location
    loc_match = re.search(r'([A-Z][a-zA-Z\s]+,\s*(?:India|USA|UK|Canada|Germany|Remote))', text)
    if loc_match:
        contact["location"] = loc_match.group(1).strip()
    elif "mumbai" in text.lower():
        contact["location"] = "Mumbai, India"

    return contact

def split_resume_sections(text):
    sections = {
        "summary": [],
        "skills": [],
        "experience": [],
        "projects": [],
        "education": [],
        "certifications": [],
        "other": []
    }
    current_sec = "summary"
    lines = text.split("\n")

    for raw_line in lines:
        line = raw_line.strip()
        if not line: continue
        
        detected = detect_section_header(line)
        if detected:
            current_sec = detected
        else:
            sections[current_sec].append(line)

    result = {}
    for sec, lines_list in sections.items():
        result[sec] = "\n".join(lines_list).strip()
    return result

def extract_skills_dual_source(raw_text, skills_section_text=""):
    """
    Combines:
    1. Direct token parsing from the Skills section (splitting by comma, colon, bullet, parens).
    2. Comprehensive taxonomy matching across the entire document.
    3. Normalization and canonical deduplication.
    """
    found_skills = set()

    # 1. Direct parsing from Skills section lines
    target_text = skills_section_text or raw_text
    for line in target_text.split("\n"):
        line = line.strip()
        if not line: continue
        # Strip category prefix like 'Cloud & IaC:' or 'Operating Systems:'
        if ":" in line:
            line = line.split(":", 1)[1]
        
        # Split tokens by comma, semicolon, bullet, pipe
        parts = re.split(r'[,;•|]', line)
        for p in parts:
            clean = p.strip()
            # Clean trailing/leading dangling parens
            clean = re.sub(r'^[(\[\s]+|[)\]\s]+$', '', clean)
            if not clean or len(clean) < 2 or len(clean) > 40: continue
            
            # Unpack parentheses like 'AWS (EC2, S3)' or 'Linux (RHEL/Ubuntu)'
            if "(" in clean and ")" in clean:
                main_part = clean.split("(")[0].strip()
                inside = clean[clean.find("(")+1:clean.find(")")]
                if main_part: found_skills.add(main_part)
                for sub in re.split(r'[,/]', inside):
                    sub_c = re.sub(r'^[(\[\s]+|[)\]\s]+$', '', sub.strip())
                    if sub_c: found_skills.add(sub_c)
            else:
                found_skills.add(clean)

    # 2. Taxonomy matching across entire document
    text_lower = raw_text.lower()
    for alias, canonical in ALIAS_TO_SKILL.items():
        pattern = r'(?<![a-zA-Z0-9])' + re.escape(alias) + r'(?![a-zA-Z0-9])'
        if re.search(pattern, text_lower):
            found_skills.add(canonical)

    # 3. Canonical Normalization & Deduplication
    normalized = set()
    for s in found_skills:
        s_clean = s.strip()
        s_lower = s_clean.lower()
        if s_lower in ALIAS_TO_SKILL:
            normalized.add(ALIAS_TO_SKILL[s_lower])
        elif len(s_clean) >= 2 and not s_clean.isdigit():
            # Keep clean custom skill
            normalized.add(s_clean)

    return sorted(list(normalized))

# Alias for backwards compatibility with app.py
extract_and_deduplicate_skills = extract_skills_dual_source

def parse_full_resume(file_bytes, filename=""):
    filename_lower = filename.lower()
    hyperlinks = []
    if filename_lower.endswith(".docx"):
        raw_text, hyperlinks = extract_text_from_docx(file_bytes)
    elif filename_lower.endswith(".pdf"):
        raw_text, hyperlinks = extract_text_from_pdf(file_bytes)
    else:
        try:
            raw_text = file_bytes.decode("utf-8")
        except Exception:
            raw_text = file_bytes.decode("latin-1", errors="ignore")

    sections = split_resume_sections(raw_text)
    contact = parse_contact_deep(raw_text, hyperlinks)
    skills = extract_skills_dual_source(raw_text, sections.get("skills", ""))

    return {
        "contact": contact,
        "skills": skills,
        "summary": sections.get("summary", ""),
        "experience": sections.get("experience", ""),
        "projects": sections.get("projects", ""),
        "education": sections.get("education", ""),
        "certifications": sections.get("certifications", ""),
        "raw_text": raw_text
    }
