from __future__ import annotations

from collections import defaultdict, deque
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from sqlalchemy.orm import Session

from ..ml.trainer import load_ml_bundle, mine_skill_demand
from ..models import Company, Opportunity

LEARNING_MODULES = [
    {
        "id": "python_data",
        "title": "NumPy, Pandas & Data Preprocessing",
        "skill": "pandas",
        "hours": 10.0,
        "benefit": 16.0,
        "prereqs": [],
        "milestone": "Clean & profile an international opportunity dataset with reproducible notebooks.",
    },
    {
        "id": "prob_stats",
        "title": "Probability, Regression & Classification Foundations",
        "skill": "statistics",
        "hours": 12.0,
        "benefit": 18.0,
        "prereqs": [],
        "milestone": "Implement calibrated logistic regression & cross-validation from scratch.",
    },
    {
        "id": "sklearn_eval",
        "title": "Scikit-Learn, XGBoost & Model Evaluation",
        "skill": "scikit-learn",
        "hours": 14.0,
        "benefit": 22.0,
        "prereqs": ["python_data", "prob_stats"],
        "milestone": "Train & benchmark a learning-to-rank candidate-job scoring model.",
    },
    {
        "id": "pytorch_nn",
        "title": "PyTorch & Deep Neural Networks",
        "skill": "pytorch",
        "hours": 18.0,
        "benefit": 26.0,
        "prereqs": ["sklearn_eval"],
        "milestone": "Build a two-tower embedding retrieval model in PyTorch.",
    },
    {
        "id": "transformers_rag",
        "title": "Transformers, Embeddings & RAG Systems",
        "skill": "rag",
        "hours": 16.0,
        "benefit": 28.0,
        "prereqs": ["pytorch_nn"],
        "milestone": "Deploy a grounded RAG career assistant with citation verification.",
    },
    {
        "id": "mlops_deploy",
        "title": "Model Deployment, FastAPI & Docker MLOps",
        "skill": "mlops",
        "hours": 12.0,
        "benefit": 20.0,
        "prereqs": ["sklearn_eval"],
        "milestone": "Containerize and benchmark an inference API with latency telemetry.",
    },
    {
        "id": "systems_cpp",
        "title": "Algorithms, Systems & C++ Performance",
        "skill": "algorithms",
        "hours": 14.0,
        "benefit": 19.0,
        "prereqs": [],
        "milestone": "Optimize vector similarity search and graph shortest-path routines.",
    },
    {
        "id": "portfolio_ship",
        "title": "End-to-End Portfolio Project & Technical Writeup",
        "skill": "portfolio",
        "hours": 10.0,
        "benefit": 24.0,
        "prereqs": ["transformers_rag", "mlops_deploy"],
        "milestone": "Publish open-source GitHub repo with evaluation metrics for founder outreach.",
    },
]


def _topological_sort(modules: list[dict]) -> list[dict]:
    by_id = {m["id"]: m for m in modules}
    in_deg = {m["id"]: 0 for m in modules}
    children: dict[str, list[str]] = defaultdict(list)

    for m in modules:
        for p in m["prereqs"]:
            if p in by_id:
                in_deg[m["id"]] += 1
                children[p].append(m["id"])

    q = deque([mid for mid, deg in in_deg.items() if deg == 0])
    ordered: list[dict] = []
    while q:
        curr = q.popleft()
        ordered.append(by_id[curr])
        for nxt in children[curr]:
            in_deg[nxt] -= 1
            if in_deg[nxt] == 0:
                q.append(nxt)

    if len(ordered) < len(modules):
        seen = {m["id"] for m in ordered}
        ordered.extend(m for m in modules if m["id"] not in seen)
    return ordered


def optimize_learning_roadmap(
    target_role: str,
    daily_hours: float,
    weeks: int,
    current_skills: list[str],
    db: Session | None = None,
) -> dict:
    total_budget = round(daily_hours * 7.0 * weeks, 1)
    skill_set = {s.strip().lower() for s in current_skills if s.strip()}

    # Load empirically mined skill demand counts from the trained ML bundle or live DB
    bundle = load_ml_bundle()
    skill_demand: dict[str, int] = bundle.get("skill_demand", {}) if bundle else {}
    if not skill_demand and db is not None:
        skill_demand = mine_skill_demand(db.query(Company).all(), db.query(Opportunity).all())
    max_demand = max(skill_demand.values()) if skill_demand else 1

    # Mark already mastered modules (zero additional time needed, prerequisite satisfied)
    mastered_ids: set[str] = set()
    for m in LEARNING_MODULES:
        if m["skill"] in skill_set or (m["skill"] == "statistics" and "mathematics" in skill_set):
            mastered_ids.add(m["id"])

    active_modules = [m for m in LEARNING_MODULES if m["id"] not in mastered_ids]
    n = len(active_modules)
    if n == 0:
        return {
            "target_role": target_role,
            "total_budget_hours": total_budget,
            "allocated_hours": 0.0,
            "total_career_benefit": 0.0,
            "projected_match_boost": 0.0,
            "mastered_modules": [m["title"] for m in LEARNING_MODULES],
            "selected_roadmap": [],
            "optimization_method": "Scipy MILP (0-1 Knapsack with Prerequisite DAG & Topological Sort)",
        }

    idx_map = {m["id"]: i for i, m in enumerate(active_modules)}

    # Objective: maximize sum(w_j * x_j) -> minimize -sum(w_j * x_j)
    role_low = target_role.lower()
    weights = []
    hours = []
    for m in active_modules:
        demand_count = int(skill_demand.get(m["skill"], 0))
        market_multiplier = 1.0 + (0.35 * (demand_count / max(1, max_demand)))
        w = float(m["benefit"]) * market_multiplier
        if "research" in role_low and m["id"] in ("pytorch_nn", "transformers_rag", "systems_cpp"):
            w *= 1.15
        elif "full" in role_low and m["id"] in ("mlops_deploy", "portfolio_ship"):
            w *= 1.2
        weights.append(-w)
        hours.append(float(m["hours"]))

    c = np.array(weights, dtype=float)
    integrality = np.ones(n, dtype=int)
    bounds = Bounds(lb=np.zeros(n), ub=np.ones(n))

    rows = [hours]
    lbs = [-np.inf]
    ubs = [total_budget]

    # Prerequisite constraints: x_j - x_prereq <= 0
    for m in active_modules:
        j = idx_map[m["id"]]
        for prereq in m["prereqs"]:
            if prereq in idx_map:
                p_idx = idx_map[prereq]
                row = [0.0] * n
                row[j] = 1.0
                row[p_idx] = -1.0
                rows.append(row)
                lbs.append(-np.inf)
                ubs.append(0.0)

    constraints = LinearConstraint(np.array(rows, dtype=float), lb=np.array(lbs), ub=np.array(ubs))
    res = milp(c=c, integrality=integrality, bounds=bounds, constraints=constraints)

    selected = []
    if res.success and res.x is not None:
        for i, val in enumerate(res.x):
            if val > 0.5:
                selected.append(active_modules[i])

    ordered_selected = _topological_sort(selected)
    allocated = round(sum(m["hours"] for m in ordered_selected), 1)
    total_benefit = round(sum(-weights[idx_map[m["id"]]] for m in ordered_selected), 1)
    projected_boost = round(min(32.0, total_benefit * 0.24), 1)

    return {
        "target_role": target_role,
        "total_budget_hours": total_budget,
        "allocated_hours": allocated,
        "total_career_benefit": total_benefit,
        "projected_match_boost": projected_boost,
        "mastered_modules": [m["title"] for m in LEARNING_MODULES if m["id"] in mastered_ids],
        "selected_roadmap": [
            {
                "step": idx + 1,
                "id": m["id"],
                "title": m["title"],
                "skill_unlocked": m["skill"],
                "hours": m["hours"],
                "career_benefit": round(-weights[idx_map[m["id"]]], 1),
                "market_demand_mentions": int(skill_demand.get(m["skill"], 0)),
                "prereqs": m["prereqs"],
                "milestone": m["milestone"],
            }
            for idx, m in enumerate(ordered_selected)
        ],
        "optimization_method": "Scipy MILP (0-1 Knapsack with Empirical Market Weights, Prerequisite DAG & Kahn Topological Sort)",
    }
