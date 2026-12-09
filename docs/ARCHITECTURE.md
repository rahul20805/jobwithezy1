# JOBWITH EZY1 — System Architecture

> **Startup Name:** JOBWITH EZY1  
> **Scope:** Global AI-powered Career, Recruitment, Verification & Skill Development SaaS Platform

## 1. High-Level System Architecture

```mermaid
flowchart TD
    User["Candidates · Recruiters · Founders · Admins"] --> Web["Next.js 15 + TypeScript + Tailwind UI"]
    Web -->|"HTTPS / REST + Bearer JWT"| API["FastAPI API Gateway & RBAC"]

    subgraph CoreServices["Backend Core Services (Phase 1+)"]
        Auth["Auth & Session Service (PBKDF2 / JWT / RBAC)"]
        ETL["24-Sheet Excel / CSV / JSON Ingestion Engine"]
        Dedupe["Canonical Entity Resolution & Alias Deduplicator"]
        Match["2-Stage Eligibility & Matching Engine (TF-IDF / Cosine)"]
        Opt["MILP Skill-to-Career Optimizer (SciPy + Topological DAG)"]
        CV["Résumé Parser & Integrity Guard"]
        Audit["Audit Log & Consent Manager"]
    end

    API --> Auth
    API --> ETL
    API --> Match
    API --> Opt
    API --> CV
    API --> Audit
    ETL --> Dedupe

    subgraph DataLayer["Data & Infrastructure Layer"]
        DB["PostgreSQL + pgvector (or SQLite local dev)"]
        Redis["Redis Queue & Cache (Celery workers)"]
        Storage["Encrypted Object Storage (Resumes / Exports)"]
    end

    Auth --> DB
    Dedupe --> DB
    Match --> DB
    Audit --> DB
    CV --> Storage
    ETL --> Redis
```

## 2. Workbook-to-Platform Mapping (24 Sheets)

| # | Workbook Worksheet | Target Relational Tables | Platform Module |
|---|---|---|---|
| 1 | `Master Company Database` | `companies`, `company_aliases`, `company_sources`, `industries`, `countries` | Global Company Explorer |
| 2 | `Active Internships` | `jobs`, `job_skills`, `job_locations`, `job_eligibility`, `job_verification` | Verified Internship Finder |
| 3 | `Entry-Level Jobs` | `jobs`, `job_skills`, `job_locations`, `job_eligibility`, `job_verification` | Graduate & Fresher Jobs |
| 4 | `Remote Worldwide Opportunities` | `jobs`, `job_locations`, `job_eligibility` | Location-Aware Remote Finder |
| 5 | `Visa-Sponsored Opportunities` | `jobs`, `job_eligibility`, `job_verification` | Relocation & Visa Finder |
| 6 | `HR and Recruiter Contacts` | `professional_contacts`, `contact_sources` | Recruitment Directory |
| 7 | `CEO CTO Founder Contacts` | `professional_contacts`, `contact_sources` | Founder Outreach Directory |
| 8 | `Hidden Job Market` | `jobs` (`is_verified_open=false`, `status='Speculative / Hidden Signal'`) | Hidden Market Intelligence |
| 9 | `Research Internships` | `jobs`, `job_verification` | Academic & Industrial Research |
| 10 | `Recently Funded Startups` | `funding_rounds`, `companies`, `jobs` | Startup Growth Intelligence |
| 11 | `Country-Wise Job Portals` | `country_portals`, `countries` | Country Discovery Portals |
| 12 | `Open Speculative Applications` | `jobs` (`status='Speculative outreach'`) | Speculative Proposal Routes |
| 13 | `Top 100 High-Priority Opps` | `jobs` (merged + deduplicated with sheet provenance) | Personalized High-Priority Feed |
| 14 | `Application Tracker` | `applications`, `application_events` | Application Tracking CRM |
| 15 | `Research Sources Verification` | `verification_logs`, `job_verification` | Evidence & Audit Engine |
| 16 | `Outreach Templates` | `outreach_leads` / `outreach_drafts` | Approved Outreach Templates |
| 17 | `Pending and Future Leads` | `jobs` (`status='Upcoming'`) | Future Opportunity Alerts |
| 18 | `Batch 2 Coverage` | `coverage_metrics` | Country Research Analytics |
| 19 | `Batch 3 Coverage` | `coverage_metrics` | Global Expansion Analytics |
| 20 | `Batch 3 Role Evidence` | `jobs`, `verification_logs` | Role Evidence Verification |
| 21 | `Batch 4 Startup Outreach` | `outreach_leads`, `companies`, `funding_rounds` | Small-Team Startup Discovery |
| 22 | `Batch 4 India Remote Screen` | `jobs`, `job_eligibility` | India Remote Eligibility Engine |
| 23 | `Batch 4 Founder Evidence` | `professional_contacts`, `contact_sources` | Verified Founder Evidence |
| 24 | `Batch 4 Coverage` | `coverage_metrics` | Admin Coverage Dashboard |

## 3. Core Architectural Principles
1. **Truthful Verification Separation**: 1,390 Master Company Database records are stored as discovery leads—never inflated into active job postings.
2. **Deterministic Eligibility Before Ranking**: Stage 1 checks geography, work authorization, graduation timing, and vacancy status (`Eligible`, `Unclear`, `Ineligible`) before Stage 2 scoring.
3. **Provenance & Auditability**: Every imported row links to an `ingestion_runs` batch ID and preserves source URLs, verification timestamps, and original labels.
4. **Human-in-the-Loop Consequential Actions**: Outreach messages and applications require explicit user review and approval.
