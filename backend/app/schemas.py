from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=255)
    role: str = "Student"
    consent_service_terms: bool = True
    consent_ai_training: bool = False


class LoginRequest(BaseModel):
    email: str
    password: str


class VerifyEmailRequest(BaseModel):
    token: str


class PasswordResetRequest(BaseModel):
    email: str


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8, max_length=128)


class ConsentUpdateRequest(BaseModel):
    consent_type: str
    granted: bool


class CandidateProfileIn(BaseModel):
    full_name: str = "Candidate"
    career_level: str = "Undergraduate"
    preferred_domain: str = "AI / Machine Learning"
    preferred_occupations: str = "ML Engineer, Data Scientist, Software Engineer"
    preferred_industries: str = "Technology, AI, Mathematics, Finance, Research"
    country_of_residence: str = "India"
    work_authorization: str = "India (requires sponsorship abroad)"
    relocation_preference: str = "Open to international relocation"
    visa_sponsorship_required: bool = True
    skills_csv: str = "Python, C++, SQL, Mathematics, Machine Learning"
    work_preference: str = "Remote worldwide"
    career_objective: str = "Paid internship"
    graduation_year: int = 2028
    availability: str = "Immediate / Summer & Off-cycle"
    daily_learning_hours: float = 2.5
    expected_stipend_monthly_usd: int = 800
    languages_csv: str = "English"
    github_url: str = ""
    linkedin_url: str = ""
    portfolio_url: str = ""
    publications_summary: str = ""
    certifications_summary: str = ""
    projects_summary: str = ""
    resume_text: str = ""


class CandidateProfileOut(CandidateProfileIn):
    id: int
    user_id: int | None = None

    model_config = {"from_attributes": True}


class ScoreBreakdown(BaseModel):
    K_technical_skills: float
    R_career_relevance: float
    E_education_experience: float
    L_location_preference: float
    P_compensation_preference: float
    F_listing_freshness: float
    V_verification_confidence: float
    total_score: float


class OpportunityMatchOut(BaseModel):
    id: int
    company_name: str
    country: str
    city: str
    title: str
    domain: str
    opportunity_type: str
    source_sheet: str
    direct_apply_url: str
    official_description_url: str
    deadline: str
    duration: str
    pay_stipend: str
    required_skills: str
    preferred_skills: str
    education_requirement: str
    work_mode: str
    international_eligibility: str
    visa_relocation: str
    apply_from_india: str
    before_graduation: str
    checked_date: str
    why_apply_caveat: str
    evidence_status: str
    is_verified_open: bool
    eligibility_status: str
    eligibility_reasons: list[str]
    match_score: float
    score_breakdown: ScoreBreakdown
    missing_skills: list[str]


class ResumeAnalyzeRequest(BaseModel):
    resume_text: str = Field(..., min_length=20)
    target_role: str = "AI / Machine Learning Intern"
    job_description: str = ""


class RoadmapOptimizeRequest(BaseModel):
    target_role: str = "AI / ML Engineer"
    daily_hours: float = Field(default=2.5, ge=0.5, le=12.0)
    weeks: int = Field(default=4, ge=1, le=24)
    current_skills: list[str] = []


class OutreachGenerateRequest(BaseModel):
    lead_id: int | None = None
    company_name: str = ""
    recipient_name: str = ""
    technical_focus: str = ""
    suggested_project: str = ""
    candidate_name: str = "Candidate"
    candidate_background: str = "B.Tech Mathematics and Computing undergraduate"
    github_url: str = ""


class ApplicationCreate(BaseModel):
    opportunity_id: int | None = None
    company_name: str
    role_title: str
    application_link: str = ""
    deadline: str = ""
    stage: str = "Discovered"
    notes: str = ""


class ApplicationUpdate(BaseModel):
    stage: str | None = None
    application_date: str | None = None
    recruiter_contacted: str | None = None
    email_sent: str | None = None
    follow_up_date: str | None = None
    response_received: str | None = None
    interview_status: str | None = None
    rejection_status: str | None = None
    offer_status: str | None = None
    notes: str | None = None


class InterviewSessionRequest(BaseModel):
    domain: str = "AI / Machine Learning"
    company_name: str = ""
    difficulty: str = "Intermediate"
    interview_type: str = "Mixed"


class InterviewEvaluateRequest(BaseModel):
    question: str
    answer: str
    domain: str = "AI / Machine Learning"
    expected_concepts: list[str] = []
