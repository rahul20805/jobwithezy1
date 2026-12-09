from __future__ import annotations

import re
from datetime import UTC, datetime

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ..ml.trainer import extract_opportunity_features, load_ml_bundle
from ..models import CandidateProfile, Opportunity
from ..schemas import OpportunityMatchOut, ScoreBreakdown

SKILL_CATALOG = [
    "python", "c++", "java", "javascript", "typescript", "sql", "rust", "go",
    "mathematics", "statistics", "linear algebra", "probability", "optimization",
    "machine learning", "deep learning", "pytorch", "tensorflow", "scikit-learn",
    "nlp", "transformers", "llm", "rag", "computer vision", "data science", "data analysis",
    "pandas", "numpy", "spark", "docker", "kubernetes", "aws", "gcp", "react",
    "next.js", "fastapi", "git", "linux", "security", "systems", "algorithms",
    "full-stack", "backend", "frontend", "research", "gen ai", "mlops",
]


def extract_skills(text: str) -> set[str]:
    low = text.lower()
    found: set[str] = set()
    for skill in SKILL_CATALOG:
        pattern = r"(?<![a-z0-9])" + re.escape(skill) + r"(?![a-z0-9])"
        if re.search(pattern, low):
            found.add(skill)
    # Also include comma/semicolon tokens
    for tok in re.split(r"[,;/|\n]+", low):
        t = tok.strip()
        if 2 <= len(t) <= 32 and not any(bad in t for bad in ("unverified", "not publicly", "see ")):
            if any(k in t for k in ("python", "ml", "ai", "sql", "react", "c++", "math", "research")):
                found.add(t)
    return found


def evaluate_eligibility(profile: CandidateProfile, opp: Opportunity) -> tuple[str, list[str]]:
    reasons: list[str] = []
    status = "eligible"

    deadline_low = (opp.deadline or "").lower()
    if "closed" in deadline_low and "off-cycle" not in deadline_low and "rolling" not in deadline_low:
        return "ineligible", ["Application window reported closed in verification notes."]

    country_res = (profile.country_of_residence or "").strip().lower()
    apply_india = (opp.apply_from_india or "").lower()
    intl = (opp.international_eligibility or "").lower()
    visa = (opp.visa_relocation or "").lower()

    if country_res == "india":
        if apply_india.startswith("no") or "authorization required" in (opp.why_apply_caveat or "").lower():
            if "only" in apply_india or "not eligible" in apply_india or "france authorization" in (opp.why_apply_caveat or "").lower():
                return "ineligible", [f"Restricted work authorization: {opp.why_apply_caveat or opp.apply_from_india}"]
        if any(k in apply_india for k in ("yes", "india", "worldwide")) or any(
            k in intl for k in ("worldwide", "international", "india", "remote")
        ):
            reasons.append("International / India eligibility confirmed in evidence.")
        elif any(k in apply_india for k in ("unverified", "unclear", "")) and any(
            k in intl for k in ("unverified", "unclear", "not publicly", "")
        ):
            status = "unclear"
            reasons.append("International / India eligibility is unverified; confirm before applying.")

    career_level = (profile.career_level or "").lower()
    before_grad = (opp.before_graduation or "").lower()
    opp_type = (opp.opportunity_type or "").lower()
    if career_level in ("undergraduate", "postgraduate") and "graduate job" in opp_type:
        if "graduate role" in (opp.education_requirement or "").lower() and before_grad.startswith("no"):
            return "ineligible", ["Full-time graduate role requires degree completion."]
        if before_grad in ("unverified", ""):
            status = "unclear"
            reasons.append("Pre-graduation eligibility unverified for graduate role.")

    if not opp.is_verified_open:
        if status == "eligible":
            status = "unclear"
        reasons.append(f"Lead/signal only ({opp.evidence_status}); active open slot not confirmed.")

    if "unverified" in visa and "on-site" in (opp.work_mode or "").lower() and country_res not in (opp.country or "").lower():
        if status == "eligible":
            status = "unclear"
        reasons.append("Visa / relocation sponsorship unverified for on-site international role.")

    if not reasons:
        reasons.append("Passed Stage 1 hard eligibility checks.")
    return status, reasons


def rank_opportunities(
    profile: CandidateProfile,
    opportunities: list[Opportunity],
) -> list[OpportunityMatchOut]:
    if not opportunities:
        return []

    candidate_skills = extract_skills(f"{profile.skills_csv} {profile.resume_text}")
    candidate_doc = (
        f"{profile.preferred_domain} {profile.career_objective} "
        f"{profile.skills_csv} {profile.resume_text}"
    )

    opp_docs = [
        f"{o.title} {o.domain} {o.opportunity_type} {o.required_skills} {o.preferred_skills} {o.why_apply_caveat}"
        for o in opportunities
    ]

    bundle = load_ml_bundle()
    rf_probs = None
    gbr_preds = None
    if bundle is not None:
        try:
            vec = bundle["vectorizer"]
            svd = bundle["svd"]
            cand_svd = svd.transform(vec.transform([candidate_doc]))
            opp_svd = svd.transform(vec.transform(opp_docs))
            sims = cosine_similarity(cand_svd, opp_svd).flatten()
            import numpy as np
            X_struct = np.array([extract_opportunity_features(o) for o in opportunities], dtype=float)
            X_full = np.hstack([X_struct, opp_svd[:, : min(16, opp_svd.shape[1])]])
            rf_probs = bundle["rf_clf"].predict_proba(X_full)[:, 1]
            gbr_preds = bundle["gbr"].predict(X_full)
        except Exception:
            sims = None
    else:
        sims = None

    if sims is None:
        vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=2000)
        try:
            matrix = vectorizer.fit_transform([candidate_doc] + opp_docs)
            sims = cosine_similarity(matrix[0:1], matrix[1:]).flatten()
        except ValueError:
            sims = [0.5] * len(opportunities)

    pref_mode = (profile.work_preference or "").lower()
    career_level = (profile.career_level or "").lower()
    today = datetime.now(UTC).date()

    results: list[OpportunityMatchOut] = []
    for idx, opp in enumerate(opportunities):
        elig_status, elig_reasons = evaluate_eligibility(profile, opp)

        opp_req = extract_skills(f"{opp.required_skills} {opp.preferred_skills} {opp.domain} {opp.title}")
        if opp_req:
            overlap = len(candidate_skills & opp_req) / len(opp_req)
            missing = sorted(opp_req - candidate_skills)[:6]
        else:
            overlap = 0.45
            missing = []

        tfidf_sim = float(sims[idx])
        k_score = round(min(100.0, max(15.0, (0.60 * overlap + 0.40 * min(1.0, tfidf_sim * 2.4)) * 100.0)), 1)

        # R: Role & career interest relevance (blends domain match, SVD semantic sim, and trained GBR priority)
        domain_text = f"{opp.domain} {opp.title} {opp.opportunity_type}".lower()
        pref_tokens = [t for t in re.split(r"[^a-z0-9]+", (profile.preferred_domain or "").lower()) if len(t) >= 2]
        domain_hits = sum(1 for t in pref_tokens if t in domain_text)
        r_base = (domain_hits / max(1, len(pref_tokens))) * 65.0 + min(35.0, max(0.0, tfidf_sim) * 120.0)
        if "internship" in (profile.career_objective or "").lower() and "intern" in domain_text:
            r_base += 12.0
        if gbr_preds is not None:
            r_base = 0.80 * r_base + 0.20 * max(0.0, min(100.0, float(gbr_preds[idx])))
        r_score = round(min(100.0, max(20.0, r_base)), 1)

        # E: Education & experience match
        edu_low = f"{opp.education_requirement} {opp.experience_requirement} {opp.before_graduation}".lower()
        e_score = 72.0
        if career_level in ("undergraduate", "postgraduate") and any(
            k in edu_low for k in ("bachelor", "undergraduate", "student", "master", "yes")
        ):
            e_score = 90.0
        elif "unverified" in edu_low:
            e_score = 60.0

        # L: Location & work-mode preference
        wm = (opp.work_mode or "").lower()
        l_score = 65.0
        if "remote" in pref_mode and "remote" in wm:
            l_score = 100.0
        elif "remote" in pref_mode and any(k in (opp.apply_from_india or "").lower() for k in ("yes", "worldwide")):
            l_score = 82.0
        elif "on-site" in wm and "relocation" in pref_mode:
            l_score = 88.0
        elif "unverified" in wm:
            l_score = 55.0

        # P: Compensation preference
        pay_low = (opp.pay_stipend or "").lower()
        p_score = 60.0
        if any(k in pay_low for k in ("stipend", "paid", "$", "€", "chf", "salary", "travel", "housing", "funded")):
            p_score = 88.0
        elif "unpaid" in pay_low:
            p_score = 25.0

        # F: Listing freshness
        f_score = 70.0
        if opp.checked_date:
            try:
                dt = datetime.strptime(opp.checked_date[:10], "%Y-%m-%d").date()
                days_old = abs((today - dt).days)
                f_score = max(40.0, min(98.0, 98.0 - days_old * 0.25))
            except ValueError:
                f_score = 75.0

        # V: Verification confidence (blended with trained RandomForest actionability when available)
        raw_v = float(opp.verification_confidence or 50.0)
        if rf_probs is not None:
            v_score = round(0.70 * raw_v + 0.30 * float(rf_probs[idx]) * 100.0, 1)
        else:
            v_score = round(raw_v, 1)

        # Stage 2 formula: S = 0.35K + 0.20R + 0.15E + 0.10L + 0.10P + 0.05F + 0.05V
        total_s = round(
            0.35 * k_score
            + 0.20 * r_score
            + 0.15 * e_score
            + 0.10 * l_score
            + 0.10 * p_score
            + 0.05 * f_score
            + 0.05 * v_score,
            1,
        )

        # Stage 1 gate caps ineligible items so expired/restricted roles never float to the top
        if elig_status == "ineligible":
            total_s = round(min(total_s, 29.0), 1)

        breakdown = ScoreBreakdown(
            K_technical_skills=k_score,
            R_career_relevance=r_score,
            E_education_experience=e_score,
            L_location_preference=l_score,
            P_compensation_preference=p_score,
            F_listing_freshness=f_score,
            V_verification_confidence=v_score,
            total_score=total_s,
        )

        results.append(
            OpportunityMatchOut(
                id=opp.id,
                company_name=opp.company_name,
                country=opp.country,
                city=opp.city,
                title=opp.title,
                domain=opp.domain,
                opportunity_type=opp.opportunity_type,
                source_sheet=opp.source_sheet,
                direct_apply_url=opp.direct_apply_url,
                official_description_url=opp.official_description_url,
                deadline=opp.deadline,
                duration=opp.duration,
                pay_stipend=opp.pay_stipend,
                required_skills=opp.required_skills,
                preferred_skills=opp.preferred_skills,
                education_requirement=opp.education_requirement,
                work_mode=opp.work_mode,
                international_eligibility=opp.international_eligibility,
                visa_relocation=opp.visa_relocation,
                apply_from_india=opp.apply_from_india,
                before_graduation=opp.before_graduation,
                checked_date=opp.checked_date,
                why_apply_caveat=opp.why_apply_caveat,
                evidence_status=opp.evidence_status,
                is_verified_open=opp.is_verified_open,
                eligibility_status=elig_status,
                eligibility_reasons=elig_reasons,
                match_score=total_s,
                score_breakdown=breakdown,
                missing_skills=missing,
            )
        )

    # Sort: eligible first, then unclear, then ineligible; within each tier sort by Stage 2 S score
    tier_order = {"eligible": 0, "unclear": 1, "ineligible": 2}
    results.sort(key=lambda x: (tier_order.get(x.eligibility_status, 1), -x.match_score))
    return results
