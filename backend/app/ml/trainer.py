from __future__ import annotations

import json
import math
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
from sklearn.cluster import DBSCAN, KMeans
from sklearn.decomposition import TruncatedSVD
from sklearn.ensemble import GradientBoostingRegressor, IsolationForest, RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, mean_absolute_error, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sqlalchemy.orm import Session

from ..config import BACKEND_DIR, IS_VERCEL
from ..models import Company, Opportunity

BUNDLED_ARTIFACTS_DIR = BACKEND_DIR / "artifacts"
ARTIFACTS_DIR = Path("/tmp/jobwithezy1_artifacts") if IS_VERCEL else BUNDLED_ARTIFACTS_DIR
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
BUNDLE_PATH = ARTIFACTS_DIR / "jobwithezy1_ml_bundle.joblib"
REPORT_PATH = ARTIFACTS_DIR / "evaluation_report.json"
BUNDLED_BUNDLE_PATH = BUNDLED_ARTIFACTS_DIR / "jobwithezy1_ml_bundle.joblib"
BUNDLED_REPORT_PATH = BUNDLED_ARTIFACTS_DIR / "evaluation_report.json"

MINED_SKILL_TERMS = [
    "python", "c++", "java", "javascript", "typescript", "sql", "rust", "go",
    "mathematics", "statistics", "linear algebra", "probability", "optimization",
    "machine learning", "deep learning", "pytorch", "tensorflow", "scikit-learn",
    "nlp", "transformers", "llm", "rag", "computer vision", "data science", "data analysis",
    "pandas", "numpy", "spark", "docker", "kubernetes", "aws", "gcp", "react",
    "next.js", "fastapi", "git", "linux", "security", "systems", "algorithms",
    "full-stack", "backend", "frontend", "research", "gen ai", "mlops",
]


def _dcg(relevances: list[int], k: int) -> float:
    return sum(rel / math.log2(idx + 2) for idx, rel in enumerate(relevances[:k]))


def _ndcg_at_k(y_true: np.ndarray, y_scores: np.ndarray, k: int = 10) -> float:
    order = np.argsort(-y_scores)
    ranked_rels = [int(y_true[i]) for i in order[:k]]
    ideal_rels = sorted([int(v) for v in y_true], reverse=True)[:k]
    ideal_dcg = _dcg(ideal_rels, k)
    return round(_dcg(ranked_rels, k) / ideal_dcg, 4) if ideal_dcg > 0 else 0.0


def _precision_recall_at_k(y_true: np.ndarray, y_scores: np.ndarray, k: int) -> tuple[float, float]:
    order = np.argsort(-y_scores)[:k]
    hits = sum(int(y_true[i]) for i in order)
    total_pos = max(1, int(np.sum(y_true)))
    return round(hits / max(1, len(order)), 4), round(hits / total_pos, 4)


def _mrr(y_true: np.ndarray, y_scores: np.ndarray) -> float:
    order = np.argsort(-y_scores)
    for rank_idx, i in enumerate(order, start=1):
        if int(y_true[i]) == 1:
            return round(1.0 / rank_idx, 4)
    return 0.0


def extract_opportunity_features(opp: Opportunity) -> list[float]:
    """Leak-free structural features for ML classification/regression (excludes target-derived confidence)."""
    apply_india = (opp.apply_from_india or "").lower()
    intl = (opp.international_eligibility or "").lower()
    wm = (opp.work_mode or "").lower()
    pay = (opp.pay_stipend or "").lower()
    edu = (opp.education_requirement or "").lower()
    skills_len = len([s for s in (opp.required_skills or "").split(",") if s.strip()])
    has_official = 1.0 if (opp.official_description_url or "").startswith("http") else 0.0
    is_remote = 1.0 if "remote" in wm else 0.0
    india_ok = 1.0 if any(k in apply_india for k in ("yes", "india", "worldwide")) else 0.0
    intl_ok = 1.0 if any(k in intl for k in ("worldwide", "international", "india", "remote")) else 0.0
    has_stipend = 1.0 if any(k in pay for k in ("stipend", "paid", "$", "€", "chf", "salary", "travel")) else 0.0
    is_ai_ml = 1.0 if any(k in f"{opp.domain} {opp.title}".lower() for k in ("ai", "ml", "machine learning", "data", "research", "software")) else 0.0
    student_friendly = 1.0 if any(k in edu for k in ("bachelor", "undergraduate", "student", "master")) else 0.0
    return [
        has_official,
        is_remote,
        india_ok,
        intl_ok,
        has_stipend,
        is_ai_ml,
        student_friendly,
        min(10.0, float(skills_len)) / 10.0,
    ]


def mine_skill_demand(companies: list[Company], opportunities: list[Opportunity]) -> dict[str, int]:
    counts: Counter[str] = Counter()
    texts = [
        f"{o.title} {o.domain} {o.required_skills} {o.preferred_skills} {o.why_apply_caveat}".lower()
        for o in opportunities
    ] + [
        f"{c.industry} {c.description} {c.relevant_departments}".lower()
        for c in companies
    ]
    for doc in texts:
        for sk in MINED_SKILL_TERMS:
            if re.search(r"(?<![a-z0-9])" + re.escape(sk) + r"(?![a-z0-9])", doc):
                counts[sk] += 1
    return dict(counts.most_common())


def train_and_evaluate_models(db: Session) -> dict:
    companies = db.query(Company).order_by(Company.id.asc()).all()
    opportunities = db.query(Opportunity).order_by(Opportunity.id.asc()).all()

    if len(companies) < 10 or len(opportunities) < 10:
        raise ValueError("Insufficient database records to train ML models. Import workbook first.")

    # 1. Fit TF-IDF + TruncatedSVD semantic space over all 1,390+ companies & opportunities
    company_docs = [
        f"{c.name} {c.country} {c.industry} {c.description} {c.relevant_departments} {c.funding_stage}"
        for c in companies
    ]
    opp_docs = [
        f"{o.company_name} {o.title} {o.domain} {o.opportunity_type} {o.required_skills} {o.preferred_skills} {o.why_apply_caveat}"
        for o in opportunities
    ]
    corpus = company_docs + opp_docs

    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=3500, min_df=1)
    tfidf_matrix = vectorizer.fit_transform(corpus)

    n_components = min(64, max(8, tfidf_matrix.shape[1] - 1), tfidf_matrix.shape[0] - 1)
    svd = TruncatedSVD(n_components=n_components, random_state=42)
    svd_matrix = svd.fit_transform(tfidf_matrix)

    company_vecs = svd_matrix[: len(companies)]
    opp_vecs = svd_matrix[len(companies) : len(companies) + len(opportunities)]

    # 2. Cluster 1,390+ companies (KMeans + DBSCAN + IsolationForest anomaly detection)
    kmeans = KMeans(n_clusters=10, random_state=42, n_init=10)
    company_clusters = kmeans.fit_predict(company_vecs)

    dbscan = DBSCAN(eps=0.35, min_samples=4, metric="cosine")
    dbscan_labels = dbscan.fit_predict(company_vecs)
    dbscan_clusters = len(set(dbscan_labels) - {-1})
    dbscan_outliers = int(np.sum(dbscan_labels == -1))

    iso_forest = IsolationForest(contamination=0.04, random_state=42)
    anomaly_preds = iso_forest.fit_predict(company_vecs)
    anomaly_count = int(np.sum(anomaly_preds == -1))

    # 3. Leak-free Opportunity Actionability Classifier (LogisticRegression baseline vs RandomForest)
    X_struct = np.array([extract_opportunity_features(o) for o in opportunities], dtype=float)
    X_full = np.hstack([X_struct, opp_vecs[:, : min(16, opp_vecs.shape[1])]])
    y_actionable = np.array([1 if o.is_verified_open else 0 for o in opportunities], dtype=int)

    X_train, X_test, y_train, y_test = train_test_split(
        X_full, y_actionable, test_size=0.25, random_state=42, stratify=y_actionable
    )

    scaler = StandardScaler()
    X_train_sc = scaler.fit_transform(X_train)
    X_test_sc = scaler.transform(X_test)

    baseline_lr = LogisticRegression(max_iter=500, random_state=42)
    baseline_lr.fit(X_train_sc, y_train)
    lr_preds = baseline_lr.predict(X_test_sc)
    lr_probs = baseline_lr.predict_proba(X_test_sc)[:, 1]

    rf_clf = RandomForestClassifier(n_estimators=150, max_depth=8, random_state=42)
    rf_clf.fit(X_train, y_train)
    rf_preds = rf_clf.predict(X_test)
    rf_probs = rf_clf.predict_proba(X_test)[:, 1]

    # 4. Priority Regressor trained on leak-free features against Excel rubric scores / verified targets
    y_scores_target = np.array(
        [
            float(o.excel_score)
            if o.excel_score is not None
            else (82.0 if o.is_verified_open else 48.0)
            for o in opportunities
        ],
        dtype=float,
    )
    Xr_train, Xr_test, yr_train, yr_test = train_test_split(
        X_full, y_scores_target, test_size=0.25, random_state=42
    )
    gbr = GradientBoostingRegressor(n_estimators=120, max_depth=4, random_state=42)
    gbr.fit(Xr_train, yr_train)
    gbr_preds = gbr.predict(Xr_test)
    gbr_mae = round(float(mean_absolute_error(yr_test, gbr_preds)), 3)

    # 5. Mine real skill demand frequencies across the full database
    skill_demand = mine_skill_demand(companies, opportunities)

    p5_rf, r5_rf = _precision_recall_at_k(y_test, rf_probs, 5)
    p10_rf, r10_rf = _precision_recall_at_k(y_test, rf_probs, 10)

    report = {
        "brand": "JOBWITH EZY1",
        "trained_at": datetime.now(UTC).isoformat(),
        "training_corpus": {
            "companies_count": len(companies),
            "opportunities_count": len(opportunities),
            "verified_open_positives": int(np.sum(y_actionable)),
            "unverified_leads_negatives": int(len(y_actionable) - np.sum(y_actionable)),
            "tfidf_vocabulary_size": len(vectorizer.vocabulary_),
            "svd_dimensions": int(n_components),
            "svd_explained_variance_ratio": round(float(np.sum(svd.explained_variance_ratio_)), 4),
        },
        "clustering_and_anomaly_detection": {
            "kmeans_clusters": 10,
            "largest_cluster_size": int(np.max(np.bincount(company_clusters))),
            "dbscan_dense_clusters": dbscan_clusters,
            "dbscan_noise_leads": dbscan_outliers,
            "isolation_forest_flagged_anomalies": anomaly_count,
        },
        "classification_evaluation_heldout": {
            "leakage_free_features": True,
            "test_samples": int(len(y_test)),
            "baseline_logistic_regression": {
                "accuracy": round(float(accuracy_score(y_test, lr_preds)), 4),
                "precision": round(float(precision_score(y_test, lr_preds, zero_division=0)), 4),
                "recall": round(float(recall_score(y_test, lr_preds, zero_division=0)), 4),
                "f1": round(float(f1_score(y_test, lr_preds, zero_division=0)), 4),
                "ndcg_at_10": _ndcg_at_k(y_test, lr_probs, 10),
                "mrr": _mrr(y_test, lr_probs),
            },
            "random_forest_model": {
                "accuracy": round(float(accuracy_score(y_test, rf_preds)), 4),
                "precision": round(float(precision_score(y_test, rf_preds, zero_division=0)), 4),
                "recall": round(float(recall_score(y_test, rf_preds, zero_division=0)), 4),
                "f1": round(float(f1_score(y_test, rf_preds, zero_division=0)), 4),
                "precision_at_5": p5_rf,
                "recall_at_5": r5_rf,
                "precision_at_10": p10_rf,
                "recall_at_10": r10_rf,
                "ndcg_at_10": _ndcg_at_k(y_test, rf_probs, 10),
                "mrr": _mrr(y_test, rf_probs),
            },
        },
        "ranking_regressor_heldout": {
            "model": "GradientBoostingRegressor",
            "mae_points_out_of_100": gbr_mae,
        },
        "top_mined_skills": dict(list(skill_demand.items())[:15]),
        "notes": (
            "Leak-free 75/25 stratified held-out split on imported database records (verification_confidence excluded from inputs). "
            "Scores represent relevance/actionability rankings, not hiring probabilities."
        ),
    }

    bundle = {
        "vectorizer": vectorizer,
        "svd": svd,
        "scaler": scaler,
        "baseline_lr": baseline_lr,
        "rf_clf": rf_clf,
        "gbr": gbr,
        "kmeans": kmeans,
        "iso_forest": iso_forest,
        "skill_demand": skill_demand,
        "report": report,
    }
    joblib.dump(bundle, BUNDLE_PATH)
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def load_ml_bundle() -> dict | None:
    target = BUNDLE_PATH if BUNDLE_PATH.exists() else BUNDLED_BUNDLE_PATH
    if not target.exists():
        return None
    try:
        return joblib.load(target)
    except Exception:
        return None


def get_evaluation_report() -> dict | None:
    target = REPORT_PATH if REPORT_PATH.exists() else BUNDLED_REPORT_PATH
    if target.exists():
        try:
            return json.loads(target.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None
