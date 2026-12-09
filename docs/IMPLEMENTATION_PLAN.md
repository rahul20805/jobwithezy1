# JOBWITH EZY1 — Phased Implementation Plan

## Phase 1 (Current Deliverable)
**Goal:** Architecture, Git repository, normalized database & migrations, secure authentication & RBAC, and complete 24-sheet Excel ingestion with canonical entity resolution.
- [x] Inspect all 24 worksheets of `international_tech_opportunities_cumulative_batch_04.xlsx`
- [x] Architecture, ER diagram, database schema, security/privacy, and decision log documentation
- [ ] Initialize Git repository (`.gitignore`, `.env.example`, structured repo)
- [ ] Normalized SQLAlchemy schema + Alembic migration configuration + automated schema migration runner
- [ ] Full 11-role RBAC authentication (`register`, `verify-email`, `login`, `logout`, `password-reset`, `me`, `export`, `delete-account`), consent records & audit logs
- [ ] Idempotent 24-sheet workbook ETL + CSV/JSON import & export endpoints + `ingestion_runs` + `company_aliases` + `company_sources` + `job_verification`
- [ ] Docker Compose (`postgres` pgvector, `redis`, `backend`, `frontend`) & GitHub Actions CI workflow
- [ ] Branded **JOBWITH EZY1** frontend pages for Auth, Settings/Privacy, Dashboard, Companies, Opportunities, Startups, Skills Optimizer, and CRM Tracker
- [ ] Automated pytest suite + Next.js production build verification

## Phases 2–8 Roadmap
- **Phase 2:** Dedicated company profile pages (`/companies/[id]`), company comparison, bookmarks/follows, full Kanban drag-and-drop CRM, calendar reminders.
- **Phase 3:** Automated Greenhouse, Lever, and Ashby job-board adapters, scheduled Celery workers, multilingual extraction, and live link/status verification checks.
- **Phase 4:** Sentence-BERT (`pgvector`) hybrid lexical + vector retrieval, cross-encoder reranking, spaCy NER résumé parsing, and Precision@K / NDCG@K evaluation harness.
- **Phase 5:** LangGraph supervised multi-agent orchestrator, prompt-injection sanitization, and citation-grounded RAG career assistant.
- **Phase 6:** Expanded mathematical optimization (multi-objective salary/location/growth + skill assessment verification) and optional voice mock interviews.
- **Phase 7:** Human-approved outreach delivery (authorized Gmail/SMTP) and authorized ATS submission integrations.
- **Phase 8:** Employer/recruiter marketplace, university cohorts, billing, fairness auditing, and horizontal scaling.
