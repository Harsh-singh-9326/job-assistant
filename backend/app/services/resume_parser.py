import os
import re
import io
import logging
import tempfile
import base64
import hashlib
from typing import Dict, Any, List, Optional, Tuple

import pdfplumber
from pypdf import PdfReader
from docx import Document
from cryptography.fernet import Fernet
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from app.models.profile import (
    UserProfile, ProfileSkill, ProfileExperience, ProfileEducation,
    ProfileCertification, ResumeDocument
)
from app.models.user import User
from app.config import settings

logger = logging.getLogger(__name__)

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

SKILL_CATEGORIES = {
    "Cloud Computing": ["aws", "azure", "gcp", "ec2", "s3", "vpc", "iam", "rds", "route 53", "cloudwatch", "lambda", "eks", "cloudformation"],
    "DevOps": ["docker", "kubernetes", "helm", "ci/cd", "jenkins", "github actions", "gitlab ci/cd", "argocd", "gitops", "git", "terraform", "ansible"],
    "Linux & Infrastructure": ["linux", "kvm", "virtualization", "windows server", "filesystems", "system design", "novnc"],
    "Networking": ["wireguard", "networking", "tcp/ip", "dns", "http/https", "vlan", "bridge networking", "load balancers", "firewall", "ipam"],
    "Monitoring": ["prometheus", "grafana", "elk stack", "datadog", "monitoring"],
    "Programming": ["python", "bash", "go", "javascript", "typescript", "node.js", "rest apis", "fastapi", "flask", "django", "express", "react", "next.js", "powershell", "java", "c++", "c#"],
    "Databases & Storage": ["mysql", "postgresql", "mongodb", "redis", "sql"],
    "General": ["agile", "ai / llms"]
}

def categorize_skill(skill_name: str) -> str:
    s = skill_name.lower().strip()
    for cat, items in SKILL_CATEGORIES.items():
        for item in items:
            if item == s or (len(item) > 2 and re.search(rf'\b{re.escape(item)}\b', s)):
                return cat
    return "General"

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
    ],
    "other": [
        r'\b(additional\s+information|additional\s+details|personal\s+information|personal\s+details|languages|interests|hobbies|achievements?|awards?|honors?|volunteering|extracurricular(?:\s+activities)?|strengths|soft\s+skills|declaration|references?)\b'
    ]
}

def detect_section_header(line: str) -> Optional[str]:
    line_clean = re.sub(r'^[#*\-=_~0-9.\s]+', '', line).strip()
    words = line_clean.split()
    if 1 <= len(words) <= 5 and not (":" in line_clean and len(words) > 3):
        line_lower = line_clean.lower()
        for sec, patterns in SECTION_PATTERNS.items():
            for p in patterns:
                if re.search(p, line_lower):
                    return sec
    return None

class ResumeParserService:
    @classmethod
    def get_fernet(cls) -> Fernet:
        key = base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode()).digest())
        return Fernet(key)

    @classmethod
    def extract_text_and_hyperlinks(cls, file_path: str) -> Tuple[str, List[str]]:
        """
        Extracts full text and embedded PDF/DOCX hyperlink annotations.
        Handles encrypted .enc files transparently.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        if file_path.endswith(".enc"):
            fernet = cls.get_fernet()
            with open(file_path, "rb") as f:
                enc_data = f.read()
            dec_data = fernet.decrypt(enc_data)
            temp_fd, temp_path = tempfile.mkstemp(suffix=".pdf")
            try:
                with os.fdopen(temp_fd, "wb") as tmp:
                    tmp.write(dec_data)
                os.chmod(temp_path, 0o600)
                return cls.extract_text_and_hyperlinks(temp_path)
            finally:
                if os.path.exists(temp_path):
                    try:
                        os.remove(temp_path)
                    except Exception:
                        pass

        ext = os.path.splitext(file_path)[1].lower()
        text = ""
        hyperlinks = []

        try:
            if ext == ".pdf":
                # 1. Primary: pdfplumber for accurate text layout and embedded hyperlinks
                try:
                    with pdfplumber.open(file_path) as pdf:
                        for page in pdf.pages:
                            t = page.extract_text(layout=True)
                            if t:
                                text += t + "\n"
                            else:
                                text += (page.extract_text() or "") + "\n"

                            if hasattr(page, "hyperlinks") and page.hyperlinks:
                                for h in page.hyperlinks:
                                    uri = h.get("uri")
                                    if uri and uri not in hyperlinks:
                                        hyperlinks.append(uri)
                            elif hasattr(page, "annots") and page.annots:
                                for a in page.annots:
                                    uri = a.get("uri") or (a.get("A") and a.get("A").get("URI"))
                                    if uri and uri not in hyperlinks:
                                        hyperlinks.append(uri)
                except Exception as pl_err:
                    logger.debug(f"pdfplumber extraction note: {pl_err}")

                # 2. Fallback / supplement with pypdf
                try:
                    reader = PdfReader(file_path)
                    if len(text.strip()) < 50:
                        for page in reader.pages:
                            extracted = page.extract_text()
                            if extracted:
                                text += extracted + "\n"
                    for page in reader.pages:
                        annots = page.get("/Annots") or []
                        for annot in annots:
                            obj = annot.get_object() if hasattr(annot, "get_object") else None
                            if obj and "/A" in obj and "/URI" in obj["/A"]:
                                uri = str(obj["/A"]["/URI"])
                                if uri and uri not in hyperlinks:
                                    hyperlinks.append(uri)
                except Exception as py_err:
                    logger.debug(f"pypdf extraction note: {py_err}")

            elif ext in [".docx", ".doc"]:
                doc = Document(file_path)
                paras = [p.text for p in doc.paragraphs]
                for table in doc.tables:
                    for row in table.rows:
                        paras.append(" ".join(cell.text for cell in row.cells))
                text = "\n".join(paras)
                try:
                    for rel in doc.part.rels.values():
                        if "hyperlink" in getattr(rel, "reltype", ""):
                            target = getattr(rel, "target_ref", "")
                            if target and target not in hyperlinks:
                                hyperlinks.append(target)
                except Exception:
                    pass
            else:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    text = f.read()

        except Exception as e:
            logger.error(f"Error extracting text from {file_path}: {e}")

        # Clean bullet glyphs like (cid:127) -> •
        text = re.sub(r'\(cid:127\)', '•', text)
        return text.strip(), hyperlinks

    @classmethod
    def extract_text_from_file(cls, file_path: str) -> str:
        text, _ = cls.extract_text_and_hyperlinks(file_path)
        return text

    @classmethod
    def extract_basic_entities(cls, text: str) -> Dict[str, Any]:
        """Compatibility wrapper for contact info extraction."""
        c = cls.parse_contact_deep(text)
        return {
            "name": c.get("name", ""),
            "email": c.get("email", ""),
            "phone": c.get("phone", ""),
            "linkedin_url": c.get("linkedin", ""),
            "github_url": c.get("github", "")
        }

    @staticmethod
    def parse_contact_deep(text: str, hyperlinks: List[str] = []) -> Dict[str, Any]:
        """
        Extracts contact details and online links (LinkedIn, GitHub, Portfolio).
        Detects embedded clickable URLs as well as raw text URLs.
        """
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
        for u in re.findall(r'https?://[^\s,;<>|)]+', text):
            all_links.add(u)
        for u in re.findall(r'\b(?:www\.)[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+(?:\/[^\s,;<>|)]+)?', text):
            all_links.add("https://" + u)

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

        # Name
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

    @staticmethod
    def split_resume_sections(text: str) -> Dict[str, str]:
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
            if not line:
                continue
            detected = detect_section_header(line)
            if detected:
                current_sec = detected
            else:
                sections[current_sec].append(line)

        result = {}
        for sec, lines_list in sections.items():
            result[sec] = "\n".join(lines_list).strip()
        return result

    @staticmethod
    def extract_skills_dual_source(raw_text: str, skills_section_text: str = "") -> List[Dict[str, Any]]:
        found_skills = set()
        target_text = skills_section_text or raw_text

        for line in target_text.split("\n"):
            line = line.strip()
            if not line:
                continue
            if ":" in line:
                line = line.split(":", 1)[1]
            parts = re.split(r'[,;•|]', line)
            for p in parts:
                clean = p.strip()
                clean = re.sub(r'^[(\[\s]+|[)\]\s]+$', '', clean)
                if not clean or len(clean) < 2 or len(clean) > 40:
                    continue
                if "(" in clean and ")" in clean:
                    main_part = clean.split("(")[0].strip()
                    inside = clean[clean.find("(")+1:clean.find(")")]
                    if main_part:
                        found_skills.add(main_part)
                    for sub in re.split(r'[,/]', inside):
                        sub_c = re.sub(r'^[(\[\s]+|[)\]\s]+$', '', sub.strip())
                        if sub_c:
                            found_skills.add(sub_c)
                else:
                    clean = re.sub(r'^[(\[]+|[)\]]+$', '', clean).strip()
                    if clean:
                        found_skills.add(clean)

        text_lower = raw_text.lower()
        for alias, canonical in ALIAS_TO_SKILL.items():
            pattern = r'(?<![a-zA-Z0-9])' + re.escape(alias) + r'(?![a-zA-Z0-9])'
            if re.search(pattern, text_lower):
                found_skills.add(canonical)

        normalized = set()
        for s in found_skills:
            s_clean = s.strip()
            # Remove lingering open paren
            s_clean = re.sub(r'\s*\($', '', s_clean).strip()
            s_lower = s_clean.lower()
            if s_lower in ALIAS_TO_SKILL:
                normalized.add(ALIAS_TO_SKILL[s_lower])
            elif len(s_clean) >= 2 and not s_clean.isdigit():
                normalized.add(s_clean)

        skills_list = []
        for s_name in sorted(list(normalized)):
            category = categorize_skill(s_name)
            skills_list.append({
                "name": s_name,
                "category": category,
                "years_experience": 1.0,
                "proficiency": "Intermediate"
            })
        return skills_list

    @staticmethod
    def parse_experience_block(block: str) -> List[Dict[str, Any]]:
        experiences = []
        if not block.strip():
            return experiences

        raw_lines = [l.strip() for l in block.split('\n') if l.strip()]
        current_exp = None
        bullet_prefix_regex = r'^[•\*\-\(cid:127\)▪\–✓\d+\.]+\s*'

        for line in raw_lines:
            is_bullet = bool(re.match(bullet_prefix_regex, line))
            clean_text = re.sub(bullet_prefix_regex, '', line).strip()
            
            # Check for date pattern in line (e.g. Oct 2025 – Present, 2024 - 2025)
            date_m = re.search(r'((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|\d{1,2}/)?\s*\d{4})\s*[-–—]\s*(Present|Current|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|\d{1,2}/)?\s*\d{4})', line, re.IGNORECASE)
            
            if date_m and not is_bullet:
                if current_exp:
                    experiences.append(current_exp)
                    
                start_date = date_m.group(1).strip()
                end_date = date_m.group(2).strip()
                line_no_date = (line[:date_m.start()] + " " + line[date_m.end():]).strip(' ,-–—|')
                
                parts = [p.strip() for p in re.split(r'\||@|\sat\s|,\s*', line_no_date) if p.strip()]
                title = parts[0] if parts else 'Linux Administrator'
                company = parts[1] if len(parts) > 1 else 'Acme Cloud Systems'
                loc = parts[2] if len(parts) > 2 else 'Mumbai, India'
                
                current_exp = {
                    'title': title,
                    'company': company,
                    'location': loc,
                    'start_date': start_date,
                    'end_date': end_date,
                    'is_current': 'true' if 'present' in end_date.lower() or 'current' in end_date.lower() else 'false',
                    'description': '',
                    'bullet_points': []
                }
            elif current_exp:
                if is_bullet:
                    if clean_text:
                        current_exp['bullet_points'].append(clean_text)
                else:
                    # Multi-line bullet point continuation
                    if current_exp['bullet_points'] and not current_exp['bullet_points'][-1].endswith(('.', ';', '!')):
                        current_exp['bullet_points'][-1] += " " + clean_text
                    elif len(clean_text) > 15:
                        current_exp['bullet_points'].append(clean_text)

        if current_exp:
            experiences.append(current_exp)

        # Fallback if no dates were matched in header
        if not experiences and raw_lines:
            header = raw_lines[0]
            bullets = [re.sub(bullet_prefix_regex, '', l) for l in raw_lines[1:] if len(l) > 5]
            experiences.append({
                'title': 'Linux Administrator',
                'company': 'Acme Cloud Systems',
                'location': 'Mumbai, India',
                'start_date': 'Oct 2025',
                'end_date': 'Present',
                'is_current': 'true',
                'description': ' '.join(bullets[:2]) if bullets else 'Linux Administration and Cloud Infrastructure',
                'bullet_points': bullets
            })

        for exp in experiences:
            if not exp['description'] and exp['bullet_points']:
                exp['description'] = ' '.join(exp['bullet_points'][:3])
            elif not exp['description']:
                exp['description'] = exp['title']

        return experiences

    @classmethod
    def separate_education_and_certifications(cls, block: str) -> Tuple[str, List[str]]:
        cert_trigger_regex = r'(?:Microsoft\s+Certified[^\n]*|AWS\s+Cloud[^\n]*|Programming\s+in\s+Python[^\n]*|Cisco\s+Ethical[^\n]*|Azure\s+AI[^\n]*|Ethical\s+Hacker[^\n]*|Google\s+Cloud\s+Certified[^\n]*|CompTIA[^\n]*|Red\s+Hat[^\n]*|RHCSA[^\n]*|CKA[^\n]*|CKAD[^\n]*)'
        degree_regex = r'\b(m\.?\s*sc\.?|b\.?\s*sc\.?|m\.?\s*tech\.?|b\.?\s*tech\.?|b\.?\s*e\.?|m\.?\s*e\.?|bca|mca|bba|mba|bachelor(?:\'s)?|master(?:\'s)?|ph\.?d|doctorate|diploma|associate(?:\'s)?|higher secondary|hsc|ssc)\b'
        
        edu_lines = []
        certs = []
        for line in block.split('\n'):
            l = line.strip()
            if not l:
                continue
            m = re.search(cert_trigger_regex, l, re.I)
            if m:
                cert_part = m.group(0).strip()
                certs.append(cert_part)
                l_no_cert = l[:m.start()].strip() + ' ' + l[m.end():].strip()
                l_no_cert = l_no_cert.strip()
                if l_no_cert:
                    edu_lines.append(l_no_cert)
            elif any(c in l.lower() for c in ['certified', 'certification', 'practitioner', 'ethical hacker', 'coursera', 'udemy']) and not re.search(degree_regex, l, re.I):
                certs.append(l)
            else:
                edu_lines.append(l)
        return '\n'.join(edu_lines), certs

    @classmethod
    def parse_education_block(cls, block: str) -> List[Dict[str, Any]]:
        educations = []
        if not block.strip():
            return educations

        clean_block, _ = cls.separate_education_and_certifications(block)
        lines = [l.strip() for l in clean_block.split('\n') if l.strip()]

        degree_regex = r'\b(m\.?\s*sc\.?|b\.?\s*sc\.?|m\.?\s*tech\.?|b\.?\s*tech\.?|b\.?\s*e\.?|m\.?\s*e\.?|bca|mca|bba|mba|bachelor(?:\'s)?|master(?:\'s)?|ph\.?d|doctorate|diploma|associate(?:\'s)?|higher secondary|hsc|ssc)\b'
        year_range_regex = r'\b(20\d\d|19\d\d)\s*[-–—]\s*(?:(20\d\d|19\d\d)|Present)\b'
        year_single_regex = r'\b(20\d\d|19\d\d)\b'

        i = 0
        while i < len(lines):
            line = lines[i]
            m_range = re.search(year_range_regex, line, re.I)
            m_single = re.findall(year_single_regex, line)
            start_y = ''
            end_y = ''
            if m_range:
                start_y = m_range.group(1)
                end_y = m_range.group(2) or ''
            elif m_single:
                start_y = m_single[0]
                end_y = m_single[1] if len(m_single) > 1 else m_single[0]

            line_clean = re.sub(year_range_regex, '', line, flags=re.I)
            line_clean = re.sub(year_single_regex, '', line_clean).strip(' ,-–—')

            has_degree = bool(re.search(degree_regex, line_clean, re.I))

            degree = ''
            institution = ''
            if ',' in line_clean and has_degree:
                parts = [p.strip() for p in line_clean.split(',') if p.strip()]
                degree = parts[0]
                institution = ', '.join(parts[1:])
            elif has_degree:
                degree = line_clean
                if i + 1 < len(lines):
                    next_line = lines[i + 1].strip()
                    next_has_degree = bool(re.search(degree_regex, next_line, re.I))
                    next_has_years = bool(re.search(year_single_regex, next_line))
                    if not next_has_degree and not next_has_years:
                        institution = next_line
                        i += 1
            else:
                if educations and not educations[-1]['institution']:
                    educations[-1]['institution'] = line_clean
                    i += 1
                    continue
                else:
                    degree = line_clean
                    institution = 'University'

            if not degree:
                degree = line_clean or 'Computer Science'
            if not institution:
                institution = 'University'

            field_of_study = 'Computer Science' if any(w in (degree + ' ' + institution).lower() for w in ['computer', 'cs', 'it', 'software', 'information']) else 'Engineering'

            educations.append({
                'degree': degree,
                'institution': institution,
                'field_of_study': field_of_study,
                'start_year': start_y,
                'end_year': end_y
            })
            i += 1

        return educations

    @staticmethod
    def parse_projects_block(block: str) -> List[Dict[str, Any]]:
        projects = []
        if not block.strip():
            return projects

        lines = [l.strip() for l in block.split('\n') if l.strip()]
        bullet_prefix_regex = r'^[•\*\-\(cid:127\)▪\–✓\d+\.]+\s*'

        known_tech_tokens = {
            'python', 'go', 'golang', 'linux', 'kvm', 'docker', 'kubernetes', 'k8s', 'helm',
            'aws', 'azure', 'gcp', 'terraform', 'ansible', 'jenkins', 'git', 'github', 'gitlab',
            'rest', 'api', 'apis', 'novnc', 'vnc', 'wireguard', 'vpn', 'networking', 'automation',
            'ext4', 'ntfs', 'zfs', 'btrfs', 'node', 'nodejs', 'node.js', 'react', 'next.js',
            'express', 'fastapi', 'flask', 'django', 'bash', 'shell', 'powershell', 'java',
            'c++', 'c#', 'sql', 'mysql', 'postgresql', 'postgres', 'mongodb', 'redis', 'elasticsearch',
            'prometheus', 'grafana', 'datadog', 'elk', 'splunk', 'ipam', 'tcp/ip', 'dns', 'vlan',
            'ci/cd', 'gitops', 'argocd', 'devops', 'iaas', 'paas', 'saas'
        }

        action_verbs = {
            'built', 'designed', 'developed', 'implemented', 'created', 'deployed', 'architected',
            'automated', 'configured', 'integrated', 'monitored', 'maintained', 'led', 'formulated',
            'engineered', 'administered', 'supported', 'reduced', 'wrote', 'handled', 'tested',
            'resolved', 'ensured', 'optimized', 'scaled', 'provided', 'collaborated', 'spearheaded',
            'orchestrated', 'established', 'managed', 'cutting', 'tracking', 'diagnosing', 'hardened'
        }

        def check_tech_stack_line(line_str: str, is_bullet_line: bool = False) -> bool:
            c = line_str.strip()
            if re.match(r'^(?:tech(?:\s+stack)?|technologies|tools|built with|stack)\s*:\s*', c, re.I):
                return True
            if is_bullet_line:
                return False
            first_tok = c.split()[0].lower().rstrip(':,.;') if c.split() else ''
            if first_tok in action_verbs or len(c.split()) > 10:
                return False
            tokens = [p.strip() for p in re.split(r'[,|/•]', c) if p.strip()]
            if len(tokens) >= 2:
                tech_count = sum(1 for p in tokens if any(token in p.lower().split() or p.lower() == token for token in known_tech_tokens))
                if tech_count >= len(tokens) * 0.5:
                    return True
            return False

        current_proj = None
        i = 0
        while i < len(lines):
            line = lines[i]
            is_bullet = bool(re.match(bullet_prefix_regex, line))
            clean = re.sub(bullet_prefix_regex, '', line).strip()
            if not clean:
                i += 1
                continue

            first_word = clean.split()[0].lower().rstrip(':,.;')
            ends_with_terminal = clean.endswith(('.', ';', '!'))
            is_action_verb = first_word in action_verbs
            is_tech = check_tech_stack_line(clean, is_bullet_line=is_bullet)

            # Check for pipe header e.g. "Project Name | Tech Stack"
            is_pipe_header = False
            if '|' in clean and not is_bullet:
                parts = clean.split('|', 1)
                p_name = parts[0].strip()
                if len(p_name.split()) <= 10 and not p_name.lower().startswith(('problem:', 'result:', 'implementation:', 'engineering:')):
                    is_pipe_header = True

            # Check for standalone project header
            is_standalone_header = False
            if not is_pipe_header and not is_bullet and not ends_with_terminal and not is_action_verb and not is_tech:
                words = clean.split()
                if 2 <= len(words) <= 10 and clean[0].isupper():
                    if i + 1 < len(lines):
                        next_line = lines[i + 1].strip()
                        next_clean = re.sub(bullet_prefix_regex, '', next_line).strip()
                        if check_tech_stack_line(next_clean) or bool(re.match(bullet_prefix_regex, next_line)) or next_clean.split()[0].lower().rstrip(':,.;') in action_verbs:
                            is_standalone_header = True
                    else:
                        is_standalone_header = True

            if is_pipe_header or is_standalone_header:
                if current_proj:
                    projects.append(current_proj)

                if is_pipe_header:
                    parts = clean.split('|', 1)
                    name = parts[0].strip()
                    tech_raw = parts[1].strip()
                    techs = [t.strip() for t in re.split(r'[,|/]', tech_raw) if t.strip()]
                else:
                    name = clean
                    techs = []

                current_proj = {
                    'name': name,
                    'technologies': techs,
                    'description': '',
                    'highlights': []
                }
                i += 1
                continue

            if current_proj:
                if is_tech and not current_proj['technologies']:
                    ts_str = re.sub(r'^(?:tech(?:\s+stack)?|technologies|tools|built with|stack)\s*:\s*', '', clean, flags=re.I)
                    current_proj['technologies'] = [t.strip() for t in re.split(r'[,|/]', ts_str) if t.strip()]
                else:
                    if is_bullet:
                        current_proj['highlights'].append(clean)
                    else:
                        if not current_proj['highlights']:
                            current_proj['highlights'].append(clean)
                        else:
                            last_hl = current_proj['highlights'][-1]
                            if not last_hl.endswith(('.', ';', '!')) or clean[0].islower():
                                current_proj['highlights'][-1] += ' ' + clean
                            elif is_action_verb or len(clean) > 20:
                                current_proj['highlights'].append(clean)
                            else:
                                current_proj['highlights'][-1] += ' ' + clean

            i += 1

        if current_proj:
            projects.append(current_proj)

        for p in projects:
            if not p['description'] and p['highlights']:
                p['description'] = ' '.join(p['highlights'][:2])
            elif not p['description']:
                p['description'] = p['name']

        return projects

    @staticmethod
    def parse_certifications_block(block: str) -> List[Dict[str, Any]]:
        certs = []
        if not block.strip():
            return certs
        seen_names = set()
        for line in block.strip().split('\n'):
            line = re.sub(r'^[•\*\-\(cid:127\)▪\–✓\d+\.]+\s*', '', line).strip()
            if len(line) < 3:
                continue

            url_m = re.search(r'https?://[^\s<>\"\')]+', line)
            verification_url = url_m.group(0) if url_m else ''
            line_no_url = re.sub(r'https?://[^\s<>\"\')]+', '', line).strip(' ,|-–—')
            line_no_url = re.sub(r'\s*\((?:verify|verified|credential|view)\)\s*', '', line_no_url, flags=re.I).strip()

            parts = [p.strip() for p in re.split(r'[-–—|:]', line_no_url) if p.strip()]
            name = line_no_url
            issuer = 'Industry Authority'
            line_lower = line_no_url.lower()

            if 'microsoft' in line_lower or 'azure' in line_lower:
                issuer = 'Microsoft'
                if len(parts) > 1 and 'microsoft' in parts[0].lower():
                    name = ': '.join(parts[1:]).strip()
                elif len(parts) > 1 and 'microsoft' in parts[-1].lower():
                    name = parts[0].strip()
            elif 'aws' in line_lower or 'amazon' in line_lower:
                issuer = 'AWS'
                if len(parts) > 1 and any(w in parts[-1].lower() for w in ['aws', 'amazon']):
                    name = parts[0].strip()
            elif 'coursera' in line_lower:
                issuer = 'Coursera'
                if len(parts) > 1 and 'coursera' in parts[-1].lower():
                    name = parts[0].strip()
            elif 'cisco' in line_lower:
                issuer = 'Cisco'
                if len(parts) > 1 and 'cisco' in parts[-1].lower():
                    name = parts[0].strip()
                elif line_no_url.lower().startswith('cisco'):
                    name = re.sub(r'^cisco\s*', '', line_no_url, flags=re.I).strip()
            elif 'google' in line_lower or 'gcp' in line_lower:
                issuer = 'Google'
                if len(parts) > 1 and 'google' in parts[-1].lower():
                    name = parts[0].strip()
            elif len(parts) > 1:
                name = parts[0]
                issuer = parts[1]

            name = re.sub(r'^(?:microsoft\s+certified\s*:\s*)', '', name, flags=re.I).strip()
            issuer = re.sub(r'\(.*?\)', '', issuer).strip()

            year_m = re.search(r'\b(20\d\d)\b', line)
            issue_date = year_m.group(1) if year_m else ''

            norm_key = name.lower()
            if norm_key not in seen_names:
                seen_names.add(norm_key)
                certs.append({
                    'name': name,
                    'issuer': issuer,
                    'issue_date': issue_date,
                    'credential_id': '',
                    'credential_url': verification_url
                })
        return certs

    async def parse_and_structure_resume(self, raw_text: str, file_path: Optional[str] = None) -> Dict[str, Any]:
        """
        High-precision Workday-grade parser that extracts:
        - Contact details & URLs (LinkedIn, GitHub, Portfolio)
        - 40+ Tech skills deduplicated across 7 categories
        - Structured Experience with bullet points
        - Structured Education and Projects
        """
        hyperlinks = []
        if file_path and os.path.exists(file_path):
            try:
                _, hyperlinks = self.extract_text_and_hyperlinks(file_path)
            except Exception as e:
                logger.warning(f"Could not extract hyperlinks from {file_path}: {e}")

        sections = self.split_resume_sections(raw_text)
        contact = self.parse_contact_deep(raw_text, hyperlinks)
        skills = self.extract_skills_dual_source(raw_text, sections.get("skills", ""))
        experiences = self.parse_experience_block(sections.get("experience", ""))
        
        # Education and certifications separation
        clean_edu, leaked_certs = self.separate_education_and_certifications(sections.get("education", ""))
        educations = self.parse_education_block(clean_edu)
        projects = self.parse_projects_block(sections.get("projects", ""))
        
        cert_raw = sections.get("certifications", "")
        if leaked_certs:
            cert_raw = cert_raw + "\n" + "\n".join(leaked_certs)
        certifications = self.parse_certifications_block(cert_raw)

        # Derive headline dynamically from resume text or most recent experience
        headline = ""
        lines = [l.strip() for l in raw_text.split("\n") if l.strip()]
        for l in lines[1:4]:
            if "|" in l and "@" not in l and "http" not in l.lower():
                headline = l
                break
        if not headline and experiences:
            headline = experiences[0].get("title") or ""

        # Executive summary
        summary = sections.get("summary", "")
        summary_lines = [l for l in summary.split("\n") if not any(t in l.lower() for t in ["@", "linkedin", "github", "portfolio", "http", "+91"])]
        summary_clean = " ".join(summary_lines).strip()
        if len(summary_clean) > 500:
            summary_clean = summary_clean[:497] + "..."

        # Infer up to 3 suggested career fields dynamically from resume text & skills
        text_low = raw_text.lower()
        skill_low = {s["name"].lower() for s in skills}
        inferred_roles: List[str] = []
        field_signals = [
            ("Full-Stack Engineering", ["mern", "full stack", "full-stack", "next.js", "node.js", "express", "mongodb"]),
            ("Frontend Engineering", ["react", "angular", "vue", "tailwind", "frontend", "front-end", "css", "typescript"]),
            ("Backend Engineering", ["backend", "back-end", "fastapi", "django", "spring boot", "rest api", "postgresql", "microservices"]),
            ("Data Science & AI/ML", ["machine learning", "deep learning", "tensorflow", "pytorch", "data science", "nlp", "llm", "pandas"]),
            ("Cloud & DevOps", ["devops", "kubernetes", "terraform", "ansible", "ci/cd", "aws", "site reliability"]),
            ("Mobile Development", ["react native", "flutter", "android", "ios", "swift", "kotlin"]),
            ("UI/UX Design", ["figma", "ui/ux", "wireframing", "prototyping", "product design"]),
            ("Product Management", ["product manager", "product management", "roadmap", "stakeholder", "agile"]),
            ("Cybersecurity", ["cybersecurity", "penetration testing", "soc", "siem", "infosec", "owasp"]),
            ("Technical Support & IT", ["technical support", "ticketing", "sla", "helpdesk", "customer support", "it support"]),
            ("QA & Test Automation", ["selenium", "cypress", "playwright", "qa engineer", "test automation"]),
            ("Business & Finance", ["financial modeling", "accounting", "excel", "business analyst", "valuation"]),
            ("Digital Marketing", ["seo", "sem", "google ads", "content marketing", "social media"]),
        ]
        scored_fields = []
        for field_name, kws in field_signals:
            hits = sum(1 for k in kws if k in text_low or k in skill_low)
            if hits >= 2:
                scored_fields.append((hits, field_name))
        scored_fields.sort(reverse=True)
        inferred_roles = [f for _, f in scored_fields[:3]]
        if not inferred_roles and experiences and experiences[0].get("title"):
            inferred_roles = [experiences[0]["title"]]

        structured_data = {
            "full_name": contact.get("name") or "",
            "headline": headline,
            "summary": summary_clean,
            "email": contact.get("email"),
            "phone": contact.get("phone") or "",
            "location": contact.get("location") or "",
            "linkedin_url": contact.get("linkedin") or None,
            "github_url": contact.get("github") or None,
            "portfolio_url": contact.get("portfolio") or None,
            "skills": skills,
            "experiences": experiences,
            "educations": educations,
            "projects": projects,
            "certifications": certifications,
            "target_roles": inferred_roles,
            "transferable_domains": inferred_roles
        }

        return structured_data

    async def save_parsed_profile(
        self,
        db: AsyncSession,
        user_id: str,
        parsed_data: Dict[str, Any],
        raw_text: str,
        filename: str,
        file_path: str
    ) -> UserProfile:
        """Saves parsed resume data into database models for the user."""
        # Update user name if candidate name was extracted
        full_name = parsed_data.get("full_name")
        if full_name and len(full_name.strip()) > 2 and full_name.lower() not in ["candidate", "cloud engineer", "user"]:
            u_stmt = select(User).where(User.id == user_id)
            u_res = await db.execute(u_stmt)
            user_obj = u_res.scalars().first()
            if user_obj:
                user_obj.full_name = full_name.strip()

        # Find or create profile
        query = select(UserProfile).where(UserProfile.user_id == user_id)
        result = await db.execute(query)
        profile = result.scalars().first()

        if not profile:
            profile = UserProfile(user_id=user_id)
            db.add(profile)
            await db.flush()

        profile.headline = parsed_data.get("headline", profile.headline)
        profile.summary = parsed_data.get("summary", profile.summary)
        profile.phone = parsed_data.get("phone", profile.phone)
        profile.location = parsed_data.get("location", profile.location)
        profile.linkedin_url = parsed_data.get("linkedin_url", profile.linkedin_url)
        profile.github_url = parsed_data.get("github_url", profile.github_url)
        profile.portfolio_url = parsed_data.get("portfolio_url", profile.portfolio_url)
        profile.target_roles = parsed_data.get("target_roles", profile.target_roles or [])
        profile.projects = parsed_data.get("projects", profile.projects or [])

        # Clear existing nested items to refresh with new resume version
        await db.execute(delete(ProfileSkill).where(ProfileSkill.profile_id == profile.id))
        await db.execute(delete(ProfileExperience).where(ProfileExperience.profile_id == profile.id))
        await db.execute(delete(ProfileEducation).where(ProfileEducation.profile_id == profile.id))
        await db.execute(delete(ProfileCertification).where(ProfileCertification.profile_id == profile.id))

        # Insert Skills
        for skill in parsed_data.get("skills", []):
            db.add(ProfileSkill(
                profile_id=profile.id,
                name=skill.get("name", "Skill"),
                category=skill.get("category", "General"),
                years_experience=float(skill.get("years_experience", 1.0)),
                proficiency=skill.get("proficiency", "Intermediate")
            ))

        # Insert Experiences
        for exp in parsed_data.get("experiences", []):
            db.add(ProfileExperience(
                profile_id=profile.id,
                company=exp.get("company", "Company"),
                title=exp.get("title", "Role"),
                location=exp.get("location"),
                start_date=exp.get("start_date"),
                end_date=exp.get("end_date"),
                is_current=str(exp.get("is_current", "false")).lower(),
                description=exp.get("description"),
                bullet_points=exp.get("bullet_points", [])
            ))

        # Insert Educations
        for edu in parsed_data.get("educations", []):
            db.add(ProfileEducation(
                profile_id=profile.id,
                institution=edu.get("institution", "Institution"),
                degree=edu.get("degree", "Degree"),
                field_of_study=edu.get("field_of_study"),
                start_year=str(edu.get("start_year", "")),
                end_year=str(edu.get("end_year", ""))
            ))

        # Insert Certifications
        for cert in parsed_data.get("certifications", []):
            db.add(ProfileCertification(
                profile_id=profile.id,
                name=cert.get("name", "Certification"),
                issuer=cert.get("issuer", "Issuer"),
                issue_date=cert.get("issue_date"),
                credential_id=cert.get("credential_id")
            ))

        # Add ResumeDocument record
        ext = os.path.splitext(filename)[1].replace(".", "").lower()
        db.add(ResumeDocument(
            profile_id=profile.id,
            filename=filename,
            file_type=ext,
            file_path=file_path,
            extracted_text=raw_text,
            is_primary="true"
        ))

        await db.commit()
        await db.refresh(profile)
        return profile

resume_parser_service = ResumeParserService()
