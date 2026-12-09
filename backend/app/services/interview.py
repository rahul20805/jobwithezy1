from __future__ import annotations

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..ml.trainer import load_ml_bundle
from ..models import Company, Opportunity, OutreachLead
from .matching import extract_skills


def get_interview_questions(
    domain: str,
    company_name: str = "",
    db: Session | None = None,
) -> dict:
    questions: list[dict] = []
    dom_tokens = [t.strip() for t in domain.replace("/", " ").split() if len(t.strip()) >= 2]

    if db is not None:
        # 1. If company_name is given, pull real company/opportunity/startup records from DB
        if company_name.strip():
            like = f"%{company_name.strip()}%"
            opp = db.query(Opportunity).filter(Opportunity.company_name.ilike(like)).first()
            lead = db.query(OutreachLead).filter(OutreachLead.company_name.ilike(like)).first()
            comp = db.query(Company).filter(Company.name.ilike(like)).first()

            if opp:
                skills = sorted(extract_skills(f"{opp.required_skills} {opp.preferred_skills} {opp.domain}"))
                concepts = skills[:5] or ["architecture", "evaluation", "trade-off", "testing"]
                questions.append({
                    "id": f"opp_{opp.id}",
                    "type": f"Role Specific ({opp.company_name})",
                    "question": (
                        f"For '{opp.title}' at {opp.company_name} ({opp.domain}), how would you apply "
                        f"{', '.join(concepts[:4])} to build a production-grade solution, and what verification or edge-case risks would you guard against?"
                    ),
                    "expected_concepts": concepts + ["production", "testing", "trade-off"],
                })
            if lead and (lead.technical_focus or lead.suggested_mini_project):
                focus_skills = sorted(extract_skills(f"{lead.technical_focus} {lead.suggested_mini_project}"))
                concepts = focus_skills[:4] + ["benchmark", "metric", "latency", "reproducible"]
                questions.append({
                    "id": f"lead_{lead.id}",
                    "type": f"Startup Deep-Dive ({lead.company_name})",
                    "question": (
                        f"{lead.company_name} focuses on '{lead.technical_focus}'. Design a scoped prototype for: "
                        f"'{lead.suggested_mini_project or lead.technical_focus}'. Specify your architecture, evaluation metrics, and failure modes."
                    ),
                    "expected_concepts": concepts,
                })
            if comp and not opp and not lead:
                comp_skills = sorted(extract_skills(f"{comp.industry} {comp.description} {comp.relevant_departments}"))
                questions.append({
                    "id": f"comp_{comp.id}",
                    "type": f"Company Domain ({comp.name})",
                    "question": (
                        f"Given {comp.name}'s focus in {comp.industry} ({comp.country}), describe a measurable technical project "
                        f"you could ship in 2 weeks to prove readiness for their engineering team."
                    ),
                    "expected_concepts": (comp_skills[:4] or ["architecture", "testing"]) + ["metric", "validation"],
                })

        # 2. Fill up to 3 questions from real domain opportunities in the database
        opp_query = db.query(Opportunity)
        if dom_tokens:
            opp_query = opp_query.filter(
                or_(*[or_(Opportunity.domain.ilike(f"%{t}%"), Opportunity.title.ilike(f"%{t}%")) for t in dom_tokens[:3]])
            )
        domain_opps = opp_query.limit(8).all()
        if not domain_opps:
            domain_opps = db.query(Opportunity).limit(6).all()

        for o in domain_opps:
            if len(questions) >= 3:
                break
            if any(q.get("id") == f"opp_{o.id}" for q in questions):
                continue
            sk = sorted(extract_skills(f"{o.required_skills} {o.preferred_skills} {o.domain} {o.title}"))
            concepts = (sk[:4] if sk else ["algorithm", "complexity", "testing"]) + ["evaluation", "scalability"]
            questions.append({
                "id": f"db_opp_{o.id}",
                "type": f"{o.company_name} · {o.domain}",
                "question": (
                    f"Inspired by {o.company_name}'s '{o.title}' ({o.country}): explain how you would design, test, and benchmark a system "
                    f"requiring {', '.join(sk[:4]) if sk else o.domain}. What mathematical or systems trade-offs matter most?"
                ),
                "expected_concepts": concepts,
            })

    if not questions:
        questions.append({
            "id": "fallback_1",
            "type": domain,
            "question": f"Design an end-to-end system in {domain} with clear evaluation metrics, baseline comparison, and failure-mode safeguards.",
            "expected_concepts": ["baseline", "metric", "evaluation", "trade-off", "testing"],
        })

    return {
        "domain": domain,
        "company_name": company_name,
        "grounded_in_database": db is not None,
        "questions": questions[:3],
    }


def evaluate_answer(question: str, answer: str, expected_concepts: list[str]) -> dict:
    ans_low = answer.lower()
    words = [w for w in answer.split() if w.strip()]
    word_count = len(words)

    matched = [c for c in expected_concepts if c.lower() in ans_low]
    missing = [c for c in expected_concepts if c.lower() not in ans_low]

    concept_score = (len(matched) / len(expected_concepts) * 55.0) if expected_concepts else 35.0
    depth_score = min(20.0, (word_count / 60.0) * 20.0)

    # Semantic relevance via trained TF-IDF + SVD bundle (or fallback TF-IDF)
    ref_text = f"{question} {' '.join(expected_concepts)}"
    sem_sim = 0.0
    bundle = load_ml_bundle()
    if bundle is not None:
        try:
            vec = bundle["vectorizer"]
            svd = bundle["svd"]
            v1 = svd.transform(vec.transform([answer]))
            v2 = svd.transform(vec.transform([ref_text]))
            sem_sim = max(0.0, float(cosine_similarity(v1, v2)[0][0]))
        except Exception:
            sem_sim = 0.0
    if sem_sim == 0.0 and answer.strip():
        try:
            tf = TfidfVectorizer(stop_words="english").fit_transform([answer, ref_text])
            sem_sim = max(0.0, float(cosine_similarity(tf[0:1], tf[1:2])[0][0]))
        except ValueError:
            sem_sim = 0.0

    semantic_score = min(25.0, sem_sim * 35.0)
    total = round(min(100.0, concept_score + depth_score + semantic_score), 1)

    if total >= 80:
        verdict = "Strong Answer"
    elif total >= 55:
        verdict = "Solid Foundation — Needs Deeper Precision"
    else:
        verdict = "Needs More Technical Detail"

    feedback = []
    if matched:
        feedback.append(f"Covered key concepts: {', '.join(matched)}.")
    if missing:
        feedback.append(f"Strengthen your answer by explicitly addressing: {', '.join(missing[:4])}.")
    feedback.append(f"Semantic alignment with role context: {round(sem_sim * 100, 1)}%.")
    if word_count < 25:
        feedback.append("Expand with a concrete example, trade-off, or mathematical/architectural detail.")

    return {
        "score": total,
        "verdict": verdict,
        "word_count": word_count,
        "semantic_alignment_pct": round(sem_sim * 100, 1),
        "matched_concepts": matched,
        "missing_concepts": missing,
        "feedback": feedback,
    }
