from __future__ import annotations

QUESTION_BANK = {
    "AI / Machine Learning": [
        {
            "id": "ml_1",
            "type": "Technical / ML",
            "question": "Why should a job recommendation engine separate hard eligibility filtering (Stage 1) from weighted scoring (Stage 2), and how do you handle 'Unverified' fields without introducing false positives?",
            "expected_concepts": ["eligibility", "filter", "unverified", "false positive", "unclear", "calibration"],
        },
        {
            "id": "ml_2",
            "type": "Mathematics & Computing",
            "question": "Explain how TF-IDF + cosine similarity differs from Sentence-BERT bi-encoders and transformer cross-encoders when matching résumés to job descriptions.",
            "expected_concepts": ["tf-idf", "cosine", "semantic", "embedding", "bi-encoder", "cross-encoder", "rerank"],
        },
        {
            "id": "ml_3",
            "type": "Optimization",
            "question": "How would you formulate a student's weekly skill-learning roadmap as a constrained optimization problem with prerequisite dependencies?",
            "expected_concepts": ["objective", "constraint", "budget", "time", "prerequisite", "dag", "integer"],
        },
    ],
    "Software Engineering": [
        {
            "id": "swe_1",
            "type": "Systems / Backend",
            "question": "How would you design a deduplication pipeline across 24 heterogeneous data sheets containing companies and job listings with varying URL formats?",
            "expected_concepts": ["normalize", "deduplicate", "jaccard", "minhash", "canonical", "key", "evidence"],
        },
        {
            "id": "swe_2",
            "type": "API & Reliability",
            "question": "What are the architectural differences between pulling public postings from Greenhouse/Lever/Ashby APIs versus submitting candidate applications?",
            "expected_concepts": ["read", "authentication", "rate limit", "redirect", "official", "consent"],
        },
    ],
    "Research": [
        {
            "id": "res_1",
            "type": "Research & Methodology",
            "question": "When cold-starting a recommender system with 1,390 discovery leads and minimal user interaction logs, why start with content-based filtering before collaborative filtering?",
            "expected_concepts": ["cold start", "interaction", "content-based", "collaborative", "sparsity", "feedback"],
        },
    ],
}


def get_interview_questions(domain: str, company_name: str = "") -> dict:
    selected_key = "AI / Machine Learning"
    dom_low = domain.lower()
    if "software" in dom_low or "full" in dom_low or "engineer" in dom_low and "ml" not in dom_low:
        selected_key = "Software Engineering"
    elif "research" in dom_low:
        selected_key = "Research"

    questions = QUESTION_BANK[selected_key]
    prefix = f"[{company_name}] " if company_name else ""
    return {
        "domain": selected_key,
        "company_name": company_name,
        "questions": [
            {**q, "question": f"{prefix}{q['question']}"}
            for q in questions
        ],
    }


def evaluate_answer(question: str, answer: str, expected_concepts: list[str]) -> dict:
    ans_low = answer.lower()
    words = [w for w in answer.split() if w.strip()]
    word_count = len(words)

    matched = [c for c in expected_concepts if c.lower() in ans_low]
    missing = [c for c in expected_concepts if c.lower() not in ans_low]

    concept_score = (len(matched) / len(expected_concepts) * 70.0) if expected_concepts else 50.0
    depth_score = min(30.0, (word_count / 60.0) * 30.0)
    total = round(min(100.0, concept_score + depth_score), 1)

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
    if word_count < 25:
        feedback.append("Expand with a concrete example, trade-off, or mathematical/architectural detail.")

    return {
        "score": total,
        "verdict": verdict,
        "word_count": word_count,
        "matched_concepts": matched,
        "missing_concepts": missing,
        "feedback": feedback,
    }
