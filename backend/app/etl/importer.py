from __future__ import annotations

import csv
import io
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import openpyxl
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import EXCEL_PATH
from ..models import (
    ApplicationEvent,
    ApplicationRecord,
    CandidateProfile,
    Company,
    CompanyAlias,
    CompanySource,
    ConsentRecord,
    Contact,
    ContactSource,
    Country,
    CountryPortal,
    CoverageMetric,
    FundingRound,
    Industry,
    IngestionRun,
    JobEligibility,
    JobLocation,
    JobSkill,
    JobVerification,
    Opportunity,
    OutreachLead,
    Skill,
    User,
    VerificationLog,
)
from ..services.auth import hash_password
from ..services.matching import extract_skills


def _clean(val: Any, default: str = "") -> str:
    if val is None:
        return default
    text = str(val).strip()
    if text.startswith("="):
        return default
    return text


def _normalize_name(name: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()
    for suffix in (" inc", " ltd", " llc", " gmbh", " corp", " ai", " labs"):
        if cleaned.endswith(suffix) and len(cleaned) > len(suffix) + 2:
            cleaned = cleaned[: -len(suffix)].strip()
    return cleaned


def _extract_domain(url_text: str) -> str:
    for part in re.split(r"[\s,;]+", url_text or ""):
        if part.startswith("http"):
            host = (urlparse(part).hostname or "").lower()
            if host.startswith("www."):
                host = host[4:]
            if host and not any(ats in host for ats in ("greenhouse.io", "lever.co", "ashbyhq.com", "linkedin.com", "ycombinator.com")):
                return host
    return ""


def _jaccard_tokens(a: str, b: str) -> float:
    sa = set(a.split())
    sb = set(b.split())
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def _to_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    if not s or s.startswith("="):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _compute_confidence(evidence_status: str, direct_url: str, source_sheet: str) -> tuple[bool, float, str]:
    ev = evidence_status.lower()
    has_direct = direct_url.startswith("http")
    if any(k in ev for k in ("official application endpoint reached", "official form visible", "official portal")):
        return True, (92.0 if has_direct else 80.0), "Verified active"
    if "official job board" in ev or (
        has_direct
        and source_sheet
        in {
            "Active Internships",
            "Entry-Level Jobs",
            "Remote Worldwide Opportunities",
            "Visa-Sponsored Opportunities",
            "Research Internships",
            "Top 100 High-Priority Opps",
            "Batch 4 India Remote Screen",
        }
    ):
        return True, 85.0, "Verified active"
    if source_sheet == "Pending and Future Leads":
        return False, (72.0 if has_direct else 55.0), "Upcoming"
    if source_sheet == "Open Speculative Applications":
        return False, 72.0, "Speculative outreach"
    if source_sheet == "Hidden Job Market":
        return False, 42.0, "Requires manual review"
    if source_sheet == "Recently Funded Startups":
        return False, 50.0, "Requires manual review"
    return False, (60.0 if has_direct else 38.0), "Eligibility unclear"


def _infer_stage(row: dict[str, Any]) -> str:
    if _clean(row.get("Offer status")).lower() == "yes":
        return "Offer"
    if _clean(row.get("Rejection status")).lower() == "yes":
        return "Rejected"
    interview = _clean(row.get("Interview status")).lower()
    if interview and interview not in ("no", "not started", "none"):
        return "Interview"
    if _clean(row.get("Response received")).lower() == "yes":
        return "Response Received"
    if _clean(row.get("Application date")):
        return "Applied"
    if _clean(row.get("Email sent")).lower() == "yes" or _clean(row.get("Recruiter contacted")).lower() == "yes":
        return "Outreach Sent"
    return "Discovered"


def _sheet_rows(wb: openpyxl.Workbook, name: str) -> list[dict[str, Any]]:
    if name not in wb.sheetnames:
        return []
    ws = wb[name]
    raw = list(ws.iter_rows(values_only=True))
    if not raw:
        return []
    headers = [str(h).strip() if h is not None else f"_col_{idx}" for idx, h in enumerate(raw[0])]
    rows: list[dict[str, Any]] = []
    for r in raw[1:]:
        if not any(v is not None and str(v).strip() != "" for v in r):
            continue
        item = {headers[i]: r[i] if i < len(r) else None for i in range(len(headers))}
        rows.append(item)
    return rows


def import_workbook(db: Session, excel_path: Path | None = None, force: bool = False) -> dict[str, int]:
    existing_companies = db.query(func.count(Company.id)).scalar() or 0
    if existing_companies > 0 and not force:
        return {"skipped": 1, "companies": existing_companies}

    path = excel_path or EXCEL_PATH
    if not path.exists():
        raise FileNotFoundError(f"Workbook not found at {path}")

    if force:
        for model in (
            ApplicationEvent,
            ApplicationRecord,
            JobVerification,
            JobEligibility,
            JobLocation,
            JobSkill,
            VerificationLog,
            CoverageMetric,
            CountryPortal,
            OutreachLead,
            ContactSource,
            Contact,
            Opportunity,
            FundingRound,
            CompanySource,
            CompanyAlias,
            Company,
        ):
            db.query(model).delete()
        db.commit()

    run = IngestionRun(source_name=path.name, source_format="xlsx", status="running")
    db.add(run)
    db.flush()

    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)

    country_cache: dict[str, Country] = {c.name: c for c in db.query(Country).all()}
    industry_cache: dict[str, Industry] = {i.name: i for i in db.query(Industry).all()}
    skill_cache: dict[str, Skill] = {s.name: s for s in db.query(Skill).all()}

    def get_country(name: str) -> Country | None:
        clean_c = name.strip()
        if not clean_c or clean_c.lower() == "unverified":
            return None
        if clean_c not in country_cache:
            obj = Country(name=clean_c)
            db.add(obj)
            db.flush()
            country_cache[clean_c] = obj
        return country_cache[clean_c]

    def get_industry(name: str) -> Industry | None:
        clean_i = name.strip()
        if not clean_i or clean_i.lower() == "unverified":
            return None
        if clean_i not in industry_cache:
            obj = Industry(name=clean_i)
            db.add(obj)
            db.flush()
            industry_cache[clean_i] = obj
        return industry_cache[clean_i]

    def get_skill(name: str) -> Skill:
        clean_s = name.strip().lower()
        if clean_s not in skill_cache:
            obj = Skill(name=clean_s)
            db.add(obj)
            db.flush()
            skill_cache[clean_s] = obj
        return skill_cache[clean_s]

    # 1. Master Company Database (1,390 leads + canonical keys, domains, aliases & provenance)
    company_by_norm: dict[str, Company] = {}
    seen_norms: set[str] = set()
    companies_added = 0
    for row in _sheet_rows(wb, "Master Company Database"):
        name = _clean(row.get("Company name"))
        if not name:
            continue
        norm = _normalize_name(name)
        dup_val = _clean(row.get("Duplicate check"))
        if not dup_val:
            dup_val = "Duplicate" if norm in seen_norms else "Unique"

        # Fuzzy entity match check against existing normalized names if not exact match
        fuzzy_match_note = ""
        if norm not in seen_norms and len(norm.split()) >= 2:
            for prev_norm in seen_norms:
                if _jaccard_tokens(norm, prev_norm) >= 0.85:
                    fuzzy_match_note = f"Near-duplicate of {prev_norm}"
                    break
        seen_norms.add(norm)

        country_name = _clean(row.get("Country"), "Unverified")
        industry_name = _clean(row.get("Industry"), "Unverified")
        website = _clean(row.get("Official website"), "Unverified")
        careers = _clean(row.get("Careers / programme page"), "Unverified")
        source_urls = _clean(row.get("Source URLs"))
        domain = _extract_domain(f"{website} {careers} {source_urls}")
        canonical_key = domain or f"{norm}::{country_name.lower()}"

        c_obj = get_country(country_name)
        i_obj = get_industry(industry_name)

        c = Company(
            canonical_key=canonical_key,
            name=name,
            normalized_name=norm,
            domain=domain,
            country_id=c_obj.id if c_obj else None,
            industry_id=i_obj.id if i_obj else None,
            country=country_name,
            hq_city=_clean(row.get("HQ city"), "Unverified"),
            official_website=website,
            careers_page=careers,
            industry=industry_name,
            description=_clean(row.get("Company description / current status")),
            founding_year=_clean(row.get("Founding year"), "Unverified"),
            company_size=_clean(row.get("Company size"), "Unverified"),
            company_type=_clean(row.get("Company type"), "Unverified"),
            funding_stage=_clean(row.get("Funding stage"), "Unverified"),
            latest_funding_notes=_clean(row.get("Latest reported funding / basis"), "Unverified"),
            relevant_departments=_clean(row.get("Relevant departments")),
            internship_availability=_clean(row.get("Internship availability"), "Unverified"),
            entry_level_availability=_clean(row.get("Entry-level availability"), "Unverified"),
            remote_availability=_clean(row.get("Remote availability"), "Unverified"),
            international_eligibility=_clean(row.get("International eligibility"), "Unverified"),
            visa_sponsorship=_clean(row.get("Visa sponsorship / support"), "Unverified"),
            english_environment=_clean(row.get("English-language environment"), "Unverified"),
            linkedin_page=_clean(row.get("LinkedIn company page"), "Unverified"),
            speculative_application=_clean(row.get("Speculative application"), "Unverified"),
            talent_community=_clean(row.get("Talent community"), "Unverified"),
            recruitment_email=_clean(row.get("Recruitment email"), "Unverified"),
            source_urls=source_urls,
            last_verification_date=_clean(row.get("Last verification date")),
            verification_tier=_clean(row.get("Verification tier"), "Unverified"),
            duplicate_status=fuzzy_match_note or dup_val,
        )
        db.add(c)
        db.flush()

        db.add(
            CompanyAlias(
                company_id=c.id,
                alias_name=name,
                normalized_alias=norm,
                match_method="canonical",
                confidence=1.0,
            )
        )
        if source_urls:
            db.add(
                CompanySource(
                    company_id=c.id,
                    ingestion_run_id=run.id,
                    source_sheet="Master Company Database",
                    source_url=source_urls,
                    verified_at=_clean(row.get("Last verification date")),
                )
            )
        company_by_norm.setdefault(norm, c)
        companies_added += 1

    def link_company(name: str) -> int | None:
        comp = company_by_norm.get(_normalize_name(name))
        return comp.id if comp else None

    # 2. Opportunities with JobLocation, JobEligibility, JobVerification, JobSkill
    opp_seen_keys: dict[str, Opportunity] = {}
    opportunities_added = 0

    def register_opportunity(opp: Opportunity, status_label: str, source_url: str) -> None:
        nonlocal opportunities_added
        db.add(opp)
        db.flush()
        db.add(
            JobLocation(
                job_id=opp.id,
                country=opp.country,
                city=opp.city,
                work_mode=opp.work_mode,
            )
        )
        db.add(
            JobEligibility(
                job_id=opp.id,
                international_eligibility=opp.international_eligibility,
                visa_relocation=opp.visa_relocation,
                apply_from_india=opp.apply_from_india,
                before_graduation=opp.before_graduation,
            )
        )
        db.add(
            JobVerification(
                job_id=opp.id,
                status_label=status_label,
                evidence_status=opp.evidence_status,
                confidence=opp.verification_confidence,
                source_url=source_url,
                verified_at=opp.checked_date,
            )
        )
        for sk in sorted(extract_skills(f"{opp.required_skills} {opp.domain} {opp.title}")):
            sk_obj = get_skill(sk)
            db.add(JobSkill(job_id=opp.id, skill_id=sk_obj.id, requirement_type="required"))
        opp_seen_keys[opp.dedupe_key] = opp
        opportunities_added += 1

    standard_sheets = [
        "Active Internships",
        "Entry-Level Jobs",
        "Remote Worldwide Opportunities",
        "Visa-Sponsored Opportunities",
        "Research Internships",
        "Top 100 High-Priority Opps",
    ]
    for sheet in standard_sheets:
        for row in _sheet_rows(wb, sheet):
            comp_name = _clean(row.get("Company"))
            title = _clean(row.get("Exact title"))
            if not comp_name or not title:
                continue
            dedupe_key = f"{_normalize_name(comp_name)}::{_normalize_name(title)}"
            if dedupe_key in opp_seen_keys:
                existing = opp_seen_keys[dedupe_key]
                if sheet not in existing.source_sheet:
                    existing.source_sheet = f"{existing.source_sheet}, {sheet}"
                continue
            direct_url = _clean(row.get("Direct application URL"))
            ev_status = _clean(row.get("Evidence status"), "Unverified")
            is_open, conf, status_label = _compute_confidence(ev_status, direct_url, sheet)
            score_components = [
                _to_float(row.get("Domain /25")),
                _to_float(row.get("International /20")),
                _to_float(row.get("Student /20")),
                _to_float(row.get("Mobility /15")),
                _to_float(row.get("Direct /10")),
                _to_float(row.get("Contact /5")),
                _to_float(row.get("Recent /5")),
            ]
            excel_score = _to_float(row.get("Score /100"))
            if excel_score is None and any(x is not None for x in score_components):
                excel_score = sum(x or 0.0 for x in score_components)
            opp = Opportunity(
                company_id=link_company(comp_name),
                company_name=comp_name,
                country=_clean(row.get("Country"), "Unverified"),
                city=_clean(row.get("City"), "Unverified"),
                title=title,
                domain=_clean(row.get("Domain"), "General Tech"),
                opportunity_type=_clean(row.get("Type"), "Opportunity"),
                source_sheet=sheet,
                direct_apply_url=direct_url,
                official_description_url=_clean(row.get("Official description URL")),
                posting_date=_clean(row.get("Posting date"), "Not publicly available"),
                deadline=_clean(row.get("Deadline"), "Not publicly available"),
                duration=_clean(row.get("Duration"), "Unverified"),
                start_date=_clean(row.get("Start date"), "Unverified"),
                pay_stipend=_clean(row.get("Pay / stipend"), "Not disclosed"),
                required_skills=_clean(row.get("Required technical skills")),
                preferred_skills=_clean(row.get("Preferred skills")),
                education_requirement=_clean(row.get("Education"), "Unverified"),
                experience_requirement=_clean(row.get("Experience"), "Unverified"),
                language=_clean(row.get("Language"), "English"),
                work_mode=_clean(row.get("Work mode"), "Unverified"),
                international_eligibility=_clean(row.get("International eligibility"), "Unverified"),
                visa_relocation=_clean(row.get("Visa / relocation"), "Unverified"),
                apply_from_india=_clean(row.get("Apply from India?"), "Unverified"),
                before_graduation=_clean(row.get("Before graduation?"), "Unverified"),
                checked_date=_clean(row.get("Checked date")),
                excel_score=excel_score,
                priority=_clean(row.get("Priority"), "Unclassified"),
                why_apply_caveat=_clean(row.get("Why apply / caveat")),
                evidence_status=ev_status,
                is_verified_open=is_open,
                verification_confidence=conf,
                dedupe_key=dedupe_key,
            )
            register_opportunity(opp, status_label, direct_url or opp.official_description_url)

    for row in _sheet_rows(wb, "Batch 4 India Remote Screen"):
        comp_name = _clean(row.get("Company"))
        title = _clean(row.get("Exact role"))
        if not comp_name or not title:
            continue
        dedupe_key = f"{_normalize_name(comp_name)}::{_normalize_name(title)}"
        if dedupe_key in opp_seen_keys:
            continue
        direct_url = _clean(row.get("Application / listing URL"))
        status = _clean(row.get("Status"), "Screened")
        is_open, conf, status_label = _compute_confidence(status, direct_url, "Batch 4 India Remote Screen")
        opp = Opportunity(
            company_id=link_company(comp_name),
            company_name=comp_name,
            country=_clean(row.get("Country / HQ status"), "Unverified"),
            city="Remote",
            title=title,
            domain=_clean(row.get("Domain"), "Tech / Product"),
            opportunity_type="Remote Internship",
            source_sheet="Batch 4 India Remote Screen",
            direct_apply_url=direct_url,
            official_description_url=direct_url,
            deadline=_clean(row.get("Deadline"), "Not disclosed"),
            duration=_clean(row.get("Requirements and duration"), "Unverified"),
            pay_stipend=_clean(row.get("Stipend"), "Not disclosed"),
            required_skills=_clean(row.get("Requirements and duration")),
            work_mode="Remote",
            international_eligibility=_clean(row.get("India eligibility evidence"), "Unverified"),
            apply_from_india=_clean(row.get("India eligibility evidence"), "Unverified"),
            checked_date=_clean(row.get("Research date")),
            priority="High priority" if is_open else "Worth exploring",
            why_apply_caveat=_clean(row.get("Verification notes")),
            evidence_status=status,
            is_verified_open=is_open,
            verification_confidence=conf,
            dedupe_key=dedupe_key,
        )
        register_opportunity(opp, status_label, direct_url)

    for row in _sheet_rows(wb, "Batch 3 Role Evidence"):
        comp_name = _clean(row.get("Company"))
        title = _clean(row.get("Role"))
        if not comp_name or not title:
            continue
        dedupe_key = f"{_normalize_name(comp_name)}::{_normalize_name(title)}"
        if dedupe_key in opp_seen_keys:
            continue
        app_url = _clean(row.get("Application"))
        status = _clean(row.get("Status / window"), "Role evidence")
        is_open, conf, status_label = _compute_confidence(status, app_url, "Batch 3 Role Evidence")
        opp = Opportunity(
            company_id=link_company(comp_name),
            company_name=comp_name,
            country=_clean(row.get("Country / geography"), "Unverified"),
            title=title,
            domain="Engineering / AI",
            opportunity_type="Role Evidence Lead",
            source_sheet="Batch 3 Role Evidence",
            direct_apply_url=app_url,
            official_description_url=_clean(row.get("Source")),
            work_mode="Remote" if "remote" in _clean(row.get("Country / geography")).lower() else "Unverified",
            international_eligibility=_clean(row.get("Eligibility and caveat"), "Unverified"),
            why_apply_caveat=_clean(row.get("Eligibility and caveat")),
            evidence_status=status,
            is_verified_open=is_open,
            verification_confidence=conf,
            dedupe_key=dedupe_key,
        )
        register_opportunity(opp, status_label, app_url or opp.official_description_url)

    for row in _sheet_rows(wb, "Pending and Future Leads"):
        comp_name = _clean(row.get("Company"))
        title = _clean(row.get("Role / programme"))
        if not comp_name or not title:
            continue
        dedupe_key = f"{_normalize_name(comp_name)}::{_normalize_name(title)}"
        if dedupe_key in opp_seen_keys:
            continue
        opp = Opportunity(
            company_id=link_company(comp_name),
            company_name=comp_name,
            country=_clean(row.get("Country"), "Unverified"),
            title=title,
            domain="Research / Fellowship / Tech",
            opportunity_type="Pending / Future Lead",
            source_sheet="Pending and Future Leads",
            direct_apply_url=_clean(row.get("Application URL")),
            official_description_url=_clean(row.get("Official source URL")),
            deadline=_clean(row.get("Status / window"), "Upcoming"),
            why_apply_caveat=_clean(row.get("Eligibility / caveat")),
            evidence_status=_clean(row.get("Status / window"), "Pending"),
            is_verified_open=False,
            verification_confidence=65.0,
            dedupe_key=dedupe_key,
        )
        register_opportunity(opp, "Upcoming", opp.official_description_url)

    for row in _sheet_rows(wb, "Open Speculative Applications"):
        comp_name = _clean(row.get("Company"))
        route = _clean(row.get("Route"))
        if not comp_name or not route:
            continue
        dedupe_key = f"{_normalize_name(comp_name)}::{_normalize_name(route)}"
        if dedupe_key in opp_seen_keys:
            continue
        opp = Opportunity(
            company_id=link_company(comp_name),
            company_name=comp_name,
            country=_clean(row.get("Country"), "Unverified"),
            title=route,
            domain="Research / Open Proposal",
            opportunity_type="Speculative Application",
            source_sheet="Open Speculative Applications",
            direct_apply_url=_clean(row.get("Official URL")),
            official_description_url=_clean(row.get("Official URL")),
            checked_date=_clean(row.get("Date")),
            why_apply_caveat=_clean(row.get("Instructions")),
            evidence_status="Official speculative route",
            is_verified_open=False,
            verification_confidence=72.0,
            dedupe_key=dedupe_key,
        )
        register_opportunity(opp, "Speculative outreach", opp.official_description_url)

    for row in _sheet_rows(wb, "Hidden Job Market"):
        comp_name = _clean(row.get("Company"))
        if not comp_name:
            continue
        domain = _clean(row.get("Domain"), "Tech")
        dedupe_key = f"{_normalize_name(comp_name)}::hidden::{_normalize_name(domain)}"
        if dedupe_key in opp_seen_keys:
            continue
        opp = Opportunity(
            company_id=link_company(comp_name),
            company_name=comp_name,
            country=_clean(row.get("Country"), "Unverified"),
            title=f"Hidden Opportunity Signal — {domain}",
            domain=domain,
            opportunity_type="Hidden Job Market Signal",
            source_sheet="Hidden Job Market",
            official_description_url=_clean(row.get("Source URL")),
            checked_date=_clean(row.get("Date")),
            why_apply_caveat=_clean(row.get("Reason / evidence")),
            evidence_status=_clean(row.get("Status"), "Potential / not counted as open"),
            is_verified_open=False,
            verification_confidence=42.0,
            dedupe_key=dedupe_key,
        )
        register_opportunity(opp, "Requires manual review", opp.official_description_url)

    for row in _sheet_rows(wb, "Recently Funded Startups"):
        comp_name = _clean(row.get("Company"))
        if not comp_name:
            continue
        comp_obj = company_by_norm.get(_normalize_name(comp_name))
        stage = _clean(row.get("Reported stage"), "Unverified")
        if comp_obj:
            comp_obj.is_recently_funded = True
            if stage != "Unverified" and comp_obj.funding_stage == "Unverified":
                comp_obj.funding_stage = stage
            db.add(
                FundingRound(
                    company_id=comp_obj.id,
                    stage=stage,
                    amount_reported=_clean(row.get("Funding reported")),
                    source_url=_clean(row.get("Source URL")),
                    date_checked=_clean(row.get("Date checked")),
                    caveat=_clean(row.get("Caveat")),
                )
            )
        domain = _clean(row.get("Domain"), "Startup")
        dedupe_key = f"{_normalize_name(comp_name)}::funded"
        if dedupe_key not in opp_seen_keys:
            opp = Opportunity(
                company_id=link_company(comp_name),
                company_name=comp_name,
                country=_clean(row.get("Country"), "Unverified"),
                title=f"Funded Growth Signal ({stage}) — {domain}",
                domain=domain,
                opportunity_type="Recently Funded Startup Signal",
                source_sheet="Recently Funded Startups",
                official_description_url=_clean(row.get("Source URL")),
                pay_stipend=_clean(row.get("Funding reported"), "Funding signal"),
                checked_date=_clean(row.get("Date checked")),
                why_apply_caveat=_clean(row.get("Caveat")),
                evidence_status="Funding signal; open roles unverified",
                is_verified_open=False,
                verification_confidence=50.0,
                dedupe_key=dedupe_key,
            )
            register_opportunity(opp, "Requires manual review", opp.official_description_url)

    # 3. Contacts + ContactSources
    contacts_added = 0
    for sheet, cat in (
        ("HR and Recruiter Contacts", "HR / Recruiter"),
        ("CEO CTO Founder Contacts", "CEO / CTO / Founder"),
    ):
        for row in _sheet_rows(wb, sheet):
            comp_name = _clean(row.get("Company"))
            if not comp_name:
                continue
            ct = Contact(
                company_id=link_company(comp_name),
                company_name=comp_name,
                contact_name=_clean(row.get("Contact name / team"), "Unverified"),
                designation=_clean(row.get("Designation"), "Unverified"),
                contact_category=cat,
                public_email=_clean(row.get("Public professional email"), "Unverified"),
                recruitment_email=_clean(row.get("Recruitment email"), "Unverified"),
                linkedin_url=_clean(row.get("LinkedIn"), "Unverified"),
                official_contact_page=_clean(row.get("Official contact / programme page"), "Unverified"),
                github_url=_clean(row.get("GitHub"), "Unverified"),
                source_url=_clean(row.get("Source URL")),
                verification_date=_clean(row.get("Verification date")),
                approach_notes=_clean(row.get("Approach")),
            )
            db.add(ct)
            db.flush()
            db.add(
                ContactSource(
                    contact_id=ct.id,
                    source_sheet=sheet,
                    source_url=ct.source_url,
                    verified_at=ct.verification_date,
                )
            )
            contacts_added += 1

    for row in _sheet_rows(wb, "Batch 4 Founder Evidence"):
        comp_name = _clean(row.get("Company"))
        if not comp_name:
            continue
        ct = Contact(
            company_id=link_company(comp_name),
            company_name=comp_name,
            contact_name=_clean(row.get("Person and role"), "Founder"),
            designation="Founder / Executive",
            contact_category="Batch 4 Founder",
            public_email=_clean(row.get("Public business email"), "Unverified"),
            official_contact_page=_clean(row.get("Website"), "Unverified"),
            source_url=_clean(row.get("Public profile / source")),
            verification_date=_clean(row.get("Research date")),
            approach_notes=_clean(row.get("Contact caveat")),
            suggested_outreach=_clean(row.get("Suggested outreach")),
        )
        db.add(ct)
        db.flush()
        db.add(
            ContactSource(
                contact_id=ct.id,
                source_sheet="Batch 4 Founder Evidence",
                source_url=ct.source_url,
                verified_at=ct.verification_date,
            )
        )
        contacts_added += 1

    # 4. Outreach Leads
    outreach_added = 0
    for row in _sheet_rows(wb, "Batch 4 Startup Outreach"):
        comp_name = _clean(row.get("Company"))
        if not comp_name:
            continue
        cohort = _clean(row.get("YC cohort (funding proxy)"))
        comp_obj = company_by_norm.get(_normalize_name(comp_name))
        if comp_obj and cohort:
            comp_obj.yc_cohort = cohort
            db.add(
                CompanySource(
                    company_id=comp_obj.id,
                    ingestion_run_id=run.id,
                    source_sheet="Batch 4 Startup Outreach",
                    source_url=_clean(row.get("Evidence / founder profile")),
                    verified_at=_clean(row.get("Research date")),
                )
            )
        db.add(
            OutreachLead(
                company_name=comp_name,
                source_sheet="Batch 4 Startup Outreach",
                country=_clean(row.get("Country"), "Unverified"),
                city=_clean(row.get("City")),
                team_size=_clean(row.get("Total team size (YC, not engineering)")),
                yc_cohort=cohort,
                technical_focus=_clean(row.get("Product / technical focus")),
                website=_clean(row.get("Website (where verified on YC)")),
                evidence_url=_clean(row.get("Evidence / founder profile")),
                careers_page=_clean(row.get("Official careers page")),
                current_openings=_clean(row.get("Current openings")),
                india_remote_eligibility=_clean(row.get("India remote eligibility"), "Unverified"),
                named_contacts=_clean(row.get("Named contacts")),
                public_contact=_clean(row.get("Public business contact")),
                contact_caveat=_clean(row.get("Contact caveat")),
                suggested_mini_project=_clean(row.get("Suggested mini-project")),
                outreach_subject=f"Remote internship & scoped project idea — {comp_name}",
                outreach_draft=_clean(row.get("Personalized outreach draft")),
                verification_level=_clean(row.get("Verification level")),
                research_date=_clean(row.get("Research date")),
            )
        )
        outreach_added += 1

    for row in _sheet_rows(wb, "Outreach Templates"):
        comp_name = _clean(row.get("Company"))
        if not comp_name:
            continue
        db.add(
            OutreachLead(
                company_name=comp_name,
                source_sheet="Outreach Templates",
                named_contacts=_clean(row.get("Recipient")),
                outreach_subject=_clean(row.get("Subject")),
                outreach_draft=_clean(row.get("Draft")),
                contact_caveat=_clean(row.get("Instructions")),
                verification_level="Template",
            )
        )
        outreach_added += 1

    # 5. Country-Wise Job Portals
    portals_added = 0
    for row in _sheet_rows(wb, "Country-Wise Job Portals"):
        country = _clean(row.get("Country"))
        res = _clean(row.get("Resource"))
        if not country or not res:
            continue
        get_country(country)
        db.add(
            CountryPortal(
                country=country,
                resource_name=res,
                portal_type=_clean(row.get("Type")),
                url=_clean(row.get("URL")),
                language=_clean(row.get("Language"), "English"),
                use_case=_clean(row.get("Use")),
                evidence=_clean(row.get("Evidence")),
            )
        )
        portals_added += 1

    # 6. Research Sources Verification
    verifications_added = 0
    for row in _sheet_rows(wb, "Research Sources Verification"):
        subj = _clean(row.get("Subject"))
        if not subj:
            continue
        db.add(
            VerificationLog(
                subject=subj,
                country=_clean(row.get("Country")),
                evidence_result=_clean(row.get("Evidence / result")),
                source_url=_clean(row.get("Source URL")),
                direct_application_url=_clean(row.get("Direct application URL")),
                verification_date=_clean(row.get("Verification date")),
                next_step=_clean(row.get("Next step")),
                source_sheet="Research Sources Verification",
            )
        )
        verifications_added += 1

    # 7. Coverage Metrics
    coverage_added = 0
    for row in _sheet_rows(wb, "Batch 2 Coverage"):
        reg = _clean(row.get("Country / region"))
        if not reg:
            continue
        db.add(
            CoverageMetric(
                batch_name="Batch 2",
                region_or_measure=reg,
                metric_a=_clean(row.get("Initial target")),
                metric_b=_clean(row.get("Batch 1")),
                metric_c=_clean(row.get("Batch 2")),
                metric_d=_clean(row.get("Cumulative leads")),
                notes=_clean(row.get("Scope note")),
            )
        )
        coverage_added += 1

    for row in _sheet_rows(wb, "Batch 3 Coverage"):
        reg = _clean(row.get("Country / region"))
        if not reg:
            continue
        db.add(
            CoverageMetric(
                batch_name="Batch 3",
                region_or_measure=reg,
                metric_a=_clean(row.get("Batch 1–2")),
                metric_b=_clean(row.get("Batch 3 new")),
                metric_c=_clean(row.get("Cumulative named leads")),
                notes=_clean(row.get("Verification scope")),
            )
        )
        coverage_added += 1

    for row in _sheet_rows(wb, "Batch 4 Coverage"):
        measure = _clean(row.get("Measure"))
        if not measure:
            continue
        db.add(
            CoverageMetric(
                batch_name="Batch 4",
                region_or_measure=measure,
                metric_a=_clean(row.get("Count / value")),
                notes=_clean(row.get("Notes")),
            )
        )
        coverage_added += 1

    # 8. Application Tracker
    tracker_added = 0
    for row in _sheet_rows(wb, "Application Tracker"):
        comp = _clean(row.get("Company"))
        role = _clean(row.get("Role"))
        if not comp or not role:
            continue
        app_rec = ApplicationRecord(
            company_name=comp,
            role_title=role,
            application_link=_clean(row.get("Application link")),
            deadline=_clean(row.get("Deadline")),
            application_date=_clean(row.get("Application date")),
            recruiter_contacted=_clean(row.get("Recruiter contacted"), "No"),
            email_sent=_clean(row.get("Email sent"), "No"),
            follow_up_date=_clean(row.get("Follow-up date")),
            response_received=_clean(row.get("Response received"), "No"),
            interview_status=_clean(row.get("Interview status"), "Not started"),
            rejection_status=_clean(row.get("Rejection status"), "No"),
            offer_status=_clean(row.get("Offer status"), "No"),
            notes=_clean(row.get("Notes")),
            stage=_infer_stage(row),
        )
        db.add(app_rec)
        db.flush()
        db.add(
            ApplicationEvent(
                application_id=app_rec.id,
                event_type="imported_from_excel",
                details=f"Initial stage: {app_rec.stage}",
            )
        )
        tracker_added += 1

    # 9. Seed default Administrator & Public Demo CandidateProfile if empty
    if db.query(func.count(User.id)).scalar() == 0:
        admin_user = User(
            email="admin@jobwithezy1.ai",
            password_hash=hash_password("Admin@JobWithEzy1!"),
            full_name="JOBWITH EZY1 Administrator",
            role="Administrator",
            email_verified=True,
        )
        db.add(admin_user)
        db.flush()
        db.add(ConsentRecord(user_id=admin_user.id, consent_type="service_terms", granted=True))

    if db.query(func.count(CandidateProfile.id)).filter(CandidateProfile.user_id.is_(None)).scalar() == 0:
        db.add(
            CandidateProfile(
                user_id=None,
                full_name="Aarav Sharma",
                career_level="Undergraduate",
                preferred_domain="AI / Machine Learning",
                country_of_residence="India",
                skills_csv="Python, C++, SQL, Mathematics, Statistics, Linear Algebra, Machine Learning",
                work_preference="Remote worldwide",
                career_objective="Paid internship",
                graduation_year=2028,
                daily_learning_hours=2.5,
                expected_stipend_monthly_usd=800,
                languages_csv="English",
                resume_text=(
                    "B.Tech Mathematics and Computing undergraduate. Coursework: Linear Algebra, "
                    "Probability & Statistics, Data Structures & Algorithms, Optimization, Machine Learning. "
                    "Skills: Python, C++, SQL, NumPy, Pandas, Scikit-learn, Git."
                ),
            )
        )

    stats = {
        "companies": companies_added,
        "opportunities": opportunities_added,
        "contacts": contacts_added,
        "outreach_leads": outreach_added,
        "portals": portals_added,
        "verification_logs": verifications_added,
        "coverage_metrics": coverage_added,
        "applications": tracker_added,
    }
    run.status = "completed"
    run.records_processed = sum(stats.values())
    run.summary_json = json.dumps(stats)
    run.finished_at = datetime.now(UTC)

    db.commit()
    return stats


def export_companies_csv(db: Session) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "canonical_key", "name", "country", "industry", "domain", "verification_tier", "duplicate_status", "careers_page"])
    for c in db.query(Company).order_by(Company.id.asc()).all():
        writer.writerow([c.id, c.canonical_key, c.name, c.country, c.industry, c.domain, c.verification_tier, c.duplicate_status, c.careers_page])
    return output.getvalue()


def import_talentorbit_csv(db: Session, csv_text: str, filename: str = "talentorbit-export.csv") -> dict[str, int]:
    """Import CSV in talentorbit-ai-mvp format while preserving lead/unknown statuses."""
    rows = list(csv.DictReader(io.StringIO(csv_text)))
    if not rows or not {"company", "title"}.issubset(set(rows[0].keys())):
        raise ValueError("CSV must contain 'company' and 'title' headers.")

    run = IngestionRun(source_name=filename, source_format="csv", status="running")
    db.add(run)
    db.flush()

    companies_added = 0
    opportunities_added = 0

    for row in rows:
        comp_name = _clean(row.get("company"))
        title = _clean(row.get("title"))
        if not comp_name or not title:
            continue
        norm = _normalize_name(comp_name)
        website = _clean(row.get("website"), "Unverified")
        existing_comp = db.query(Company).filter(Company.normalized_name == norm).first()
        if existing_comp:
            comp_id = existing_comp.id
        else:
            domain = _extract_domain(website)
            comp = Company(
                canonical_key=domain or f"{norm}::{_clean(row.get('country'), 'unverified').lower()}",
                name=comp_name,
                normalized_name=norm,
                domain=domain,
                country=_clean(row.get("country"), "Unverified"),
                official_website=website,
                careers_page=_clean(row.get("careers_url"), "Unverified"),
                industry=_clean(row.get("domain"), "Unverified"),
                source_urls=_clean(row.get("source_url")),
                last_verification_date=_clean(row.get("verified_at")),
                verification_tier=_clean(row.get("verification_status"), "lead"),
                duplicate_status="Unique",
            )
            db.add(comp)
            db.flush()
            db.add(CompanyAlias(company_id=comp.id, alias_name=comp_name, normalized_alias=norm, match_method="csv", confidence=1.0))
            comp_id = comp.id
            companies_added += 1

        dedupe_key = f"{norm}::{_normalize_name(title)}"
        if db.query(Opportunity).filter(Opportunity.dedupe_key == dedupe_key).first():
            continue

        raw_status = _clean(row.get("status"), "lead").lower()
        is_verified = raw_status == "verified_active"
        conf = 90.0 if is_verified else 45.0
        opp = Opportunity(
            company_id=comp_id,
            company_name=comp_name,
            country=_clean(row.get("country"), "Unverified"),
            title=title,
            domain=_clean(row.get("domain"), "General Tech"),
            opportunity_type=_clean(row.get("category"), "CSV Import"),
            source_sheet=f"CSV:{filename}",
            direct_apply_url=_clean(row.get("application_url")),
            official_description_url=_clean(row.get("source_url")),
            deadline=_clean(row.get("deadline"), "Not publicly available"),
            pay_stipend=_clean(row.get("stipend"), "Not disclosed"),
            required_skills=_clean(row.get("required_skills")),
            work_mode="Remote" if _clean(row.get("remote")).lower() == "yes" else _clean(row.get("remote"), "Unverified"),
            apply_from_india=_clean(row.get("india_eligible"), "unknown"),
            why_apply_caveat=_clean(row.get("evidence")),
            evidence_status=raw_status,
            is_verified_open=is_verified,
            verification_confidence=conf,
            dedupe_key=dedupe_key,
        )
        db.add(opp)
        db.flush()
        db.add(JobVerification(
            job_id=opp.id,
            status_label="Verified active" if is_verified else "Requires manual review",
            evidence_status=raw_status,
            confidence=conf,
            source_url=_clean(row.get("source_url")),
            verified_at=_clean(row.get("verified_at")),
        ))
        opportunities_added += 1

    run.status = "completed"
    run.records_processed = companies_added + opportunities_added
    run.summary_json = json.dumps({"companies": companies_added, "opportunities": opportunities_added})
    run.finished_at = datetime.now(UTC)
    db.commit()
    return {"companies": companies_added, "opportunities": opportunities_added}
