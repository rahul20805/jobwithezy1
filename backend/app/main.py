from __future__ import annotations

import hashlib
import secrets
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from .config import CORS_ORIGINS, KANBAN_STAGES, SUPPORTED_ROLES, UPLOAD_DIR
from .database import SessionLocal, get_db
from .db_migrate import run_migrations
from .etl.importer import export_companies_csv, import_talentorbit_csv, import_workbook
from .ml.trainer import get_evaluation_report, load_ml_bundle, train_and_evaluate_models
from .models import (
    ApplicationEvent,
    ApplicationRecord,
    AuditLog,
    CandidateProfile,
    Company,
    CompanyAlias,
    CompanyFollow,
    CompanySource,
    ConsentRecord,
    Contact,
    CountryPortal,
    CoverageMetric,
    FundingRound,
    IngestionRun,
    Notification,
    Opportunity,
    OutreachLead,
    Resume,
    SavedOpportunity,
    User,
    VerificationLog,
)
from .schemas import (
    ApplicationCreate,
    ApplicationUpdate,
    CandidateProfileIn,
    CandidateProfileOut,
    ConsentUpdateRequest,
    InterviewEvaluateRequest,
    InterviewSessionRequest,
    LoginRequest,
    OutreachGenerateRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RegisterRequest,
    ResumeAnalyzeRequest,
    RoadmapOptimizeRequest,
    VerifyEmailRequest,
)
from .services.auth import (
    REVOKED_JTIS,
    bearer_scheme,
    create_access_token,
    decode_access_token,
    get_optional_user,
    hash_password,
    record_audit,
    require_current_user,
    require_roles,
    validate_role,
    verify_password,
)
from .services.interview import evaluate_answer, get_interview_questions
from .services.matching import rank_opportunities
from .services.optimizer import optimize_learning_roadmap
from .services.outreach import generate_outreach
from .services.resume_analyzer import analyze_resume


@asynccontextmanager
async def lifespan(_app: FastAPI):
    run_migrations()
    with SessionLocal() as db:
        import_workbook(db, force=False)
        if load_ml_bundle() is None:
            train_and_evaluate_models(db)
    yield


app = FastAPI(
    title="JOBWITH EZY1 API",
    description="Global AI-powered career, recruitment, verification & skill development platform.",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://job.ezy1.site",
        "https://www.job.ezy1.site",
        *[o for o in CORS_ORIGINS if o != "*"],
    ],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _get_or_create_profile(db: Session, user: User | None = None) -> CandidateProfile:
    if user:
        profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
        if not profile:
            profile = CandidateProfile(user_id=user.id, full_name=user.full_name)
            db.add(profile)
            db.commit()
            db.refresh(profile)
        return profile
    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id.is_(None)).order_by(CandidateProfile.id.asc()).first()
    if not profile:
        profile = CandidateProfile(user_id=None)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    companies = db.query(func.count(Company.id)).scalar() or 0
    opportunities = db.query(func.count(Opportunity.id)).scalar() or 0
    return {
        "brand": "JOBWITH EZY1",
        "phase": "Phase 1",
        "status": "ok",
        "companies_loaded": companies,
        "opportunities_loaded": opportunities,
        "supported_roles": SUPPORTED_ROLES,
    }


# ---------------------------------------------------------------------------
# Authentication, RBAC & Privacy Routes
# ---------------------------------------------------------------------------

@app.post("/api/auth/register")
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if "@" not in email:
        raise HTTPException(status_code=400, detail="Valid email address required.")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    role = validate_role(payload.role)
    ver_token = secrets.token_urlsafe(24)
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role=role,
        email_verified=False,
        verification_token=ver_token,
    )
    db.add(user)
    db.flush()
    db.add(CandidateProfile(user_id=user.id, full_name=user.full_name))
    db.add(ConsentRecord(user_id=user.id, consent_type="service_terms", granted=payload.consent_service_terms))
    db.add(ConsentRecord(user_id=user.id, consent_type="ai_training", granted=payload.consent_ai_training))
    db.commit()
    db.refresh(user)

    record_audit(db, action="user_registered", user_id=user.id, resource="users", details=f"role={role}")
    token = create_access_token(user)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "email_verified": user.email_verified,
        },
        "verification_token_dev_only": ver_token,
    }


@app.post("/api/auth/verify-email")
def verify_email(payload: VerifyEmailRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.verification_token == payload.token).first()
    if not user:
        raise HTTPException(status_code=400, detail="Invalid verification token.")
    user.email_verified = True
    user.verification_token = ""
    db.commit()
    record_audit(db, action="email_verified", user_id=user.id, resource="users")
    return {"verified": True, "email": user.email}


@app.post("/api/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email, User.is_active.is_(True)).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    record_audit(db, action="user_login", user_id=user.id, resource="auth")
    return {
        "access_token": create_access_token(user),
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "email_verified": user.email_verified,
        },
    }


@app.post("/api/auth/logout")
def logout(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
):
    if creds:
        payload = decode_access_token(creds.credentials)
        jti = payload.get("jti")
        if jti:
            REVOKED_JTIS.add(jti)
    record_audit(db, action="user_logout", user_id=user.id, resource="auth")
    return {"logged_out": True}


@app.post("/api/auth/password-reset/request")
def request_password_reset(payload: PasswordResetRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.strip().lower()).first()
    if not user:
        return {"message": "If an account exists, a reset token has been generated."}
    token = secrets.token_urlsafe(24)
    user.reset_token = token
    user.reset_token_expires_at = datetime.now(UTC) + timedelta(minutes=30)
    db.commit()
    record_audit(db, action="password_reset_requested", user_id=user.id, resource="auth")
    return {
        "message": "Password reset token generated.",
        "reset_token_dev_only": token,
    }


@app.post("/api/auth/password-reset/confirm")
def confirm_password_reset(payload: PasswordResetConfirm, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.reset_token == payload.token).first()
    if not user or not user.reset_token_expires_at:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")
    exp = user.reset_token_expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=UTC)
    if exp < datetime.now(UTC):
        raise HTTPException(status_code=400, detail="Reset token expired.")
    user.password_hash = hash_password(payload.new_password)
    user.reset_token = ""
    user.reset_token_expires_at = None
    db.commit()
    record_audit(db, action="password_reset_completed", user_id=user.id, resource="auth")
    return {"reset": True}


@app.get("/api/auth/me")
def get_me(user: User = Depends(require_current_user), db: Session = Depends(get_db)):
    consents = db.query(ConsentRecord).filter(ConsentRecord.user_id == user.id).all()
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "email_verified": user.email_verified,
        "consents": [{"consent_type": c.consent_type, "granted": c.granted} for c in consents],
    }


@app.post("/api/auth/consent")
def update_consent(
    payload: ConsentUpdateRequest,
    user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
):
    rec = (
        db.query(ConsentRecord)
        .filter(ConsentRecord.user_id == user.id, ConsentRecord.consent_type == payload.consent_type)
        .first()
    )
    if rec:
        rec.granted = payload.granted
        rec.recorded_at = datetime.now(UTC)
    else:
        rec = ConsentRecord(user_id=user.id, consent_type=payload.consent_type, granted=payload.granted)
        db.add(rec)
    db.commit()
    record_audit(db, action="consent_updated", user_id=user.id, resource="consents", details=f"{payload.consent_type}={payload.granted}")
    return {"consent_type": payload.consent_type, "granted": payload.granted}


@app.get("/api/auth/export")
def export_my_data(user: User = Depends(require_current_user), db: Session = Depends(get_db)):
    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    apps = db.query(ApplicationRecord).filter(ApplicationRecord.user_id == user.id).all()
    resumes = db.query(Resume).filter(Resume.user_id == user.id).all()
    consents = db.query(ConsentRecord).filter(ConsentRecord.user_id == user.id).all()
    record_audit(db, action="data_exported", user_id=user.id, resource="users")
    return {
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "email_verified": user.email_verified,
        },
        "profile": CandidateProfileOut.model_validate(profile).model_dump() if profile else None,
        "applications": [{"company": a.company_name, "role": a.role_title, "stage": a.stage} for a in apps],
        "resumes": [{"filename": r.filename, "sha256_hash": r.sha256_hash} for r in resumes],
        "consents": [{"type": c.consent_type, "granted": c.granted} for c in consents],
    }


@app.delete("/api/auth/account")
def delete_my_account(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
):
    uid = user.id
    if creds:
        payload = decode_access_token(creds.credentials)
        if payload.get("jti"):
            REVOKED_JTIS.add(payload["jti"])
    db.query(AuditLog).filter(AuditLog.user_id == uid).update({AuditLog.user_id: None})
    db.delete(user)
    db.commit()
    record_audit(db, action="account_deleted", user_id=None, resource="users", details=f"former_user_id={uid}")
    return {"deleted": True}


# ---------------------------------------------------------------------------
# Admin Ingestion & Export Routes (RBAC Protected)
# ---------------------------------------------------------------------------

@app.post("/api/admin/reimport")
def reimport_excel(
    admin: User = Depends(require_roles("Administrator")),
    db: Session = Depends(get_db),
):
    stats = import_workbook(db, force=True)
    record_audit(db, action="workbook_reimported", user_id=admin.id, resource="ingestion_runs", details=str(stats))
    return {"status": "reimported", "stats": stats}


@app.get("/api/admin/ingestion-runs")
def list_ingestion_runs(
    admin: User = Depends(require_roles("Administrator")),
    db: Session = Depends(get_db),
):
    runs = db.query(IngestionRun).order_by(IngestionRun.id.desc()).limit(25).all()
    return {
        "items": [
            {
                "id": r.id,
                "source_name": r.source_name,
                "source_format": r.source_format,
                "status": r.status,
                "records_processed": r.records_processed,
                "summary_json": r.summary_json,
                "started_at": r.started_at.isoformat() if r.started_at else None,
            }
            for r in runs
        ]
    }


@app.get("/api/admin/export/companies.csv")
def export_companies_endpoint(
    admin: User = Depends(require_roles("Administrator")),
    db: Session = Depends(get_db),
):
    record_audit(db, action="companies_csv_exported", user_id=admin.id, resource="companies")
    csv_text = export_companies_csv(db)
    return PlainTextResponse(content=csv_text, media_type="text/csv")


@app.post("/api/admin/import-csv")
async def import_csv_endpoint(
    file: UploadFile = File(...),
    admin: User = Depends(require_roles("Administrator")),
    db: Session = Depends(get_db),
):
    raw = (await file.read()).decode("utf-8", errors="ignore")
    try:
        stats = import_talentorbit_csv(db, raw, file.filename or "upload.csv")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    record_audit(db, action="csv_imported", user_id=admin.id, resource="ingestion_runs", details=str(stats))
    return {"status": "imported", "stats": stats}


@app.get("/api/ml/metrics")
def get_ml_metrics(db: Session = Depends(get_db)):
    report = get_evaluation_report()
    if not report:
        report = train_and_evaluate_models(db)
    return report


@app.post("/api/ml/train")
def trigger_ml_training(db: Session = Depends(get_db)):
    report = train_and_evaluate_models(db)
    record_audit(db, action="ml_models_trained", user_id=None, resource="ml_bundle", details=str(report["training_corpus"]))
    return report


# ---------------------------------------------------------------------------
# Platform Intelligence & Data Explorer Routes
# ---------------------------------------------------------------------------

@app.get("/api/analytics/overview")
def analytics_overview(db: Session = Depends(get_db)):
    total_companies = db.query(func.count(Company.id)).scalar() or 0
    unique_companies = (
        db.query(func.count(Company.id))
        .filter(func.lower(Company.duplicate_status) == "unique")
        .scalar()
        or 0
    )
    total_aliases = db.query(func.count(CompanyAlias.id)).scalar() or 0
    total_sources = db.query(func.count(CompanySource.id)).scalar() or 0
    total_opps = db.query(func.count(Opportunity.id)).scalar() or 0
    verified_open_opps = (
        db.query(func.count(Opportunity.id)).filter(Opportunity.is_verified_open.is_(True)).scalar() or 0
    )
    total_contacts = db.query(func.count(Contact.id)).scalar() or 0
    total_outreach = db.query(func.count(OutreachLead.id)).scalar() or 0
    total_portals = db.query(func.count(CountryPortal.id)).scalar() or 0
    total_verifications = db.query(func.count(VerificationLog.id)).scalar() or 0
    total_applications = db.query(func.count(ApplicationRecord.id)).scalar() or 0

    top_countries = [
        {"country": row[0], "count": row[1]}
        for row in db.query(Company.country, func.count(Company.id))
        .group_by(Company.country)
        .order_by(func.count(Company.id).desc())
        .limit(12)
        .all()
    ]
    top_industries = [
        {"industry": row[0], "count": row[1]}
        for row in db.query(Company.industry, func.count(Company.id))
        .group_by(Company.industry)
        .order_by(func.count(Company.id).desc())
        .limit(10)
        .all()
    ]
    verification_tiers = [
        {"tier": row[0], "count": row[1]}
        for row in db.query(Company.verification_tier, func.count(Company.id))
        .group_by(Company.verification_tier)
        .order_by(func.count(Company.id).desc())
        .limit(8)
        .all()
    ]
    coverage = [
        {
            "batch_name": m.batch_name,
            "region_or_measure": m.region_or_measure,
            "metric_a": m.metric_a,
            "metric_b": m.metric_b,
            "metric_c": m.metric_c,
            "metric_d": m.metric_d,
            "notes": m.notes,
        }
        for m in db.query(CoverageMetric).all()
    ]

    return {
        "brand": "JOBWITH EZY1",
        "counts": {
            "master_company_leads": total_companies,
            "unique_company_leads": unique_companies,
            "company_aliases": total_aliases,
            "company_sources": total_sources,
            "total_opportunity_records": total_opps,
            "verified_open_opportunities": verified_open_opps,
            "lead_or_signal_records": total_opps - verified_open_opps,
            "contacts": total_contacts,
            "outreach_leads": total_outreach,
            "country_portals": total_portals,
            "verification_logs": total_verifications,
            "applications_tracked": total_applications,
        },
        "transparency_note": (
            f"{total_companies} Master Company Records are discovery leads, not {total_companies} confirmed active vacancies. "
            f"Currently {verified_open_opps} opportunities have verified open endpoints/listings."
        ),
        "top_countries": top_countries,
        "top_industries": top_industries,
        "verification_tiers": verification_tiers,
        "coverage": coverage,
    }


@app.get("/api/companies")
def list_companies(
    q: str = "",
    country: str = "",
    industry: str = "",
    verification_tier: str = "",
    recently_funded: bool | None = None,
    limit: int = Query(default=40, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(Company)
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Company.name.ilike(like),
                Company.industry.ilike(like),
                Company.description.ilike(like),
                Company.country.ilike(like),
                Company.domain.ilike(like),
            )
        )
    if country.strip():
        query = query.filter(Company.country.ilike(f"%{country.strip()}%"))
    if industry.strip():
        query = query.filter(Company.industry.ilike(f"%{industry.strip()}%"))
    if verification_tier.strip():
        query = query.filter(Company.verification_tier.ilike(f"%{verification_tier.strip()}%"))
    if recently_funded is not None:
        query = query.filter(Company.is_recently_funded.is_(recently_funded))

    total = query.count()
    items = query.order_by(Company.id.asc()).offset(offset).limit(limit).all()

    countries = [
        r[0]
        for r in db.query(Company.country).distinct().order_by(Company.country.asc()).all()
        if r[0]
    ]

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "countries": countries,
        "items": [
            {
                "id": c.id,
                "canonical_key": c.canonical_key,
                "name": c.name,
                "domain": c.domain,
                "country": c.country,
                "hq_city": c.hq_city,
                "official_website": c.official_website,
                "careers_page": c.careers_page,
                "industry": c.industry,
                "description": c.description,
                "company_size": c.company_size,
                "company_type": c.company_type,
                "funding_stage": c.funding_stage,
                "remote_availability": c.remote_availability,
                "visa_sponsorship": c.visa_sponsorship,
                "verification_tier": c.verification_tier,
                "duplicate_status": c.duplicate_status,
                "last_verification_date": c.last_verification_date,
                "source_urls": c.source_urls,
                "is_recently_funded": c.is_recently_funded,
                "yc_cohort": c.yc_cohort,
            }
            for c in items
        ],
    }


@app.get("/api/companies/compare")
def compare_companies(ids: str = Query(..., description="Comma-separated company IDs"), db: Session = Depends(get_db)):
    try:
        id_list = [int(x.strip()) for x in ids.split(",") if x.strip()][:5]
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="IDs must be comma-separated integers.") from exc
    companies = db.query(Company).filter(Company.id.in_(id_list)).all()
    return {
        "items": [
            {
                "id": c.id,
                "name": c.name,
                "country": c.country,
                "hq_city": c.hq_city,
                "industry": c.industry,
                "company_type": c.company_type,
                "company_size": c.company_size,
                "funding_stage": c.funding_stage,
                "remote_availability": c.remote_availability,
                "visa_sponsorship": c.visa_sponsorship,
                "international_eligibility": c.international_eligibility,
                "verification_tier": c.verification_tier,
                "yc_cohort": c.yc_cohort,
                "is_recently_funded": c.is_recently_funded,
                "opportunities_count": len(c.opportunities),
                "contacts_count": len(c.contacts),
            }
            for c in companies
        ]
    }


@app.get("/api/companies/followed/list")
def list_followed_companies(user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    uid = user.id if user else None
    follows = db.query(CompanyFollow).filter(CompanyFollow.user_id == uid).all()
    cids = [f.company_id for f in follows]
    companies = db.query(Company).filter(Company.id.in_(cids)).all() if cids else []
    return {"ids": cids, "items": [{"id": c.id, "name": c.name, "country": c.country, "industry": c.industry} for c in companies]}


@app.get("/api/companies/{company_id}")
def get_company_detail(company_id: int, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    c = db.query(Company).filter(Company.id == company_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Company not found")
    uid = user.id if user else None
    is_following = db.query(CompanyFollow).filter(CompanyFollow.user_id == uid, CompanyFollow.company_id == c.id).first() is not None
    return {
        "id": c.id,
        "canonical_key": c.canonical_key,
        "name": c.name,
        "domain": c.domain,
        "country": c.country,
        "hq_city": c.hq_city,
        "official_website": c.official_website,
        "careers_page": c.careers_page,
        "industry": c.industry,
        "description": c.description,
        "founding_year": c.founding_year,
        "company_size": c.company_size,
        "company_type": c.company_type,
        "funding_stage": c.funding_stage,
        "latest_funding_notes": c.latest_funding_notes,
        "relevant_departments": c.relevant_departments,
        "internship_availability": c.internship_availability,
        "entry_level_availability": c.entry_level_availability,
        "remote_availability": c.remote_availability,
        "international_eligibility": c.international_eligibility,
        "visa_sponsorship": c.visa_sponsorship,
        "english_environment": c.english_environment,
        "linkedin_page": c.linkedin_page,
        "speculative_application": c.speculative_application,
        "talent_community": c.talent_community,
        "recruitment_email": c.recruitment_email,
        "source_urls": c.source_urls,
        "last_verification_date": c.last_verification_date,
        "verification_tier": c.verification_tier,
        "duplicate_status": c.duplicate_status,
        "is_recently_funded": c.is_recently_funded,
        "yc_cohort": c.yc_cohort,
        "is_following": is_following,
        "aliases": [{"alias_name": a.alias_name, "match_method": a.match_method} for a in c.aliases],
        "sources": [{"source_sheet": s.source_sheet, "source_url": s.source_url, "verified_at": s.verified_at} for s in c.sources],
        "funding_rounds": [{"stage": f.stage, "amount_reported": f.amount_reported, "date_checked": f.date_checked, "caveat": f.caveat} for f in c.funding_rounds],
        "opportunities": [{"id": o.id, "title": o.title, "work_mode": o.work_mode, "is_verified_open": o.is_verified_open, "evidence_status": o.evidence_status} for o in c.opportunities],
        "contacts": [{"id": ct.id, "contact_name": ct.contact_name, "designation": ct.designation, "public_email": ct.public_email, "recruitment_email": ct.recruitment_email} for ct in c.contacts],
    }


@app.post("/api/companies/{company_id}/follow")
def follow_company(company_id: int, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    c = db.query(Company).filter(Company.id == company_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Company not found")
    uid = user.id if user else None
    existing = db.query(CompanyFollow).filter(CompanyFollow.user_id == uid, CompanyFollow.company_id == company_id).first()
    if not existing:
        db.add(CompanyFollow(user_id=uid, company_id=company_id))
        db.add(Notification(user_id=uid, title=f"Followed {c.name}", body=f"Monitoring {c.name} ({c.country}) for verified openings and evidence updates.", category="company_follow", link=f"/companies/{c.id}"))
        db.commit()
    return {"following": True, "company_id": company_id}


@app.delete("/api/companies/{company_id}/follow")
def unfollow_company(company_id: int, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    uid = user.id if user else None
    db.query(CompanyFollow).filter(CompanyFollow.user_id == uid, CompanyFollow.company_id == company_id).delete()
    db.commit()
    return {"following": False, "company_id": company_id}


@app.get("/api/opportunities")
def list_ranked_opportunities(
    q: str = "",
    country: str = "",
    work_mode: str = "",
    source_sheet: str = "",
    verified_only: bool = False,
    eligibility: str = "",
    limit: int = Query(default=50, ge=1, le=300),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, user)
    query = db.query(Opportunity)

    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Opportunity.title.ilike(like),
                Opportunity.company_name.ilike(like),
                Opportunity.domain.ilike(like),
                Opportunity.required_skills.ilike(like),
                Opportunity.why_apply_caveat.ilike(like),
            )
        )
    if country.strip():
        query = query.filter(Opportunity.country.ilike(f"%{country.strip()}%"))
    if work_mode.strip():
        query = query.filter(Opportunity.work_mode.ilike(f"%{work_mode.strip()}%"))
    if source_sheet.strip():
        query = query.filter(Opportunity.source_sheet.ilike(f"%{source_sheet.strip()}%"))
    if verified_only:
        query = query.filter(Opportunity.is_verified_open.is_(True))

    opps = query.all()
    ranked = rank_opportunities(profile, opps)

    if eligibility.strip():
        ranked = [r for r in ranked if r.eligibility_status == eligibility.strip().lower()]

    sheet_counts = [
        {"sheet": r[0], "count": r[1]}
        for r in db.query(Opportunity.source_sheet, func.count(Opportunity.id))
        .group_by(Opportunity.source_sheet)
        .order_by(func.count(Opportunity.id).desc())
        .all()
    ]

    return {
        "total": len(ranked),
        "profile_summary": {
            "full_name": profile.full_name,
            "career_level": profile.career_level,
            "preferred_domain": profile.preferred_domain,
            "country_of_residence": profile.country_of_residence,
            "work_preference": profile.work_preference,
        },
        "sheet_counts": sheet_counts,
        "items": [r.model_dump() for r in ranked[:limit]],
    }


@app.get("/api/opportunities/saved/list")
def list_saved_opportunities(user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    uid = user.id if user else None
    saved = db.query(SavedOpportunity).filter(SavedOpportunity.user_id == uid).all()
    oids = [s.opportunity_id for s in saved]
    if not oids:
        return {"ids": [], "items": []}
    opps = db.query(Opportunity).filter(Opportunity.id.in_(oids)).all()
    profile = _get_or_create_profile(db, user)
    ranked = rank_opportunities(profile, opps)
    return {"ids": oids, "items": [r.model_dump() for r in ranked]}


@app.get("/api/opportunities/{opp_id}")
def get_opportunity_detail(opp_id: int, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    opp = db.query(Opportunity).filter(Opportunity.id == opp_id).first()
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    profile = _get_or_create_profile(db, user)
    ranked = rank_opportunities(profile, [opp])[0].model_dump()
    uid = user.id if user else None
    is_saved = db.query(SavedOpportunity).filter(SavedOpportunity.user_id == uid, SavedOpportunity.opportunity_id == opp_id).first() is not None
    ranked["is_saved"] = is_saved
    ranked["company_id"] = opp.company_id
    ranked["posting_date"] = opp.posting_date
    ranked["start_date"] = opp.start_date
    ranked["experience_requirement"] = opp.experience_requirement
    ranked["language"] = opp.language
    ranked["priority"] = opp.priority
    return ranked


@app.post("/api/opportunities/{opp_id}/save")
def save_opportunity(opp_id: int, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    opp = db.query(Opportunity).filter(Opportunity.id == opp_id).first()
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found")
    uid = user.id if user else None
    if not db.query(SavedOpportunity).filter(SavedOpportunity.user_id == uid, SavedOpportunity.opportunity_id == opp_id).first():
        db.add(SavedOpportunity(user_id=uid, opportunity_id=opp_id))
        db.commit()
    return {"saved": True, "opportunity_id": opp_id}


@app.delete("/api/opportunities/{opp_id}/save")
def unsave_opportunity(opp_id: int, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    uid = user.id if user else None
    db.query(SavedOpportunity).filter(SavedOpportunity.user_id == uid, SavedOpportunity.opportunity_id == opp_id).delete()
    db.commit()
    return {"saved": False, "opportunity_id": opp_id}


@app.get("/api/profile", response_model=CandidateProfileOut)
def get_profile(user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    return _get_or_create_profile(db, user)


@app.put("/api/profile", response_model=CandidateProfileOut)
def update_profile(
    payload: CandidateProfileIn,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, user)
    for field, value in payload.model_dump().items():
        setattr(profile, field, value)
    profile.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(profile)
    return profile


def _extract_resume_bytes(raw: bytes, ext: str) -> str:
    if ext in {".txt", ".md"}:
        return raw.decode("utf-8", errors="ignore")
    if ext == ".docx":
        try:
            import io
            import xml.etree.ElementTree as ET
            import zipfile

            with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                if "word/document.xml" in zf.namelist():
                    root = ET.fromstring(zf.read("word/document.xml"))
                    return " ".join(t.text for t in root.iter() if t.text).strip()
        except Exception:
            return ""
    if ext == ".pdf":
        try:
            import io
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(raw))
            return "\n".join(page.extract_text() or "" for page in reader.pages).strip()
        except Exception:
            # Fallback basic ASCII/UTF-8 text extraction if pypdf isn't installed locally
            import re

            chunks = re.findall(rb"[A-Za-z0-9,.;:/+\-#() ]{5,}", raw)
            return " ".join(c.decode("utf-8", errors="ignore") for c in chunks[:500]).strip()
    return ""


@app.post("/api/resumes/upload")
async def upload_resume(
    file: UploadFile = File(...),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    filename = (file.filename or "resume.txt").strip()
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in {".txt", ".md", ".pdf", ".docx"}:
        raise HTTPException(status_code=400, detail="Allowed résumé formats: .txt, .md, .pdf, .docx")
    raw = await file.read()
    if len(raw) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File exceeds 5 MB security limit.")
    sha = hashlib.sha256(raw).hexdigest()
    owner_tag = f"user_{user.id}" if user else "guest"
    safe_name = f"{owner_tag}_{sha[:12]}{ext}"
    dest = UPLOAD_DIR / safe_name
    dest.write_bytes(raw)

    extracted = _extract_resume_bytes(raw, ext)

    resume = Resume(
        user_id=user.id if user else None,
        filename=filename,
        storage_path=str(dest),
        sha256_hash=sha,
        extracted_text=extracted,
    )
    db.add(resume)
    if extracted:
        profile = _get_or_create_profile(db, user)
        profile.resume_text = extracted
    db.commit()
    db.refresh(resume)
    record_audit(
        db,
        action="resume_uploaded",
        user_id=user.id if user else None,
        resource="resumes",
        details=f"sha256={sha};mode={owner_tag}",
    )
    return {
        "id": resume.id,
        "filename": resume.filename,
        "sha256_hash": sha,
        "text_extracted": bool(extracted),
        "extracted_text": extracted,
        "saved_to_account": user is not None,
    }


@app.post("/api/resume/analyze")
def resume_analyze_endpoint(payload: ResumeAnalyzeRequest, db: Session = Depends(get_db)):
    return analyze_resume(
        resume_text=payload.resume_text,
        target_role=payload.target_role,
        job_description=payload.job_description,
        db=db,
    )


@app.post("/api/roadmap/optimize")
def roadmap_optimize_endpoint(
    payload: RoadmapOptimizeRequest,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    skills = payload.current_skills
    if not skills:
        profile = _get_or_create_profile(db, user)
        skills = [s.strip() for s in profile.skills_csv.split(",") if s.strip()]
    return optimize_learning_roadmap(
        target_role=payload.target_role,
        daily_hours=payload.daily_hours,
        weeks=payload.weeks,
        current_skills=skills,
        db=db,
    )


@app.get("/api/startups")
def list_startups(q: str = "", limit: int = Query(default=60, ge=1, le=200), db: Session = Depends(get_db)):
    query = db.query(OutreachLead)
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                OutreachLead.company_name.ilike(like),
                OutreachLead.technical_focus.ilike(like),
                OutreachLead.named_contacts.ilike(like),
                OutreachLead.country.ilike(like),
            )
        )
    items = query.order_by(OutreachLead.id.asc()).limit(limit).all()
    return {
        "total": query.count(),
        "items": [
            {
                "id": lead.id,
                "company_name": lead.company_name,
                "source_sheet": lead.source_sheet,
                "country": lead.country,
                "city": lead.city,
                "team_size": lead.team_size,
                "yc_cohort": lead.yc_cohort,
                "technical_focus": lead.technical_focus,
                "website": lead.website,
                "evidence_url": lead.evidence_url,
                "careers_page": lead.careers_page,
                "current_openings": lead.current_openings,
                "india_remote_eligibility": lead.india_remote_eligibility,
                "named_contacts": lead.named_contacts,
                "public_contact": lead.public_contact,
                "contact_caveat": lead.contact_caveat,
                "suggested_mini_project": lead.suggested_mini_project,
                "outreach_subject": lead.outreach_subject,
                "outreach_draft": lead.outreach_draft,
                "verification_level": lead.verification_level,
            }
            for lead in items
        ],
    }


@app.post("/api/startups/outreach")
def create_outreach_draft(payload: OutreachGenerateRequest, db: Session = Depends(get_db)):
    lead = db.query(OutreachLead).filter(OutreachLead.id == payload.lead_id).first() if payload.lead_id else None
    return generate_outreach(
        lead=lead,
        company_name=payload.company_name,
        recipient_name=payload.recipient_name,
        technical_focus=payload.technical_focus,
        suggested_project=payload.suggested_project,
        candidate_name=payload.candidate_name,
        candidate_background=payload.candidate_background,
        github_url=payload.github_url,
    )


@app.get("/api/contacts")
def list_contacts(category: str = "", q: str = "", db: Session = Depends(get_db)):
    query = db.query(Contact)
    if category.strip():
        query = query.filter(Contact.contact_category.ilike(f"%{category.strip()}%"))
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Contact.company_name.ilike(like),
                Contact.contact_name.ilike(like),
                Contact.designation.ilike(like),
            )
        )
    items = query.order_by(Contact.id.asc()).all()
    return {
        "total": len(items),
        "items": [
            {
                "id": c.id,
                "company_name": c.company_name,
                "contact_name": c.contact_name,
                "designation": c.designation,
                "contact_category": c.contact_category,
                "public_email": c.public_email,
                "recruitment_email": c.recruitment_email,
                "linkedin_url": c.linkedin_url,
                "official_contact_page": c.official_contact_page,
                "github_url": c.github_url,
                "source_url": c.source_url,
                "verification_date": c.verification_date,
                "approach_notes": c.approach_notes,
                "suggested_outreach": c.suggested_outreach,
            }
            for c in items
        ],
    }


@app.get("/api/portals")
def list_country_portals(country: str = "", db: Session = Depends(get_db)):
    query = db.query(CountryPortal)
    if country.strip():
        query = query.filter(CountryPortal.country.ilike(f"%{country.strip()}%"))
    items = query.order_by(CountryPortal.country.asc(), CountryPortal.id.asc()).all()
    return {
        "total": len(items),
        "items": [
            {
                "id": p.id,
                "country": p.country,
                "resource_name": p.resource_name,
                "portal_type": p.portal_type,
                "url": p.url,
                "language": p.language,
                "use_case": p.use_case,
                "evidence": p.evidence,
            }
            for p in items
        ],
    }


@app.get("/api/verification")
def list_verification_logs(q: str = "", limit: int = Query(default=100, ge=1, le=300), db: Session = Depends(get_db)):
    query = db.query(VerificationLog)
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                VerificationLog.subject.ilike(like),
                VerificationLog.country.ilike(like),
                VerificationLog.evidence_result.ilike(like),
            )
        )
    total = query.count()
    items = query.order_by(VerificationLog.id.asc()).limit(limit).all()
    return {
        "total": total,
        "items": [
            {
                "id": v.id,
                "subject": v.subject,
                "country": v.country,
                "evidence_result": v.evidence_result,
                "source_url": v.source_url,
                "direct_application_url": v.direct_application_url,
                "verification_date": v.verification_date,
                "next_step": v.next_step,
            }
            for v in items
        ],
    }


@app.get("/api/notifications")
def list_notifications(user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    uid = user.id if user else None
    items = db.query(Notification).filter(Notification.user_id == uid).order_by(Notification.id.desc()).limit(50).all()
    unread = sum(1 for n in items if not n.is_read)
    return {
        "unread_count": unread,
        "items": [
            {
                "id": n.id,
                "title": n.title,
                "body": n.body,
                "category": n.category,
                "link": n.link,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in items
        ],
    }


@app.post("/api/notifications/{notif_id}/read")
def mark_notification_read(notif_id: int, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    uid = user.id if user else None
    n = db.query(Notification).filter(Notification.id == notif_id, Notification.user_id == uid).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    db.commit()
    return {"id": n.id, "is_read": True}


@app.post("/api/notifications/generate-alerts")
def generate_alerts(user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    uid = user.id if user else None
    created = 0
    follows = db.query(CompanyFollow).filter(CompanyFollow.user_id == uid).all()
    for f in follows:
        comp = db.query(Company).filter(Company.id == f.company_id).first()
        if not comp:
            continue
        open_count = sum(1 for o in comp.opportunities if o.is_verified_open)
        if open_count > 0:
            title = f"{comp.name}: {open_count} verified role(s)"
            if not db.query(Notification).filter(Notification.user_id == uid, Notification.title == title).first():
                db.add(Notification(user_id=uid, title=title, body=f"Followed company {comp.name} has {open_count} verified opportunity listing(s).", category="vacancy_alert", link=f"/companies/{comp.id}"))
                created += 1

    # Highlight upcoming deadline alerts from tracked applications
    apps = db.query(ApplicationRecord).filter(or_(ApplicationRecord.user_id == uid, ApplicationRecord.user_id.is_(None))).all()
    for a in apps:
        if a.deadline and "2027" in a.deadline and a.stage in ("Discovered", "Saved", "Preparing application"):
            title = f"Deadline reminder: {a.company_name} — {a.role_title}"
            if not db.query(Notification).filter(Notification.user_id == uid, Notification.title == title).first():
                db.add(Notification(user_id=uid, title=title, body=f"Deadline window: {a.deadline}. Current stage: {a.stage}.", category="deadline_reminder", link="/tracker"))
                created += 1
    db.commit()
    return {"alerts_created": created}


@app.get("/api/applications/analytics")
def application_analytics(user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    query = db.query(ApplicationRecord)
    if user:
        query = query.filter(or_(ApplicationRecord.user_id == user.id, ApplicationRecord.user_id.is_(None)))
    else:
        query = query.filter(ApplicationRecord.user_id.is_(None))
    apps = query.all()
    stage_counts = {stage: 0 for stage in KANBAN_STAGES}
    for a in apps:
        stage_counts[a.stage] = stage_counts.get(a.stage, 0) + 1

    submitted = sum(1 for a in apps if a.stage not in ("Discovered", "Saved", "Preparing application"))
    responses = sum(1 for a in apps if a.response_received.lower() == "yes" or a.stage in ("Response Received", "Interview", "Offer", "Rejected"))
    interviews = sum(1 for a in apps if a.stage in ("Interview", "Offer"))
    offers = sum(1 for a in apps if a.stage == "Offer")

    return {
        "total_tracked": len(apps),
        "submitted_count": submitted,
        "response_rate_pct": round((responses / submitted * 100.0), 1) if submitted else 0.0,
        "interview_rate_pct": round((interviews / submitted * 100.0), 1) if submitted else 0.0,
        "offers_count": offers,
        "stage_counts": stage_counts,
        "stages": KANBAN_STAGES,
    }


@app.get("/api/applications")
def list_applications(user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    query = db.query(ApplicationRecord)
    if user:
        query = query.filter(or_(ApplicationRecord.user_id == user.id, ApplicationRecord.user_id.is_(None)))
    else:
        query = query.filter(ApplicationRecord.user_id.is_(None))
    items = query.order_by(ApplicationRecord.id.desc()).all()
    return {
        "total": len(items),
        "items": [
            {
                "id": a.id,
                "opportunity_id": a.opportunity_id,
                "company_name": a.company_name,
                "role_title": a.role_title,
                "application_link": a.application_link,
                "deadline": a.deadline,
                "application_date": a.application_date,
                "recruiter_contacted": a.recruiter_contacted,
                "email_sent": a.email_sent,
                "follow_up_date": a.follow_up_date,
                "response_received": a.response_received,
                "interview_status": a.interview_status,
                "rejection_status": a.rejection_status,
                "offer_status": a.offer_status,
                "notes": a.notes,
                "stage": a.stage,
            }
            for a in items
        ],
    }


@app.post("/api/applications")
def create_application(
    payload: ApplicationCreate,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    uid = user.id if user else None
    dup = (
        db.query(ApplicationRecord)
        .filter(
            ApplicationRecord.user_id == uid,
            func.lower(ApplicationRecord.company_name) == payload.company_name.strip().lower(),
            func.lower(ApplicationRecord.role_title) == payload.role_title.strip().lower(),
        )
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail="Application already tracked for this role.")

    record = ApplicationRecord(
        user_id=uid,
        opportunity_id=payload.opportunity_id,
        company_name=payload.company_name,
        role_title=payload.role_title,
        application_link=payload.application_link,
        deadline=payload.deadline,
        stage=payload.stage,
        notes=payload.notes,
    )
    db.add(record)
    db.flush()
    db.add(ApplicationEvent(application_id=record.id, event_type="created", details=f"Stage: {record.stage}"))
    db.commit()
    db.refresh(record)
    return {"id": record.id, "company_name": record.company_name, "role_title": record.role_title, "stage": record.stage}


@app.patch("/api/applications/{app_id}")
def update_application(
    app_id: int,
    payload: ApplicationUpdate,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    record = db.query(ApplicationRecord).filter(ApplicationRecord.id == app_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Application record not found")
    if user and record.user_id not in (None, user.id):
        raise HTTPException(status_code=403, detail="Not permitted to modify this application.")
    for field, val in payload.model_dump(exclude_none=True).items():
        setattr(record, field, val)
    record.updated_at = datetime.now(UTC)
    db.add(ApplicationEvent(application_id=record.id, event_type="updated", details=f"Stage: {record.stage}"))
    db.commit()
    db.refresh(record)
    return {"id": record.id, "stage": record.stage, "interview_status": record.interview_status}


@app.delete("/api/applications/{app_id}")
def delete_application(
    app_id: int,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    record = db.query(ApplicationRecord).filter(ApplicationRecord.id == app_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Application record not found")
    if user and record.user_id not in (None, user.id):
        raise HTTPException(status_code=403, detail="Not permitted to delete this application.")
    db.delete(record)
    db.commit()
    return {"deleted": app_id}


@app.post("/api/interview/session")
def start_interview_session(payload: InterviewSessionRequest, db: Session = Depends(get_db)):
    return get_interview_questions(domain=payload.domain, company_name=payload.company_name, db=db)


@app.post("/api/interview/evaluate")
def evaluate_interview_answer(payload: InterviewEvaluateRequest):
    return evaluate_answer(
        question=payload.question,
        answer=payload.answer,
        expected_concepts=payload.expected_concepts,
    )
