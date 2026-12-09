# JOBWITH EZY1 — Normalized Database Schema & ER Diagram

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o| profiles : has
    users ||--o{ education : has
    users ||--o{ experiences : has
    users ||--o{ user_skills : possesses
    users ||--o{ resumes : uploads
    users ||--o{ applications : submits
    users ||--o{ outreach_drafts : drafts
    users ||--o{ consent_records : grants
    users ||--o{ audit_logs : generates

    skills ||--o{ user_skills : referenced_in
    skills ||--o{ job_skills : required_by

    countries ||--o{ companies : hosts
    industries ||--o{ companies : categorizes
    companies ||--o{ company_aliases : resolved_via
    companies ||--o{ company_sources : sourced_from
    companies ||--o{ funding_rounds : raises
    companies ||--o{ professional_contacts : employs
    companies ||--o{ jobs : posts

    professional_contacts ||--o{ contact_sources : evidenced_by

    jobs ||--o{ job_skills : requires
    jobs ||--o{ job_locations : located_in
    jobs ||--o| job_eligibility : gated_by
    jobs ||--o| job_verification : verified_by
    jobs ||--o{ applications : receives

    applications ||--o{ application_events : tracks
    resumes ||--o{ resume_versions : versions
    outreach_drafts ||--o{ outreach_events : logs
```

## 2. Core Table Groups (Phase 1)

### Accounts, Profiling & Compliance
- `users`: `id`, `email` (unique), `password_hash`, `full_name`, `role` (11 supported roles), `is_active`, `email_verified`, `verification_token`, `reset_token`, `reset_token_expires_at`, `oauth_provider`, `created_at`
- `profiles`: `id`, `user_id` (FK unique), `career_level`, `preferred_occupations`, `preferred_industries`, `country_of_residence`, `work_authorization`, `relocation_preference`, `visa_sponsorship_required`, `work_preference`, `career_objective`, `graduation_year`, `daily_learning_hours`, `expected_stipend_monthly_usd`, `languages_csv`, `github_url`, `linkedin_url`, `portfolio_url`, `resume_text`, `updated_at`
- `education`: `id`, `user_id` (FK), `institution`, `degree`, `specialization`, `graduation_year`, `gpa_or_grade`
- `experiences`: `id`, `user_id` (FK), `organization`, `title`, `experience_type`, `start_date`, `end_date`, `description`
- `skills` & `user_skills`: canonical skill taxonomy + per-user proficiency & verification source (`self_reported`, `resume_extracted`, `assessed`)
- `resumes` & `resume_versions`: uploaded/parsed résumé storage with SHA-256 hash & tailored version snapshots
- `consent_records` & `audit_logs`: explicit user consent flags (AI training opt-in, email notifications) and immutable security/data events

### Taxonomy & Canonical Company Intelligence
- `countries`, `industries`, `occupations`
- `companies`: canonical organization record (`id`, `canonical_key`, `name`, `normalized_name`, `domain`, `country_id`, `industry_id`, `verification_tier`, `duplicate_status`, `is_recently_funded`, `yc_cohort`, etc.)
- `company_aliases`: canonical fuzzy/normalized aliases (`company_id`, `alias_name`, `normalized_alias`, `match_method`, `confidence`)
- `company_sources`: provenance URLs and batch timestamps (`company_id`, `source_url`, `source_sheet`, `ingestion_run_id`, `verified_at`)
- `funding_rounds`: reported funding stages, amounts, dates, and caveats

### Contacts, Opportunities & Verification
- `professional_contacts` & `contact_sources`: HR, recruiter, and founder public channels with evidence caveats
- `jobs`: unified opportunities & signal leads (`id`, `company_id`, `title`, `employment_type`, `domain`, `source_sheet`, `status`, `is_verified_open`, `canonical_dedupe_key`)
- `job_skills`, `job_locations`, `job_eligibility`, `job_verification`: normalized skill requirements, permitted remote/on-site locations, hard eligibility flags (`apply_from_india`, `before_graduation`, `visa_relocation`), and verification timestamps/evidence
- `verification_logs`, `ingestion_runs`, `country_portals`, `coverage_metrics`, `outreach_leads`

### Applications & Outreach
- `applications` & `application_events`: per-user CRM pipeline (`Discovered`, `Saved`, `Preparing application`, `Applied`, `Recruiter contacted`, `Follow-up scheduled`, `Assessment`, `Interview`, `Offer`, `Rejected`, `Withdrawn`) with immutable stage transition events
- `outreach_drafts` & `outreach_events`: approval-gated outreach records
