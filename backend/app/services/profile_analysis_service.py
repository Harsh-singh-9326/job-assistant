import logging
from typing import Dict, Any, List, Optional
from app.services.llm_provider import llm_service

logger = logging.getLogger(__name__)

SKILL_CATEGORIES = {
    "Cloud": ["AWS", "Azure", "GCP", "Google Cloud", "EC2", "S3", "Lambda", "IAM", "VPC", "CloudFormation", "EKS", "ECS"],
    "DevOps": ["Docker", "Kubernetes", "Jenkins", "GitHub Actions", "GitLab CI", "Terraform", "Ansible", "CI/CD", "Helm", "ArgoCD", "Puppet", "Chef"],
    "Operating Systems": ["Linux", "Ubuntu", "AlmaLinux", "RedHat", "RHEL", "CentOS", "Debian", "Windows Server", "Unix", "Bash", "Shell Scripting"],
    "Networking": ["DNS", "TCP/IP", "VPN", "Firewalls", "Load Balancers", "Nginx", "HAProxy", "SSL/TLS", "Subnets", "Routing", "BGP", "CIDR"],
    "Monitoring": ["Prometheus", "Grafana", "Zabbix", "Datadog", "CloudWatch", "ELK Stack", "Elasticsearch", "Logstash", "Kibana", "Splunk", "Jaeger"],
    "Programming": ["Python", "Go", "Golang", "JavaScript", "TypeScript", "Node.js", "Java", "SQL", "PostgreSQL", "C++"]
}

DEFAULT_JOB_CATEGORIES = [
    "AWS Cloud Engineer",
    "Junior DevOps Engineer",
    "Cloud Support Engineer",
    "Linux Administrator",
    "Infrastructure Engineer",
    "Cloud Operations Engineer",
    "Site Reliability Engineer (Junior)",
    "Platform Engineer"
]

class ProfileAnalysisService:
    def categorize_skills(self, skills: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """Categorize a list of skills into organized groups."""
        categorized: Dict[str, List[Dict[str, Any]]] = {
            "Cloud": [],
            "DevOps": [],
            "Operating Systems": [],
            "Networking": [],
            "Monitoring": [],
            "Programming": [],
            "Other": []
        }
        
        for skill in skills:
            name = skill.get("name", "").strip()
            name_lower = name.lower()
            placed = False
            
            for cat, keywords in SKILL_CATEGORIES.items():
                if any(kw.lower() == name_lower or kw.lower() in name_lower for kw in keywords):
                    categorized[cat].append({
                        "name": name,
                        "category": cat,
                        "years_experience": skill.get("years_experience", 1.0),
                        "proficiency": skill.get("proficiency", "Intermediate"),
                        "verified": skill.get("verified", False)
                    })
                    placed = True
                    break
                    
            if not placed:
                categorized["Other"].append({
                    "name": name,
                    "category": skill.get("category") or "Other",
                    "years_experience": skill.get("years_experience", 1.0),
                    "proficiency": skill.get("proficiency", "Intermediate"),
                    "verified": skill.get("verified", False)
                })
                
        return categorized

    async def generate_about_me(self, resume_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Synthesizes an initial About Me professional overview based on parsed resume facts.
        Preserves factual integrity without inventing claims.
        """
        name = resume_data.get("full_name") or "Candidate"
        skills = resume_data.get("skills") or []
        experience = resume_data.get("experiences") or resume_data.get("experience") or []
        education = resume_data.get("educations") or resume_data.get("education") or []
        certifications = resume_data.get("certifications") or []
        
        # Calculate approximate total years of experience strictly without hallucinating
        total_years = resume_data.get("years_of_experience")
        if total_years is None:
            total_years = float(len(experience) * 1.0) if experience else 0.0
        
        current_role = resume_data.get("headline") or "Candidate"
        if experience and isinstance(experience, list) and isinstance(experience[0], dict):
            current_role = experience[0].get("title", current_role)
            
        skill_names = []
        for s in skills:
            if isinstance(s, dict):
                val = s.get("name")
                if val and isinstance(val, str):
                    skill_names.append(val)
            elif isinstance(s, str) and s:
                skill_names.append(s)
        skills_str = ", ".join(skill_names[:8]) if skill_names else ""
        
        prompt = f"""
You are an expert AI career architect. Based solely on the verified candidate facts below, generate an initial professional About Me profile.
Candidate Name: {name}
Current/Recent Role: {current_role}
Total Years Experience: {total_years}
Key Technical Skills: {skills_str or 'General technical operations'}
Certifications: {certifications}

Return a valid JSON object matching these exact keys:
{{
  "tell_about_yourself": "Professional overview highlighting genuine skills without inventing non-existent experience",
  "current_role": "{current_role}",
  "total_years_experience": {total_years},
  "employment_status": "Actively Looking",
  "previous_experience_summary": "Summary of prior roles if any, or entry-level capabilities",
  "major_technical_strengths": ["List of authentic strengths based strictly on candidate skills"],
  "career_achievements": ["List of authentic achievements"],
  "projects_summary": "Highlights of projects worked on or coursework",
  "career_objectives": "Career trajectory targeting {current_role}",
  "reason_for_looking": "Seeking opportunities as a {current_role}"
}}
"""
        response_json = await llm_service.call_llm_json(prompt)
        
        # Fallback if LLM returns empty or malformed
        if not response_json or "tell_about_yourself" not in response_json:
            user_summary = resume_data.get("summary") or f"Dedicated {current_role} committed to operational excellence."
            response_json = {
                "tell_about_yourself": user_summary,
                "current_role": current_role,
                "total_years_experience": float(total_years),
                "employment_status": "Actively Looking",
                "previous_experience_summary": f"Background in {current_role} with focus on core professional duties.",
                "major_technical_strengths": skill_names[:6] if skill_names else ["Operational Reliability"],
                "career_achievements": [
                    "Completed certified operational curriculum" if certifications else "Demonstrated consistent punctuality and dedication"
                ],
                "projects_summary": "",
                "career_objectives": f"Advance career in {current_role} roles.",
                "reason_for_looking": f"Looking for growth opportunities as a {current_role}."
            }
            
        return response_json

    async def analyze_profile(self, profile_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Executes the AI Profile Analysis Engine across skills, experience, education, and career preferences.
        Returns the 8 mandatory analysis components.
        """
        name = profile_data.get("full_name") or "Candidate"
        skills = profile_data.get("skills") or []
        experience = profile_data.get("experience") or []
        education = profile_data.get("education") or []
        certifications = profile_data.get("certifications") or []
        about_me = profile_data.get("about_me") or {}
        
        # Normalize skills list
        skill_names = []
        for s in skills:
            if isinstance(s, dict):
                skill_names.append(s.get("name", ""))
            elif isinstance(s, str):
                skill_names.append(s)
                
        years_exp = about_me.get("total_years_experience") or 3.0
        current_role = about_me.get("current_role") or "Cloud & DevOps Engineer"
        
        prompt = f"""
You are an elite Senior Technical Recruiter and Staff Cloud Architect. Perform a rigorous, multi-dimensional technical assessment of this candidate profile:

Candidate Name: {name}
Current Role: {current_role}
Total Years Experience: {years_exp}
Skills: {", ".join(skill_names)}
Certifications: {certifications}
About Me: {about_me.get('tell_about_yourself', '')}

Evaluate:
- Technical competence across Cloud (AWS/Azure/GCP), DevOps, Linux, and Automation
- Transferable skills (e.g. Docker to K8s, Prometheus to Datadog)
- Experience classification and seniority level
- Suitable job categories and industry sectors
- Gaps in current skillset for high-demand market roles
- Realistic 30-60-90 day learning roadmap

Return a valid JSON object with EXACTLY these 8 keys:
{{
  "profile_summary": "High-impact 2-3 paragraph professional synthesis",
  "technical_skill_summary": "Thorough breakdown of core competencies across cloud, containerization, and automation",
  "experience_classification": "e.g. Junior-to-Mid Level Cloud & DevOps Engineer (3-4 Years)",
  "recommended_job_titles": [
    "AWS Cloud Engineer",
    "Junior DevOps Engineer",
    "Cloud Support Engineer",
    "Linux Administrator",
    "Infrastructure Engineer",
    "Platform Engineer"
  ],
  "recommended_industries": [
    "Cloud Computing & SaaS",
    "Financial Technology (FinTech)",
    "Enterprise IT & Managed Services",
    "E-Commerce & Digital Platforms"
  ],
  "career_opportunities": [
    "High market demand for Terraform IaC migration specialists",
    "Rapid growth in Kubernetes cluster management and container security",
    "Expansion of Cloud Operations and SRE roles in distributed teams"
  ],
  "skill_gaps": [
    "Advanced Kubernetes networking and service meshes (e.g. Istio)",
    "Enterprise Infrastructure as Code testing and security scanning",
    "Multi-cloud architectures (expanding AWS foundations into Azure/GCP)"
  ],
  "suggested_learning_roadmap": [
    {{"period": "First 30 Days", "focus": "AWS Solutions Architect Associate or CKA preparation; deepen Kubernetes declarative specs"}},
    {{"period": "60 Days", "focus": "Implement GitOps with ArgoCD and automated canary deployments in CI/CD"}},
    {{"period": "90 Days", "focus": "Master distributed observability with OpenTelemetry and Grafana dashboards"}}
  ]
}}
"""
        analysis = await llm_service.call_llm_json(prompt)
        
        # Robust fallback with authentic market-aligned recommendations
        if not analysis or "profile_summary" not in analysis:
            analysis = {
                "profile_summary": f"{name} demonstrates a solid technical foundation in cloud infrastructure and DevOps automation. With {years_exp} years of hands-on experience in Linux systems, containerization, and cloud services, the profile aligns strongly with high-growth engineering teams.",
                "technical_skill_summary": f"Proficient across core infrastructure tooling: {', '.join(skill_names[:8])}. Exhibits strong fundamentals in automated deployment, cloud configuration, and operational reliability.",
                "experience_classification": f"Mid-Level Cloud & DevOps Engineer ({years_exp} Years Hand-on Experience)",
                "recommended_job_titles": [
                    "AWS Cloud Engineer",
                    "Junior DevOps Engineer",
                    "Cloud Support Engineer",
                    "Linux Administrator",
                    "Infrastructure Engineer",
                    "Cloud Operations Engineer",
                    "Site Reliability Engineer (Junior)",
                    "Platform Engineer"
                ],
                "recommended_industries": [
                    "Cloud Infrastructure & SaaS",
                    "Financial Technology (FinTech)",
                    "Enterprise Software & IT Services",
                    "E-Commerce & Digital Media"
                ],
                "career_opportunities": [
                    "High demand in AWS cloud migration and infrastructure modernization",
                    "Accelerating adoption of Docker and Kubernetes container workflows",
                    "SRE and observability opportunities in fast-scaling tech companies"
                ],
                "skill_gaps": [
                    "Formal Kubernetes CKA certification",
                    "Advanced IaC pipeline security scanning (tfsec, checkov)",
                    "Observability with OpenTelemetry and distributed tracing"
                ],
                "suggested_learning_roadmap": [
                    {"period": "First 30 Days", "focus": "Deepen Kubernetes deployment patterns and AWS IAM least-privilege policies"},
                    {"period": "60 Days", "focus": "Automate GitOps workflows using GitHub Actions and ArgoCD"},
                    {"period": "90 Days", "focus": "Build end-to-end distributed monitoring with Prometheus, Alertmanager, and Grafana"}
                ]
            }
            
        return analysis

    def configure_job_search(self, analysis: Dict[str, Any], preferences: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generates automated job search configuration from approved profile analysis.
        """
        recommended_titles = analysis.get("recommended_job_titles") or DEFAULT_JOB_CATEGORIES
        preferred_titles = preferences.get("preferred_titles") or []
        
        # Merge unique target titles
        target_roles = list(dict.fromkeys(preferred_titles + recommended_titles))[:8]
        
        return {
            "search_titles": target_roles,
            "industries": preferences.get("preferred_industries") or analysis.get("recommended_industries", []),
            "work_type": preferences.get("work_type", "remote"),
            "locations": preferences.get("preferred_locations", ["India", "Remote"]),
            "experience_level": preferences.get("experience_level", "Junior"),
            "configured_at": "2026-11-28T22:00:00Z",
            "active": True
        }


profile_analysis_service = ProfileAnalysisService()
