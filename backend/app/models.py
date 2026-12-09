from datetime import UTC, datetime
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(512))
    full_name: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(64), default="Student", index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verification_token: Mapped[str] = mapped_column(String(255), default="")
    reset_token: Mapped[str] = mapped_column(String(255), default="")
    reset_token_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    oauth_provider: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    profile: Mapped["CandidateProfile | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    educations: Mapped[list["Education"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    experiences: Mapped[list["Experience"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    user_skills: Mapped[list["UserSkill"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    resumes: Mapped[list["Resume"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    applications: Mapped[list["ApplicationRecord"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    consents: Mapped[list["ConsentRecord"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class CandidateProfile(Base):
    __tablename__ = "profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), unique=True, nullable=True, index=True)
    full_name: Mapped[str] = mapped_column(String(255), default="Candidate")
    career_level: Mapped[str] = mapped_column(String(120), default="Undergraduate")
    preferred_domain: Mapped[str] = mapped_column(String(255), default="AI / Machine Learning")
    preferred_occupations: Mapped[str] = mapped_column(Text, default="ML Engineer, Data Scientist, Software Engineer")
    preferred_industries: Mapped[str] = mapped_column(Text, default="Technology, AI, Mathematics, Finance, Research")
    country_of_residence: Mapped[str] = mapped_column(String(120), default="India")
    work_authorization: Mapped[str] = mapped_column(String(255), default="India (requires sponsorship abroad)")
    relocation_preference: Mapped[str] = mapped_column(String(120), default="Open to international relocation")
    visa_sponsorship_required: Mapped[bool] = mapped_column(Boolean, default=True)
    skills_csv: Mapped[str] = mapped_column(Text, default="Python, C++, SQL, Mathematics, Machine Learning")
    work_preference: Mapped[str] = mapped_column(String(120), default="Remote worldwide")
    career_objective: Mapped[str] = mapped_column(String(255), default="Paid internship")
    graduation_year: Mapped[int] = mapped_column(Integer, default=2028)
    availability: Mapped[str] = mapped_column(String(120), default="Immediate / Summer & Off-cycle")
    daily_learning_hours: Mapped[float] = mapped_column(Float, default=2.5)
    expected_stipend_monthly_usd: Mapped[int] = mapped_column(Integer, default=800)
    languages_csv: Mapped[str] = mapped_column(String(255), default="English")
    github_url: Mapped[str] = mapped_column(String(255), default="")
    linkedin_url: Mapped[str] = mapped_column(String(255), default="")
    portfolio_url: Mapped[str] = mapped_column(String(255), default="")
    publications_summary: Mapped[str] = mapped_column(Text, default="")
    certifications_summary: Mapped[str] = mapped_column(Text, default="")
    projects_summary: Mapped[str] = mapped_column(Text, default="")
    resume_text: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    user: Mapped[User | None] = relationship(back_populates="profile")


class Education(Base):
    __tablename__ = "education"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    institution: Mapped[str] = mapped_column(String(255))
    degree: Mapped[str] = mapped_column(String(120))
    specialization: Mapped[str] = mapped_column(String(255), default="")
    graduation_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    grade: Mapped[str] = mapped_column(String(64), default="")

    user: Mapped[User] = relationship(back_populates="educations")


class Experience(Base):
    __tablename__ = "experiences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    organization: Mapped[str] = mapped_column(String(255))
    title: Mapped[str] = mapped_column(String(255))
    experience_type: Mapped[str] = mapped_column(String(64), default="Internship")
    start_date: Mapped[str] = mapped_column(String(64), default="")
    end_date: Mapped[str] = mapped_column(String(64), default="")
    description: Mapped[str] = mapped_column(Text, default="")

    user: Mapped[User] = relationship(back_populates="experiences")


class Skill(Base):
    __tablename__ = "skills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    category: Mapped[str] = mapped_column(String(120), default="General")


class UserSkill(Base):
    __tablename__ = "user_skills"
    __table_args__ = (UniqueConstraint("user_id", "skill_id", name="uq_user_skill"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id"), index=True)
    proficiency: Mapped[str] = mapped_column(String(64), default="Intermediate")
    verification_type: Mapped[str] = mapped_column(String(64), default="self_reported")

    user: Mapped[User] = relationship(back_populates="user_skills")
    skill: Mapped[Skill] = relationship()


class Resume(Base):
    __tablename__ = "resumes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    filename: Mapped[str] = mapped_column(String(255))
    storage_path: Mapped[str] = mapped_column(Text, default="")
    sha256_hash: Mapped[str] = mapped_column(String(64), default="")
    extracted_text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    user: Mapped[User | None] = relationship(back_populates="resumes")
    versions: Mapped[list["ResumeVersion"]] = relationship(back_populates="resume", cascade="all, delete-orphan")


class ResumeVersion(Base):
    __tablename__ = "resume_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    resume_id: Mapped[int] = mapped_column(ForeignKey("resumes.id"), index=True)
    target_role: Mapped[str] = mapped_column(String(255), default="")
    tailored_summary: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    resume: Mapped[Resume] = relationship(back_populates="versions")


class ConsentRecord(Base):
    __tablename__ = "consent_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    consent_type: Mapped[str] = mapped_column(String(120))
    granted: Mapped[bool] = mapped_column(Boolean, default=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    user: Mapped[User] = relationship(back_populates="consents")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(120), index=True)
    resource: Mapped[str] = mapped_column(String(255), default="")
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Country(Base):
    __tablename__ = "countries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    iso_code: Mapped[str] = mapped_column(String(16), default="")


class Industry(Base):
    __tablename__ = "industries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, index=True)


class Occupation(Base):
    __tablename__ = "occupations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    domain: Mapped[str] = mapped_column(String(120), default="Technology")


class IngestionRun(Base):
    __tablename__ = "ingestion_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_name: Mapped[str] = mapped_column(String(255))
    source_format: Mapped[str] = mapped_column(String(32), default="xlsx")
    status: Mapped[str] = mapped_column(String(64), default="completed")
    records_processed: Mapped[int] = mapped_column(Integer, default=0)
    summary_json: Mapped[str] = mapped_column(Text, default="{}")
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    canonical_key: Mapped[str] = mapped_column(String(255), index=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    normalized_name: Mapped[str] = mapped_column(String(255), index=True)
    domain: Mapped[str] = mapped_column(String(255), default="", index=True)
    country_id: Mapped[int | None] = mapped_column(ForeignKey("countries.id"), nullable=True, index=True)
    industry_id: Mapped[int | None] = mapped_column(ForeignKey("industries.id"), nullable=True, index=True)
    country: Mapped[str] = mapped_column(String(120), index=True, default="Unverified")
    hq_city: Mapped[str] = mapped_column(String(255), default="Unverified")
    official_website: Mapped[str] = mapped_column(Text, default="Unverified")
    careers_page: Mapped[str] = mapped_column(Text, default="Unverified")
    industry: Mapped[str] = mapped_column(String(255), index=True, default="Unverified")
    description: Mapped[str] = mapped_column(Text, default="")
    founding_year: Mapped[str] = mapped_column(String(64), default="Unverified")
    company_size: Mapped[str] = mapped_column(String(120), default="Unverified")
    company_type: Mapped[str] = mapped_column(String(120), default="Unverified")
    funding_stage: Mapped[str] = mapped_column(String(120), default="Unverified")
    latest_funding_notes: Mapped[str] = mapped_column(Text, default="Unverified")
    relevant_departments: Mapped[str] = mapped_column(Text, default="")
    internship_availability: Mapped[str] = mapped_column(String(255), default="Unverified")
    entry_level_availability: Mapped[str] = mapped_column(String(255), default="Unverified")
    remote_availability: Mapped[str] = mapped_column(String(255), default="Unverified")
    international_eligibility: Mapped[str] = mapped_column(String(255), default="Unverified")
    visa_sponsorship: Mapped[str] = mapped_column(String(255), default="Unverified")
    english_environment: Mapped[str] = mapped_column(String(120), default="Unverified")
    linkedin_page: Mapped[str] = mapped_column(Text, default="Unverified")
    speculative_application: Mapped[str] = mapped_column(String(255), default="Unverified")
    talent_community: Mapped[str] = mapped_column(Text, default="Unverified")
    recruitment_email: Mapped[str] = mapped_column(String(255), default="Unverified")
    source_urls: Mapped[str] = mapped_column(Text, default="")
    last_verification_date: Mapped[str] = mapped_column(String(64), default="")
    verification_tier: Mapped[str] = mapped_column(String(255), index=True, default="Unverified")
    duplicate_status: Mapped[str] = mapped_column(String(64), default="Unique")
    is_recently_funded: Mapped[bool] = mapped_column(Boolean, default=False)
    yc_cohort: Mapped[str] = mapped_column(String(64), default="")

    aliases: Mapped[list["CompanyAlias"]] = relationship(back_populates="company", cascade="all, delete-orphan")
    sources: Mapped[list["CompanySource"]] = relationship(back_populates="company", cascade="all, delete-orphan")
    funding_rounds: Mapped[list["FundingRound"]] = relationship(back_populates="company", cascade="all, delete-orphan")
    opportunities: Mapped[list["Opportunity"]] = relationship(back_populates="company")
    contacts: Mapped[list["Contact"]] = relationship(back_populates="company")


class CompanyAlias(Base):
    __tablename__ = "company_aliases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    alias_name: Mapped[str] = mapped_column(String(255))
    normalized_alias: Mapped[str] = mapped_column(String(255), index=True)
    match_method: Mapped[str] = mapped_column(String(64), default="normalized")
    confidence: Mapped[float] = mapped_column(Float, default=1.0)

    company: Mapped[Company] = relationship(back_populates="aliases")


class CompanySource(Base):
    __tablename__ = "company_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    ingestion_run_id: Mapped[int | None] = mapped_column(ForeignKey("ingestion_runs.id"), nullable=True)
    source_sheet: Mapped[str] = mapped_column(String(120), default="Master Company Database")
    source_url: Mapped[str] = mapped_column(Text, default="")
    verified_at: Mapped[str] = mapped_column(String(64), default="")

    company: Mapped[Company] = relationship(back_populates="sources")


class FundingRound(Base):
    __tablename__ = "funding_rounds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    stage: Mapped[str] = mapped_column(String(120), default="Unverified")
    amount_reported: Mapped[str] = mapped_column(String(255), default="")
    source_url: Mapped[str] = mapped_column(Text, default="")
    date_checked: Mapped[str] = mapped_column(String(64), default="")
    caveat: Mapped[str] = mapped_column(Text, default="")

    company: Mapped[Company] = relationship(back_populates="funding_rounds")


class Contact(Base):
    __tablename__ = "professional_contacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id"), nullable=True, index=True)
    company_name: Mapped[str] = mapped_column(String(255), index=True)
    contact_name: Mapped[str] = mapped_column(String(255), default="Unverified")
    designation: Mapped[str] = mapped_column(String(255), default="Unverified")
    contact_category: Mapped[str] = mapped_column(String(64), index=True)
    public_email: Mapped[str] = mapped_column(String(255), default="Unverified")
    recruitment_email: Mapped[str] = mapped_column(String(255), default="Unverified")
    linkedin_url: Mapped[str] = mapped_column(Text, default="Unverified")
    official_contact_page: Mapped[str] = mapped_column(Text, default="Unverified")
    github_url: Mapped[str] = mapped_column(Text, default="Unverified")
    source_url: Mapped[str] = mapped_column(Text, default="")
    verification_date: Mapped[str] = mapped_column(String(64), default="")
    approach_notes: Mapped[str] = mapped_column(Text, default="")
    suggested_outreach: Mapped[str] = mapped_column(Text, default="")

    company: Mapped[Company | None] = relationship(back_populates="contacts")
    sources: Mapped[list["ContactSource"]] = relationship(back_populates="contact", cascade="all, delete-orphan")


class ContactSource(Base):
    __tablename__ = "contact_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contact_id: Mapped[int] = mapped_column(ForeignKey("professional_contacts.id"), index=True)
    source_sheet: Mapped[str] = mapped_column(String(120))
    source_url: Mapped[str] = mapped_column(Text, default="")
    verified_at: Mapped[str] = mapped_column(String(64), default="")

    contact: Mapped[Contact] = relationship(back_populates="sources")


class Opportunity(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id"), nullable=True, index=True)
    company_name: Mapped[str] = mapped_column(String(255), index=True)
    country: Mapped[str] = mapped_column(String(120), index=True, default="Unverified")
    city: Mapped[str] = mapped_column(String(255), default="Unverified")
    title: Mapped[str] = mapped_column(String(300), index=True)
    domain: Mapped[str] = mapped_column(String(255), index=True, default="General Tech")
    opportunity_type: Mapped[str] = mapped_column(String(120), index=True, default="Opportunity")
    source_sheet: Mapped[str] = mapped_column(String(120), index=True)
    direct_apply_url: Mapped[str] = mapped_column(Text, default="")
    official_description_url: Mapped[str] = mapped_column(Text, default="")
    posting_date: Mapped[str] = mapped_column(String(120), default="Not publicly available")
    deadline: Mapped[str] = mapped_column(String(255), default="Not publicly available")
    duration: Mapped[str] = mapped_column(String(255), default="Unverified")
    start_date: Mapped[str] = mapped_column(String(120), default="Unverified")
    pay_stipend: Mapped[str] = mapped_column(String(255), default="Not disclosed")
    required_skills: Mapped[str] = mapped_column(Text, default="")
    preferred_skills: Mapped[str] = mapped_column(Text, default="")
    education_requirement: Mapped[str] = mapped_column(Text, default="Unverified")
    experience_requirement: Mapped[str] = mapped_column(Text, default="Unverified")
    language: Mapped[str] = mapped_column(String(120), default="English")
    work_mode: Mapped[str] = mapped_column(String(120), index=True, default="Unverified")
    international_eligibility: Mapped[str] = mapped_column(String(255), default="Unverified")
    visa_relocation: Mapped[str] = mapped_column(String(255), default="Unverified")
    apply_from_india: Mapped[str] = mapped_column(String(255), default="Unverified")
    before_graduation: Mapped[str] = mapped_column(String(120), default="Unverified")
    checked_date: Mapped[str] = mapped_column(String(64), default="")
    excel_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    priority: Mapped[str] = mapped_column(String(120), default="Unclassified")
    why_apply_caveat: Mapped[str] = mapped_column(Text, default="")
    evidence_status: Mapped[str] = mapped_column(String(255), index=True, default="Unverified")
    is_verified_open: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    verification_confidence: Mapped[float] = mapped_column(Float, default=50.0)
    dedupe_key: Mapped[str] = mapped_column(String(512), index=True)

    company: Mapped[Company | None] = relationship(back_populates="opportunities")
    job_skills: Mapped[list["JobSkill"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    locations: Mapped[list["JobLocation"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    eligibility: Mapped["JobEligibility | None"] = relationship(
        back_populates="job", uselist=False, cascade="all, delete-orphan"
    )
    verification: Mapped["JobVerification | None"] = relationship(
        back_populates="job", uselist=False, cascade="all, delete-orphan"
    )


class JobSkill(Base):
    __tablename__ = "job_skills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"), index=True)
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id"), index=True)
    requirement_type: Mapped[str] = mapped_column(String(32), default="required")

    job: Mapped[Opportunity] = relationship(back_populates="job_skills")
    skill: Mapped[Skill] = relationship()


class JobLocation(Base):
    __tablename__ = "job_locations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"), index=True)
    country: Mapped[str] = mapped_column(String(120), default="Unverified")
    city: Mapped[str] = mapped_column(String(255), default="Unverified")
    work_mode: Mapped[str] = mapped_column(String(120), default="Unverified")

    job: Mapped[Opportunity] = relationship(back_populates="locations")


class JobEligibility(Base):
    __tablename__ = "job_eligibility"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"), unique=True, index=True)
    international_eligibility: Mapped[str] = mapped_column(String(255), default="Unverified")
    visa_relocation: Mapped[str] = mapped_column(String(255), default="Unverified")
    apply_from_india: Mapped[str] = mapped_column(String(255), default="Unverified")
    before_graduation: Mapped[str] = mapped_column(String(120), default="Unverified")

    job: Mapped[Opportunity] = relationship(back_populates="eligibility")


class JobVerification(Base):
    __tablename__ = "job_verification"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"), unique=True, index=True)
    status_label: Mapped[str] = mapped_column(String(120), default="Requires manual review")
    evidence_status: Mapped[str] = mapped_column(String(255), default="Unverified")
    confidence: Mapped[float] = mapped_column(Float, default=50.0)
    source_url: Mapped[str] = mapped_column(Text, default="")
    verified_at: Mapped[str] = mapped_column(String(64), default="")

    job: Mapped[Opportunity] = relationship(back_populates="verification")


class OutreachLead(Base):
    __tablename__ = "outreach_leads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    company_name: Mapped[str] = mapped_column(String(255), index=True)
    source_sheet: Mapped[str] = mapped_column(String(120), index=True)
    country: Mapped[str] = mapped_column(String(120), default="Unverified")
    city: Mapped[str] = mapped_column(String(255), default="")
    team_size: Mapped[str] = mapped_column(String(64), default="")
    yc_cohort: Mapped[str] = mapped_column(String(64), default="")
    technical_focus: Mapped[str] = mapped_column(Text, default="")
    website: Mapped[str] = mapped_column(Text, default="")
    evidence_url: Mapped[str] = mapped_column(Text, default="")
    careers_page: Mapped[str] = mapped_column(Text, default="")
    current_openings: Mapped[str] = mapped_column(Text, default="")
    india_remote_eligibility: Mapped[str] = mapped_column(String(255), default="Unverified")
    named_contacts: Mapped[str] = mapped_column(Text, default="")
    public_contact: Mapped[str] = mapped_column(Text, default="")
    contact_caveat: Mapped[str] = mapped_column(Text, default="")
    suggested_mini_project: Mapped[str] = mapped_column(Text, default="")
    outreach_subject: Mapped[str] = mapped_column(String(255), default="")
    outreach_draft: Mapped[str] = mapped_column(Text, default="")
    verification_level: Mapped[str] = mapped_column(String(255), default="")
    research_date: Mapped[str] = mapped_column(String(64), default="")


class OutreachDraft(Base):
    __tablename__ = "outreach_drafts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    company_name: Mapped[str] = mapped_column(String(255))
    recipient: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(255))
    body: Mapped[str] = mapped_column(Text)
    approved_by_user: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    events: Mapped[list["OutreachEvent"]] = relationship(back_populates="draft", cascade="all, delete-orphan")


class OutreachEvent(Base):
    __tablename__ = "outreach_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    draft_id: Mapped[int] = mapped_column(ForeignKey("outreach_drafts.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    draft: Mapped[OutreachDraft] = relationship(back_populates="events")


class CountryPortal(Base):
    __tablename__ = "country_portals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    country: Mapped[str] = mapped_column(String(120), index=True)
    resource_name: Mapped[str] = mapped_column(String(255))
    portal_type: Mapped[str] = mapped_column(String(120))
    url: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(120), default="English")
    use_case: Mapped[str] = mapped_column(Text, default="")
    evidence: Mapped[str] = mapped_column(Text, default="")


class VerificationLog(Base):
    __tablename__ = "verification_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    subject: Mapped[str] = mapped_column(String(300), index=True)
    country: Mapped[str] = mapped_column(String(120), default="")
    evidence_result: Mapped[str] = mapped_column(Text, default="")
    source_url: Mapped[str] = mapped_column(Text, default="")
    direct_application_url: Mapped[str] = mapped_column(Text, default="")
    verification_date: Mapped[str] = mapped_column(String(64), default="")
    next_step: Mapped[str] = mapped_column(Text, default="")
    source_sheet: Mapped[str] = mapped_column(String(120), default="Research Sources Verification")


class CoverageMetric(Base):
    __tablename__ = "coverage_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    batch_name: Mapped[str] = mapped_column(String(64), index=True)
    region_or_measure: Mapped[str] = mapped_column(String(255))
    metric_a: Mapped[str] = mapped_column(String(120), default="")
    metric_b: Mapped[str] = mapped_column(String(120), default="")
    metric_c: Mapped[str] = mapped_column(String(120), default="")
    metric_d: Mapped[str] = mapped_column(String(120), default="")
    notes: Mapped[str] = mapped_column(Text, default="")


class ApplicationRecord(Base):
    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    opportunity_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id"), nullable=True)
    company_name: Mapped[str] = mapped_column(String(255), index=True)
    role_title: Mapped[str] = mapped_column(String(300))
    application_link: Mapped[str] = mapped_column(Text, default="")
    deadline: Mapped[str] = mapped_column(String(255), default="")
    application_date: Mapped[str] = mapped_column(String(64), default="")
    recruiter_contacted: Mapped[str] = mapped_column(String(64), default="No")
    email_sent: Mapped[str] = mapped_column(String(64), default="No")
    follow_up_date: Mapped[str] = mapped_column(String(64), default="")
    response_received: Mapped[str] = mapped_column(String(64), default="No")
    interview_status: Mapped[str] = mapped_column(String(120), default="Not started")
    rejection_status: Mapped[str] = mapped_column(String(64), default="No")
    offer_status: Mapped[str] = mapped_column(String(64), default="No")
    notes: Mapped[str] = mapped_column(Text, default="")
    stage: Mapped[str] = mapped_column(String(64), default="Discovered")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    user: Mapped[User | None] = relationship(back_populates="applications")
    events: Mapped[list["ApplicationEvent"]] = relationship(back_populates="application", cascade="all, delete-orphan")


class ApplicationEvent(Base):
    __tablename__ = "application_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(64))
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    application: Mapped[ApplicationRecord] = relationship(back_populates="events")


class CompanyFollow(Base):
    __tablename__ = "company_follows"
    __table_args__ = (UniqueConstraint("user_id", "company_id", name="uq_user_company_follow"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SavedOpportunity(Base):
    __tablename__ = "saved_opportunities"
    __table_args__ = (UniqueConstraint("user_id", "opportunity_id", name="uq_user_saved_opp"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    opportunity_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    body: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(64), default="vacancy_alert")
    link: Mapped[str] = mapped_column(String(255), default="/opportunities")
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
