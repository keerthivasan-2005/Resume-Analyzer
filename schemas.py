from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field


# --- USER SCHEMAS ---
class UserCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=100)
    target_role: Optional[str] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    target_role: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class TokenData(BaseModel):
    email: Optional[str] = None


# --- JOB ROLE SCHEMAS ---
class JobRoleResponse(BaseModel):
    id: int
    title: str
    category: str
    description: Optional[str] = None
    required_skills: List[str]
    optional_skills: List[str] = []
    min_experience: Optional[str] = None

    class Config:
        from_attributes = True


# --- SKILL GAP SCHEMAS ---
class SkillGapRequest(BaseModel):
    job_role_id: int
    extracted_skills: List[str]


class SkillGapResponse(BaseModel):
    job_role_id: int
    job_role_title: str
    total_required_skills: int
    matched_count: int
    missing_count: int
    matched_skills: List[str]
    missing_skills: List[str]
    optional_matched_skills: List[str] = []
    skill_match_percentage: float
    rating: str


# --- RECOMMENDATION SCHEMA ---
class RecommendationItem(BaseModel):
    skill: str
    priority: str  # "High", "Medium", "Low"
    reason: str
    recommended_topics: List[str]


# --- ANALYSIS PERSISTENCE SCHEMAS ---
class AnalysisRunRequest(BaseModel):
    job_role_id: int
    filename: Optional[str] = "uploaded_resume.pdf"
    file_size: Optional[int] = 1024
    extracted_skills: List[str]


class AnalysisResponse(BaseModel):
    id: int
    user_id: int
    job_role_id: Optional[int] = None
    filename: str
    file_size: int
    target_role: str
    matched_skills: List[str]
    missing_skills: List[str]
    optional_matched_skills: List[str] = []
    all_extracted_skills: List[str] = []
    match_percentage: float
    rating: str
    recommendations: List[RecommendationItem]
    message: Optional[str] = None
    created_at: datetime

    # --- Mode-aware fields (populated for custom_jd; None/default for job_role) ---
    # These allow history and detail views to render correctly for both modes.
    analysis_mode: Optional[str] = "job_role"      # "job_role" | "custom_jd"
    jd_company: Optional[str] = None               # company name from custom JD
    jd_required_skills: Optional[List[str]] = None # JD required skills (custom_jd only)
    jd_preferred_skills: Optional[List[str]] = None# JD preferred skills (custom_jd only)
    matched_required: Optional[List[str]] = None   # resume ∩ jd_required (custom_jd only)
    missing_required: Optional[List[str]] = None   # jd_required − resume (custom_jd only)
    required_match_percentage: Optional[float] = None  # primary score for custom_jd

    class Config:
        from_attributes = True


# --- DASHBOARD STATS SCHEMA ---
class SkillStatItem(BaseModel):
    name: str
    count: int


class DashboardStats(BaseModel):
    total_analyses: int
    avg_match_percentage: float
    top_extracted_skills: List[SkillStatItem]
    top_missing_skills: List[SkillStatItem]
    recent_analyses: List[AnalysisResponse]


# --- CUSTOM JD ANALYSIS SCHEMAS ---
class CustomJDAnalysisResponse(BaseModel):
    """
    Extended response for custom job description analysis.
    Returned by POST /api/resume/analyze-jd
    """
    id: int
    user_id: int
    filename: str
    file_size: int
    analysis_mode: str                       # always "custom_jd"

    # JD metadata
    job_title: str                           # user-supplied or inferred
    company_name: Optional[str] = None

    # Skills from the JD
    jd_required_skills: List[str]            # skills classified as required in JD
    jd_preferred_skills: List[str]           # skills classified as preferred in JD
    jd_all_skills: List[str]                 # all skills found in JD

    # Skills from the resume
    resume_skills: List[str]                 # all skills extracted from the resume

    # Comparison
    matched_required: List[str]              # resume ∩ jd_required
    missing_required: List[str]              # jd_required - resume
    matched_preferred: List[str]             # resume ∩ jd_preferred
    missing_preferred: List[str]             # jd_preferred - resume

    # Scores — required-skill percentage is the primary score
    required_match_percentage: float         # (matched_required / jd_required) * 100
    preferred_match_percentage: Optional[float] = None  # separate, clearly labelled

    # Rating based on required_match_percentage only
    rating: str

    # Experience / qualification requirements extracted from JD text
    experience_requirements: List[str] = []

    # Prioritised learning recommendations
    recommendations: List[RecommendationItem]

    # Informational message (e.g. "No recognized skills found")
    message: Optional[str] = None

    created_at: datetime

    class Config:
        from_attributes = True
