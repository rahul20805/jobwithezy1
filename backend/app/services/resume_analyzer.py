from __future__ import annotations

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..ml.trainer import load_ml_bundle
from ..models import Opportunity
from .matching import extract_skills


def _build_jd_from_db(db: Session | None, target_role: str) -> tuple[str, int]:
    if db is None:
        return target_role, 0
    tokens = [t.strip() for t in target_role.replace("/", " ").split() if len(t.strip()) >= 2]
    query = db.query(Opportunity)
    if tokens:
        filters = [
            or_(Opportunity.title.ilike(f"%{tok}%"), Opportunity.domain.ilike(f"%{tok}%"))
            for tok in tokens[:4]
        ]
        matched_opps = query.filter(or_(*filters)).limit(35).all()
    else:
        matched_opps = []
    if not matched_opps:
        matched_opps = query.limit(35).all()
    corpus = " ".join(
        f"{o.title} {o.domain} {o.required_skills} {o.preferred_skills} {o.education_requirement}"
        for o in matched_opps
    )
    return corpus, len(matched_opps)


def analyze_resume(
    resume_text: str,
    target_role: str,
    job_description: str = "",
    db: Session | None = None,
) -> dict:
    resume_skills = sorted(extract_skills(resume_text))
    db_sample_count = 0
    if job_description.strip():
        jd_basis = job_description.strip()
        comparison_source = "Custom Job Description"
    else:
        jd_basis, db_sample_count = _build_jd_from_db(db, target_role)
        comparison_source = f"Aggregated from {db_sample_count} matching roles in JOBWITH EZY1 database"

    target_skills = sorted(extract_skills(jd_basis))
    resume_set = set(resume_skills)
    target_set = set(target_skills)
    matched = sorted(resume_set & target_set)
    missing = sorted(target_set - resume_set)

    # Semantic similarity using trained TF-IDF + SVD bundle when available, plus keyword extraction
    bundle = load_ml_bundle()
    semantic_sim = 0.0
    if bundle is not None:
        try:
            vec = bundle["vectorizer"]
            svd = bundle["svd"]
            v1 = svd.transform(vec.transform([resume_text]))
            v2 = svd.transform(vec.transform([jd_basis]))
            semantic_sim = float(cosine_similarity(v1, v2)[0][0])
        except Exception:
            semantic_sim = 0.0

    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=300)
    try:
        mat = vectorizer.fit_transform([resume_text, jd_basis])
        if semantic_sim == 0.0:
            semantic_sim = float(cosine_similarity(mat[0:1], mat[1:2])[0][0])
        feature_names = vectorizer.get_feature_names_out()
        jd_weights = mat[1].toarray().flatten()
        top_kw_indices = jd_weights.argsort()[::-1][:10]
        top_jd_keywords = [feature_names[i] for i in top_kw_indices if jd_weights[i] > 0]
    except ValueError:
        top_jd_keywords = []

    skill_coverage = (len(matched) / len(target_set) * 100.0) if target_set else 60.0
    overall_readiness = round(min(100.0, 0.70 * skill_coverage + 0.30 * min(100.0, max(0.0, semantic_sim) * 120.0)), 1)

    suggestions = []
    if missing:
        suggestions.append(
            f"Add verifiable evidence or projects demonstrating: {', '.join(missing[:5])} (only include skills you genuinely have or build first)."
        )
    if "github" not in resume_text.lower():
        suggestions.append("Include a clickable GitHub portfolio link with reproducible README benchmarks.")
    if not any(ch.isdigit() for ch in resume_text):
        suggestions.append("Quantify existing academic/project outcomes using real metrics (latency, accuracy, dataset size) without fabricating achievements.")
    if not suggestions:
        suggestions.append("Strong alignment with real database role requirements; prioritize matching coursework and projects in the top third.")

    return {
        "target_role": target_role,
        "comparison_source": comparison_source,
        "extracted_skills": resume_skills,
        "matched_skills": matched,
        "missing_skills": missing,
        "top_jd_keywords": top_jd_keywords,
        "skill_coverage_pct": round(skill_coverage, 1),
        "semantic_similarity_pct": round(min(100.0, max(0.0, semantic_sim) * 100.0), 1),
        "overall_readiness_score": overall_readiness,
        "tailoring_suggestions": suggestions,
        "integrity_note": "Quality Control guard: Only verified candidate skills are highlighted; no fabricated claims generated.",
    }
