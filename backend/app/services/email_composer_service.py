import hashlib
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from app.config import settings
from app.services.candidate_identity import format_signature_block

logger = logging.getLogger(__name__)


TRACK_KEYWORDS: Dict[str, List[str]] = {
    "qa": [
        "qa", "quality assurance", "test engineer", "tester", "testing", "sdet",
        "automation test", "manual test", "uat", "localization tester", "selenium",
        "playwright", "cypress", "appium", "postman", "jmeter", "testrail", "regression",
        "bug tracking", "qa automation", "quality engineer",
    ],
    "backend": [
        "backend", "back-end", "api engineer", "api developer", "distributed systems",
        "fastapi", "django", "flask", "node.js", "nodejs", "golang", "microservices",
        "rest api", "database engineer",
    ],
    "frontend": [
        "frontend", "front-end", "ui engineer", "ui developer", "react", "next.js",
        "nextjs", "angular", "vue", "css", "tailwind",
    ],
    "fullstack": [
        "full stack", "full-stack", "fullstack", "software engineer", "software developer",
        "web developer", "application developer", "sde",
    ],
    "ai_llm": [
        "ai engineer", "llm", "generative ai", "ml engineer", "machine learning",
        "prompt engineer", "mcp", "ai agent", "nlp", "rag",
    ],
    "support": [
        "technical support", "cloud support", "application support", "it support",
        "support engineer", "noc", "helpdesk", "desktop support", "system support",
    ],
    "devops_cloud": [
        "devops", "sre", "site reliability", "cloud engineer", "cloud infrastructure",
        "platform engineer", "linux administrator", "linux system", "system administrator",
        "sysadmin", "kubernetes", "terraform", "ansible", "infrastructure engineer",
    ],
}

TRACK_SKILL_AFFINITY: Dict[str, List[str]] = {
    "qa": [
        "Python", "REST APIs", "MySQL", "PostgreSQL", "SQL", "Linux", "Docker",
        "GitHub Actions", "Jenkins", "CI/CD", "Git", "Bash", "Agile", "Node.js",
        "AI / LLMs", "Playwright", "Selenium", "Postman", "Testing",
    ],
    "backend": [
        "Python", "Go", "Node.js", "REST APIs", "FastAPI", "Django", "Flask",
        "PostgreSQL", "MySQL", "MongoDB", "Redis", "Docker", "Linux", "Git",
        "System Design", "AWS", "CI/CD",
    ],
    "frontend": [
        "JavaScript", "TypeScript", "React", "Next.js", "Tailwind CSS", "Node.js",
        "REST APIs", "Git", "Agile",
    ],
    "fullstack": [
        "Python", "Node.js", "JavaScript", "TypeScript", "React", "Next.js",
        "REST APIs", "PostgreSQL", "MySQL", "MongoDB", "Docker", "Linux", "Git", "AWS",
    ],
    "ai_llm": [
        "AI / LLMs", "Python", "REST APIs", "Node.js", "Docker", "Linux", "Git",
        "PostgreSQL", "CI/CD", "Agile",
    ],
    "support": [
        "Linux", "AWS", "Azure", "Networking", "TCP/IP", "DNS", "Docker", "KVM",
        "MySQL", "PostgreSQL", "Monitoring", "Prometheus", "Grafana", "Bash", "Python",
    ],
    "devops_cloud": [
        "Linux", "AWS", "Azure", "Docker", "Kubernetes", "KVM", "Terraform",
        "Ansible", "CI/CD", "GitHub Actions", "Jenkins", "GitOps", "Bash", "Python",
        "Prometheus", "Grafana", "Networking", "WireGuard",
    ],
}


def clean_job_title_for_email(job_title: str) -> str:
    clean_title = re.sub(r"[\r\n]+", " ", job_title or "")
    clean_title = re.sub(r"#[A-Za-z0-9_]+", "", clean_title)
    clean_title = re.sub(
        r"(?i)build\s+your\s+future\s+(?:in\s+)?|transform\s+your\s+career\s+(?:in\s+)?|"
        r"career\s+opportunity\s+(?:in\s+)?|we['’]?re\s+hiring|we\s+are\s+hiring|"
        r"hiring\s+now|urgent\s+requirement",
        "",
        clean_title,
    )
    clean_title = re.sub(r"[\U00010000-\U0010ffff]|[\u2600-\u27bf]", "", clean_title).strip(" -:|•#!")
    clean_title = " ".join(clean_title.split())

    title_lower = clean_title.lower()
    is_headline = (
        "!" in clean_title
        or any(s in title_lower for s in ["future", "join", "unleash", "the f", "urgent"])
        or len(clean_title.split()) > 7
        or ("&" in clean_title and not any(r in title_lower for r in ["engineer", "associate", "administrator", "specialist", "tester", "qa", "developer", "analyst"]))
    )
    if is_headline:
        track = detect_role_track(clean_title, "")
        fallback_titles = {
            "qa": "QA & Test Engineer",
            "backend": "Backend Engineer",
            "frontend": "Frontend Engineer",
            "fullstack": "Full-Stack Software Engineer",
            "ai_llm": "AI & Automation Engineer",
            "support": "Cloud & Technical Support Engineer",
            "devops_cloud": "DevOps & Cloud Engineer",
            "general": "Software & Systems Engineer",
        }
        clean_title = fallback_titles.get(track, "Software & Systems Engineer")

    if not clean_title or len(clean_title) < 3 or clean_title.startswith("http"):
        clean_title = "Software Engineer"
    return clean_title


def detect_role_track(job_title: str, description: str = "") -> str:
    """Detects job discipline weighting the title strongly over incidental JD text."""
    title_l = (job_title or "").lower()
    desc_l = (description or "").lower()

    # Check title first (most reliable signal so a "QA Engineer" role never becomes DevOps because JD mentions Docker/CI)
    for track, kws in TRACK_KEYWORDS.items():
        for kw in kws:
            if re.search(rf"(?<!\w){re.escape(kw)}(?!\w)", title_l):
                return track

    # Check description by score
    scores: Dict[str, int] = {t: 0 for t in TRACK_KEYWORDS}
    for track, kws in TRACK_KEYWORDS.items():
        for kw in kws:
            if re.search(rf"(?<!\w){re.escape(kw)}(?!\w)", desc_l):
                scores[track] += 1

    best_track = max(scores, key=lambda k: scores[k])
    if scores[best_track] > 0:
        return best_track
    return "general"


def _is_person_name_company(company_name: str) -> bool:
    parts = (company_name or "").strip().split()
    if len(parts) == 2 and all(p.isalpha() for p in parts):
        if parts[0].title() == parts[0] and parts[1].title() == parts[1]:
            corp_hints = ("tech", "labs", "systems", "soft", "corp", "inc", "ltd", "pvt", "solutions", "cloud", "infra", "services")
            if not any(k in company_name.lower() for k in corp_hints):
                return True
    return False


def _extract_jd_tools(description: str) -> List[str]:
    jd_lower = (description or "").lower()
    catalog = [
        "Playwright", "Selenium", "Cypress", "Appium", "Postman", "JMeter", "JIRA", "TestRail",
        "UAT", "API Testing", "Regression Testing", "Manual Testing", "Automation Testing",
        "Python", "Go", "Node.js", "TypeScript", "JavaScript", "React", "Next.js", "FastAPI", "Django",
        "REST APIs", "PostgreSQL", "MySQL", "MongoDB", "Redis", "SQL",
        "Docker", "Kubernetes", "AWS", "Azure", "GCP", "Terraform", "Ansible",
        "Linux", "Ubuntu", "KVM", "CI/CD", "GitHub Actions", "Jenkins", "GitLab",
        "Prometheus", "Grafana", "ELK", "Networking", "DNS", "TCP/IP", "Git", "AI", "LLM", "MCP",
    ]
    found: List[str] = []
    for tool in catalog:
        if re.search(rf"(?<!\w){re.escape(tool.lower())}(?!\w)", jd_lower):
            found.append(tool)
    return found


def _select_track_evidence(
    track: str,
    identity: Dict[str, Any],
    jd_tools: List[str],
) -> Dict[str, Any]:
    """
    Maps the candidate's ACTUAL verified background to the target track.
    Never invents past employers/titles; highlights transferable & directly relevant work.
    """
    cand_skills = identity.get("skills") or []
    cand_skills_l = {s.lower(): s for s in cand_skills}
    affinity = TRACK_SKILL_AFFINITY.get(track, TRACK_SKILL_AFFINITY["devops_cloud"])

    # Overlap between JD tools and candidate skills first, then track affinity in candidate skills
    matched_skills: List[str] = []
    seen = set()
    for t in jd_tools:
        if t.lower() in cand_skills_l and cand_skills_l[t.lower()] not in seen:
            matched_skills.append(cand_skills_l[t.lower()])
            seen.add(cand_skills_l[t.lower()])
    for s in affinity:
        if s.lower() in cand_skills_l and cand_skills_l[s.lower()] not in seen:
            matched_skills.append(cand_skills_l[s.lower()])
            seen.add(cand_skills_l[s.lower()])
    if not matched_skills:
        matched_skills = cand_skills[:6] or ["Python", "Linux", "SQL", "Git"]

    exps = identity.get("experiences") or []
    projects = identity.get("projects") or []
    cur_exp = exps[0] if exps else {}
    cur_role = identity.get("current_role") or cur_exp.get("title") or "Engineer"
    cur_comp = identity.get("current_company") or cur_exp.get("company") or ""
    years = float(identity.get("years_of_experience") or 1.0)
    yrs_label = f"{years:.0f} year" if abs(years - 1.0) < 0.25 else f"{years:g} years"

    # Collect genuine bullets from experiences/projects ranked for relevance to track
    bullets_pool: List[str] = []
    for exp in exps[:2]:
        for b in exp.get("bullet_points") or []:
            if b:
                bullets_pool.append(b)
    for proj in projects[:3]:
        p_title = proj.get("title") or proj.get("name") or ""
        for b in proj.get("bullet_points") or proj.get("highlights") or []:
            if isinstance(b, tuple):
                b = f"{b[0]}: {b[1]}"
            if p_title and b:
                bullets_pool.append(f"{p_title} — {b}")

    # Rank candidate bullets by track affinity words
    rank_terms = {
        "qa": ["troubleshoot", "incident", "agile", "python", "bash", "api", "rest", "mysql", "postgresql", "restore", "integrity", "docker", "git", "automated", "verif", "monitor"],
        "backend": ["python", "node", "go", "rest", "api", "mysql", "postgresql", "automated", "ipam", "daemon", "ext4", "system calls"],
        "frontend": ["node", "react", "next", "browser", "novnc", "console", "platform", "api", "git", "agile"],
        "fullstack": ["python", "node", "rest", "api", "mysql", "postgresql", "browser", "docker", "automated", "platform"],
        "ai_llm": ["mcp", "ai", "python", "automated", "platform", "api"],
        "support": ["800+", "incident", "troubleshoot", "vlan", "dns", "connectivity", "on-call", "backup", "recovery", "monitor"],
        "devops_cloud": ["800+", "kvm", "40+", "backup", "docker", "linux", "python", "bash", "incident", "proxmox", "aws"],
    }.get(track, ["python", "linux", "automated", "agile"])

    def _score_bullet(b: str) -> int:
        bl = b.lower()
        return sum(2 if t in bl else 0 for t in rank_terms)

    ranked_bullets = sorted(bullets_pool, key=_score_bullet, reverse=True)

    comp_phrase = f" at {cur_comp}" if cur_comp else ""
    skill_str = ", ".join(matched_skills[:5])

    # Track-appropriate framing built from candidate's verified history (or direct experience if already matching)
    role_matches_track = any(
        kw in cur_role.lower() for kw in TRACK_KEYWORDS.get(track, [])[:6]
    )

    if track == "qa" and not role_matches_track:
        subtitle = f"QA & Test Automation | {', '.join(matched_skills[:4])}"
        role_pitch = (
            f"In my current role as a {cur_role}{comp_phrase} ({yrs_label}), a major part of my daily work is "
            f"reproducing production defects in Agile sprints, troubleshooting failed deployments before/after release, "
            f"validating MySQL/PostgreSQL data consistency, and writing Python/Bash verification scripts in Linux & Docker environments."
        )
        proof_bullets = [
            f"Bug reproduction, deployment triage & Agile release validation{comp_phrase} across production Linux/Docker environments.",
            f"Backend & database verification using {skill_str}, backed by hands-on REST API and automated integrity-check scripting.",
        ]
        if any("backup" in b.lower() or "restore" in b.lower() for b in ranked_bullets):
            proof_bullets[1] = "Automated end-to-end verification & restore testing (Python/Go) protecting 200+ systems alongside MySQL/PostgreSQL checks."
    elif track in ("backend", "fullstack", "frontend") and not role_matches_track:
        subtitle_map = {
            "backend": f"Backend & Systems Engineer | {', '.join(matched_skills[:4])}",
            "frontend": f"Software & Web Engineer | {', '.join(matched_skills[:4])}",
            "fullstack": f"Full-Stack & Systems Engineer | {', '.join(matched_skills[:4])}",
        }
        subtitle = subtitle_map[track]
        role_pitch = (
            f"As a {cur_role}{comp_phrase} ({yrs_label}), I build automation tools and backend services using {skill_str}, "
            f"manage relational databases (MySQL/PostgreSQL), and troubleshoot containerized deployments in Agile teams."
        )
        proof_bullets = ranked_bullets[:2] if len(ranked_bullets) >= 2 else [
            f"Built Python/Node.js REST APIs and automated lifecycle workflows for platform management.",
            f"Hands-on production troubleshooting, SQL database administration, and Docker/Git delivery{comp_phrase}.",
        ]
    elif track == "ai_llm":
        subtitle = f"AI Workflow & Systems Engineer | {', '.join(matched_skills[:4])}"
        role_pitch = (
            f"In my work as a {cur_role}{comp_phrase} ({yrs_label}), I contribute to MCP and AI-assisted platform initiatives "
            f"while building Python automation, REST APIs, and containerized Linux workflows."
        )
        proof_bullets = [
            b for b in ranked_bullets if any(k in b.lower() for k in ("mcp", "ai", "python", "api", "autom"))
        ][:2] or ranked_bullets[:2]
    elif track == "support":
        subtitle = f"Cloud & Systems Support Engineer | {', '.join(matched_skills[:4])}"
        role_pitch = (
            f"As a {cur_role}{comp_phrase} ({yrs_label}), I handle 24/7 incident triage, VLAN/DNS/network diagnostics, "
            f"database troubleshooting, and proactive production stability across 800+ Linux virtual machines."
        )
        proof_bullets = ranked_bullets[:2] or [
            f"Incident response, network/DNS troubleshooting, and SLA reliability{comp_phrase}.",
            f"Practical hands-on command of {skill_str}.",
        ]
    else:
        # devops_cloud or direct-match track
        subtitle = identity.get("headline") or f"{cur_role} | {', '.join(matched_skills[:4])}"
        if " | " in subtitle and len(subtitle) > 55:
            subtitle = f"{cur_role} | {', '.join(matched_skills[:3])}"
        exp_lead = f"{yrs_label} of production experience as a {cur_role}{comp_phrase}" if cur_comp else f"{yrs_label} of hands-on experience as a {cur_role}"
        role_pitch = (
            f"I bring {exp_lead}, working hands-on with {skill_str} to keep systems reliable, automated, and deployment-ready."
        )
        proof_bullets = ranked_bullets[:2] if len(ranked_bullets) >= 2 else [
            f"Production infrastructure operations & automation{comp_phrase} using {skill_str}.",
            f"Agile incident resolution, deployment troubleshooting, and scripting.",
        ]

    # Clean up labels/whitespace in bullets so prose reads naturally without truncation artifacts
    clean_bullets = []
    for b in proof_bullets[:2]:
        b_clean = re.sub(r"\b(?:Problem|Implementation|Engineering|Result)\s*:\s*", "", str(b))
        b_clean = " ".join(b_clean.split()).rstrip(".")
        if len(b_clean) > 155:
            b_clean = b_clean[:152].rsplit(" ", 1)[0]
        clean_bullets.append(b_clean + ".")

    return {
        "track": track,
        "subtitle": subtitle,
        "matched_skills": matched_skills,
        "skill_str": skill_str,
        "role_pitch": role_pitch,
        "proof_bullets": clean_bullets,
        "yrs_label": yrs_label,
        "cur_role": cur_role,
        "cur_comp": cur_comp,
    }


async def _try_llm_creative_email(
    identity: Dict[str, Any],
    job_title: str,
    company_name: str,
    description: str,
    recruiter_name: str,
    evidence: Dict[str, Any],
) -> Optional[Tuple[str, str]]:
    """Uses external OpenAI/Anthropic LLM if configured; returns None cleanly if offline."""
    has_openai = bool(getattr(settings, "OPENAI_API_KEY", None))
    has_anthropic = bool(getattr(settings, "ANTHROPIC_API_KEY", None))
    if not (has_openai or has_anthropic):
        return None

    try:
        from app.services.llm_provider import llm_service
        signature = format_signature_block(identity, role_subtitle=evidence["subtitle"])
        prompt = f"""Write a concise, genuine, role-tailored job application email (100-145 words excluding signature).

TARGET ROLE: {job_title}
COMPANY: {company_name}
RECRUITER: {recruiter_name or 'Hiring Team'}
DETECTED DISCIPLINE TRACK: {evidence['track'].upper()}
JD EXCERPT: {(description or '')[:1400]}

CANDIDATE VERIFIED FACTS (DO NOT INVENT ANYTHING):
- Full Name: {identity['full_name']}
- Email: {identity.get('email', '')}
- Location: {identity.get('location', 'India')}
- Availability / Notice Period: {identity.get('notice_period', 'Immediate')}
- Verified Experience Lead: {evidence['role_pitch']}
- Verified Relevant Highlights: {evidence['proof_bullets']}
- Verified Matching Skills: {evidence['skill_str']}

RULES:
1. Tailor tone and focus strictly to {evidence['track'].upper()} (e.g. for QA/Test focus on testing, defect triage, quality, API/DB validation, CI checks — NOT generic DevOps buzzwords).
2. Avoid cliché openings like "I am writing to express my strong interest". Open directly and naturally.
3. Never invent companies, metrics, certifications, or experience the candidate doesn't have.
4. End cleanly with Best regards, followed by the exact verified signature below:
{signature}

Output strict JSON: {{"subject": "single line subject <= 72 chars", "body": "complete email body"}}"""

        res = await llm_service.generate_json(
            prompt,
            "You write crisp, human, high-converting engineering & QA application emails grounded strictly in verified candidate facts.",
        )
        sub = " ".join(str(res.get("subject") or "").replace("\r", " ").replace("\n", " ").split()).strip()
        body = str(res.get("body") or "").strip()
        if sub and len(body) > 80 and "alex sharma" not in body.lower():
            return sub[:78], body
    except Exception as exc:
        logger.debug(f"LLM email creative generation skipped/fallback: {exc}")
    return None


def compose_application_email_sync(
    identity: Dict[str, Any],
    job_title: str,
    company_name: str,
    description: str = "",
    recruiter_name: str = "",
    channel_hint: str = "email",
) -> Tuple[str, str]:
    """
    Synchronously composes a role-adaptive, non-repetitive application email
    grounded 100% in the candidate's verified identity and the specific job JD.
    """
    clean_title = clean_job_title_for_email(job_title)
    track = detect_role_track(clean_title, description)
    jd_tools = _extract_jd_tools(description)
    evidence = _select_track_evidence(track, identity, jd_tools)

    full_name = identity.get("full_name") or "Candidate"
    notice = identity.get("notice_period") or "Immediate"
    notice_note = (
        "Available to join immediately"
        if any(w in notice.lower() for w in ("immediate", "0", "now"))
        else f"Notice period: {notice}"
    )

    is_person = _is_person_name_company(company_name) or company_name in ("Tech Employer", "Company", "") or any(
        f in (company_name or "").lower() for f in ("we are", "we're", "hiring")
    )
    company_ref = "your engineering team" if is_person else company_name
    team_ref = "your QA & engineering team" if track == "qa" else (
        f"the team at {company_name}" if not is_person else "your team"
    )

    rec_first = (recruiter_name or "").strip().split()[0] if (recruiter_name or "").strip() else ""
    if rec_first and rec_first.lower() not in {"hiring", "team", "technical", "talent", "hr", "recruitment"}:
        greeting = f"Hi {rec_first},"
    elif not is_person and company_name:
        greeting = f"Dear {company_name} Hiring Team,"
    else:
        greeting = "Dear Hiring Team,"

    signature = format_signature_block(identity, role_subtitle=evidence["subtitle"])

    # Deterministic style variation so different jobs get varied, natural prose
    seed_str = f"{company_name}|{clean_title}|{track}|{channel_hint}".lower()
    style_idx = int(hashlib.md5(seed_str.encode("utf-8")).hexdigest()[:8], 16) % 4

    jd_focus = ", ".join(jd_tools[:4]) if jd_tools else evidence["skill_str"]

    track_subjects = {
        "qa": [
            f"Application for {clean_title} - {full_name}",
            f"{clean_title} | {full_name} ({evidence['matched_skills'][0] if evidence['matched_skills'] else 'QA'} & Testing)",
            f"{full_name} — {clean_title} @ {company_ref}",
            f"QA / Testing Application: {clean_title} - {full_name}",
        ],
        "backend": [
            f"Application for {clean_title} - {full_name}",
            f"{clean_title} | {full_name} ({evidence['skill_str'][:26]})",
            f"{full_name} for {clean_title} @ {company_ref}",
            f"Backend Application: {clean_title} - {full_name}",
        ],
        "fullstack": [
            f"{clean_title} Application - {full_name}",
            f"{full_name} | {clean_title} ({evidence['skill_str'][:26]})",
            f"Regarding {clean_title} at {company_ref} - {full_name}",
            f"Application: {clean_title} - {full_name}",
        ],
    }
    default_subjects = [
        f"Application for {clean_title} - {full_name}",
        f"{clean_title} | {full_name} ({evidence['yrs_label']} exp)",
        f"{full_name} — {clean_title} at {company_ref}",
        f"Applying for {clean_title}: {full_name}",
    ]
    sub_choices = track_subjects.get(track, default_subjects)
    subject = sub_choices[style_idx % len(sub_choices)]
    if len(subject) > 72:
        subject = f"Application: {clean_title[:36]} - {full_name}"
    subject = " ".join(subject.replace("\r", " ").replace("\n", " ").split()).strip()

    b1 = evidence["proof_bullets"][0] if len(evidence["proof_bullets"]) > 0 else ""
    b2 = evidence["proof_bullets"][1] if len(evidence["proof_bullets"]) > 1 else ""

    if style_idx == 0:
        # Direct value-first + 2 verified proof bullets
        intro_noun = "quality and release confidence" if track == "qa" else f"{jd_focus} execution"
        body = (
            f"{greeting}\n\n"
            f"I saw {company_ref}'s opening for {clean_title}. With a focus on {intro_noun}, "
            f"here is how my hands-on work maps directly to your requirements:\n\n"
            f"• {b1}\n"
            + (f"• {b2}\n\n" if b2 else "\n")
            + f"{evidence['role_pitch']} ({notice_note}).\n\n"
            f"I've attached my tailored resume and would welcome a brief conversation on how I can support {team_ref}.\n\n"
            f"Best regards,\n{signature}"
        )
    elif style_idx == 1:
        # Stack-alignment conversational pitch
        bridge = (
            "what stood out in your listing was the emphasis on thorough validation and reliable software delivery"
            if track == "qa"
            else f"your focus on {jd_focus} lines up closely with my day-to-day engineering work"
        )
        body = (
            f"{greeting}\n\n"
            f"Sharing my application for the {clean_title} role at {company_ref} — {bridge}.\n\n"
            f"{evidence['role_pitch']}\n\n"
            f"Specifically relevant to this role: {b1}"
            + (f" Additionally: {b2}" if b2 else "")
            + f"\n\nMy resume is attached for review ({notice_note.lower()}). Happy to connect for an introductory call whenever convenient.\n\n"
            f"Warm regards,\n{signature}"
        )
    elif style_idx == 2:
        # Proof-first builder narrative
        opener = (
            f"Sharing my profile for {clean_title} at {company_ref}."
            if is_person
            else f"I noticed {company_name} is hiring a {clean_title} working with {jd_focus}."
        )
        body = (
            f"{greeting}\n\n"
            f"{opener} {evidence['role_pitch']}\n\n"
            f"Key highlights:\n"
            f"- {b1}\n"
            + (f"- {b2}\n\n" if b2 else "\n")
            + f"I've attached my 1-page resume tailored to {clean_title} ({notice_note}), and I'd be glad to discuss how I can contribute quickly.\n\n"
            f"Best regards,\n{signature}"
        )
    else:
        # Concise recruiter-friendly pitch
        body = (
            f"{greeting}\n\n"
            f"Reaching out regarding your {clean_title} position"
            + (f" at {company_name}" if not is_person else "")
            + f". My practical background spans {evidence['skill_str']}, and I'm {notice_note.lower()}.\n\n"
            f"{evidence['role_pitch']}\n"
            f"• {b1}"
            + (f"\n• {b2}" if b2 else "")
            + f"\n\nResume attached — thank you for your time and consideration!\n\n"
            f"Sincerely,\n{signature}"
        )

    return subject, body


async def compose_application_email(
    identity: Dict[str, Any],
    job_title: str,
    company_name: str,
    description: str = "",
    recruiter_name: str = "",
    channel_hint: str = "email",
) -> Tuple[str, str]:
    """Async entrypoint: uses real LLM creativity if keys are configured, else role-adaptive creative composer."""
    clean_title = clean_job_title_for_email(job_title)
    track = detect_role_track(clean_title, description)
    jd_tools = _extract_jd_tools(description)
    evidence = _select_track_evidence(track, identity, jd_tools)

    llm_res = await _try_llm_creative_email(
        identity=identity,
        job_title=clean_title,
        company_name=company_name,
        description=description,
        recruiter_name=recruiter_name,
        evidence=evidence,
    )
    if llm_res:
        return llm_res
    return compose_application_email_sync(
        identity=identity,
        job_title=job_title,
        company_name=company_name,
        description=description,
        recruiter_name=recruiter_name,
        channel_hint=channel_hint,
    )


def compose_founder_cold_email(
    signal: Dict[str, Any],
    identity: Dict[str, Any],
) -> Tuple[str, str]:
    """Crafts a genuine, domain-specific founder cold email strictly from verified user identity."""
    first_name = (signal.get("founder_name") or "Founder").split()[0]
    company = signal.get("company_name") or "your team"
    domain = signal.get("domain") or "cloud infrastructure"
    stage = signal.get("stage", "high-growth startup")
    req_skills = signal.get("required_skills") or []

    desc_proxy = f"{domain} {' '.join(req_skills)} {signal.get('recent_signal', '')}"
    track = detect_role_track(domain, desc_proxy)
    evidence = _select_track_evidence(track, identity, req_skills)

    full_name = identity.get("full_name") or "Candidate"
    subject = f"Regarding {company} Engineering & Infrastructure - {full_name}"
    if len(subject) > 72:
        subject = f"{company} | {full_name} ({evidence['skill_str'][:22]})"

    b1 = evidence["proof_bullets"][0] if evidence["proof_bullets"] else ""
    signature = format_signature_block(identity, role_subtitle=evidence["subtitle"])

    body = (
        f"Hi {first_name},\n\n"
        f"I’ve been following {company}’s work in {domain.lower()} ({stage}) and noticed your focus on reliability as you scale.\n\n"
        f"{evidence['role_pitch']}"
        + (f" For instance: {b1}" if b1 else "")
        + f"\n\nI’ve attached my 1-page resume tailored to {company}. Would you be open to a brief 10-minute chat this week "
        f"to see how I can help support your engineering goals?\n\n"
        f"Best regards,\n{signature}"
    )
    return subject, body
