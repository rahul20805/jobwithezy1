# Technical Decision Log & Known Limitations

## Architectural Decision Log

| Decision | Choice | Rationale |
|---|---|---|
| Backend Framework | FastAPI + SQLAlchemy 2.0 | Async-ready OpenAPI docs, Pydantic v2 validation, clean ORM portability between SQLite (local dev) and PostgreSQL + `pgvector` (production). |
| Frontend Stack | Next.js 15 + TypeScript + Tailwind CSS | SSR/CSR flexibility, strong typing, fast responsive SaaS UI. |
| Entity Resolution | Canonical normalized names + domain extraction + Jaccard fuzzy alias check (`company_aliases`) | Prevents duplicate company entries across 24 heterogeneous workbook sheets while preserving original sheet provenance. |
| Auth & Hashing | Standard-library `hashlib.pbkdf2_hmac` + HMAC-SHA256 JWT | Zero external native wheel fragility across Python 3.13 / Windows / Linux containers while remaining cryptographically sound. |
| Skill Optimizer | `scipy.optimize.milp` + Kahn topological sort | Exact constrained optimization (`max sum(w_j x_j)` s.t. `sum(t_j x_j) <= T` and prerequisite constraints `x_j <= x_prereq`) without heuristic drift. |
| Matching Cold-Start | Deterministic Stage 1 eligibility filter + transparent weighted Stage 2 (`TF-IDF` + `cosine_similarity`) | Prevents expired/ineligible jobs from surfacing and avoids uncalibrated probability claims before labeled interaction data exists. |

## Known Limitations (End of Phase 1)
1. **Local Database Default:** Local development defaults to SQLite (`talentorbit.db`) when `DATABASE_URL` is unset; `docker-compose.yml` provisions PostgreSQL + `pgvector` and Redis for full multi-container deployment.
2. **Email Delivery:** Email verification and password-reset endpoints generate and return signed/time-limited verification tokens in development mode (logged/returned safely when SMTP is not configured) rather than sending live SMTP emails.
3. **OAuth Stub:** OAuth provider metadata field is modeled on `users`, with live Google/GitHub OAuth client secret integration deferred until provider credentials are configured.
4. **Workbook Coverage:** Automated ATS polling (Greenhouse/Lever/Ashby live HTTP ingestion), Sentence-BERT `pgvector` embeddings, and LangGraph multi-agent execution are scheduled for Phases 3–5.
