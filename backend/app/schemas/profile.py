from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class SkillBase(BaseModel):
    name: str
    category: str = "General"
    years_experience: float = 1.0
    proficiency: str = "Intermediate"

class SkillCreate(SkillBase):
    pass

class SkillResponse(SkillBase):
    id: str

    class Config:
        from_attributes = True

class ExperienceBase(BaseModel):
    company: str
    title: str
    location: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    is_current: str = "false"
    description: Optional[str] = None
    bullet_points: List[str] = []

class ExperienceCreate(ExperienceBase):
    pass

class ExperienceResponse(ExperienceBase):
    id: str

    class Config:
        from_attributes = True

class EducationBase(BaseModel):
    institution: str
    degree: str
    field_of_study: Optional[str] = None
    start_year: Optional[str] = None
    end_year: Optional[str] = None

class EducationCreate(EducationBase):
    pass

class EducationResponse(EducationBase):
    id: str

    class Config:
        from_attributes = True

class CertificationBase(BaseModel):
    name: str
    issuer: str
    issue_date: Optional[str] = None
    expiry_date: Optional[str] = None
    credential_id: Optional[str] = None
    credential_url: Optional[str] = None

class CertificationCreate(CertificationBase):
    pass

class CertificationResponse(CertificationBase):
    id: str

    class Config:
        from_attributes = True

class ResumeDocumentResponse(BaseModel):
    id: str
    filename: str
    file_type: str
    is_primary: str

    class Config:
        from_attributes = True

class ApprovalPolicySchema(BaseModel):
    auto_apply_min_score: float = 85.0
    auto_apply_enabled: bool = False
    require_salary_approval: bool = True
    require_legal_approval: bool = True
    allowed_sources: List[str] = ["linkedin", "indeed", "naukri", "career_site", "wellfound"]
    blacklisted_companies: List[str] = []
    max_daily_applications: int = 10

class AboutMeSchema(BaseModel):
    tell_about_yourself: Optional[str] = None
    current_role: Optional[str] = None
    total_years_experience: Optional[float] = None
    employment_status: Optional[str] = "Actively Looking"
    previous_experience_summary: Optional[str] = None
    major_technical_strengths: List[str] = []
    career_achievements: List[str] = []
    projects_summary: Optional[str] = None
    career_objectives: Optional[str] = None
    reason_for_looking: Optional[str] = None

class JobPreferencesSchema(BaseModel):
    preferred_titles: List[str] = [
        "AWS Cloud Engineer",
        "Junior DevOps Engineer",
        "Cloud Support Engineer",
        "Linux Administrator",
        "Infrastructure Engineer",
        "Cloud Operations Engineer"
    ]
    preferred_industries: List[str] = [
        "Cloud Computing & SaaS",
        "Financial Technology (FinTech)",
        "Enterprise Software"
    ]
    preferred_locations: List[str] = ["Bangalore", "Hyderabad", "Pune", "Remote - India"]
    work_type: str = "remote"  # Remote, Hybrid, On-site
    willing_to_relocate: bool = True
    employment_type: str = "Full-time"  # Full-time, Contract, Internship
    experience_level: str = "Junior"  # Junior, Mid-Level, Senior
    notice_period: str = "Immediate"  # Immediate, 15 Days, 30 Days, 60 Days, 90 Days
    preferred_company_types: List[str] = ["Product Companies", "Startups", "Enterprise MNCs"]
    recommended_categories: List[str] = []

class SalaryPreferencesSchema(BaseModel):
    country: str = "India"
    currency: str = "INR"  # ISO 4217
    min_salary: float = 500000.0  # ₹5,00,000
    max_salary: float = 1200000.0  # ₹12,00,000
    period: str = "annual"  # annual, monthly, hourly

class ProfileAnalysisSchema(BaseModel):
    profile_summary: Optional[str] = None
    technical_skill_summary: Optional[str] = None
    experience_classification: Optional[str] = None
    recommended_job_titles: List[str] = []
    recommended_industries: List[str] = []
    career_opportunities: List[str] = []
    skill_gaps: List[str] = []
    suggested_learning_roadmap: List[Dict[str, Any]] = []
    approved_at: Optional[str] = None

class OnboardingProgressUpdate(BaseModel):
    step: int
    data: Optional[Dict[str, Any]] = None
    completed: Optional[bool] = False

class UserProfileBase(BaseModel):
    headline: Optional[str] = None
    summary: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    target_roles: List[str] = []
    target_locations: List[str] = []
    target_salary_min: Optional[float] = None
    preferred_work_type: str = "remote"
    approval_policy: Optional[ApprovalPolicySchema] = None
    
    # Onboarding and Analysis
    onboarding_completed: bool = False
    onboarding_step: int = 1
    onboarding_data: Dict[str, Any] = {}
    about_me: Dict[str, Any] = {}
    job_preferences: Dict[str, Any] = {}
    salary_preferences: Dict[str, Any] = {}
    ai_analysis: Dict[str, Any] = {}
    profile_approved: bool = False
    profile_version: int = 1
    projects: List[Dict[str, Any]] = []

class UserProfileCreate(UserProfileBase):
    pass

class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    headline: Optional[str] = None
    summary: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    target_roles: Optional[List[str]] = None
    target_locations: Optional[List[str]] = None
    target_salary_min: Optional[float] = None
    preferred_work_type: Optional[str] = None
    approval_policy: Optional[ApprovalPolicySchema] = None
    onboarding_completed: Optional[bool] = None
    onboarding_step: Optional[int] = None
    onboarding_data: Optional[Dict[str, Any]] = None
    about_me: Optional[Dict[str, Any]] = None
    job_preferences: Optional[Dict[str, Any]] = None
    job_site_answers: Optional[Dict[str, Any]] = None
    salary_preferences: Optional[Dict[str, Any]] = None
    ai_analysis: Optional[Dict[str, Any]] = None
    profile_approved: Optional[bool] = None
    profile_version: Optional[int] = None
    projects: Optional[List[Dict[str, Any]]] = None
    skills: Optional[List[Dict[str, Any]]] = None
    experiences: Optional[List[Dict[str, Any]]] = None
    educations: Optional[List[Dict[str, Any]]] = None
    certifications: Optional[List[Dict[str, Any]]] = None

class UserProfileResponse(UserProfileBase):
    id: str
    user_id: str
    full_name: Optional[str] = None
    email: Optional[str] = None
    skills: List[SkillResponse] = []
    experiences: List[ExperienceResponse] = []
    educations: List[EducationResponse] = []
    certifications: List[CertificationResponse] = []
    documents: List[ResumeDocumentResponse] = []

    class Config:
        from_attributes = True
