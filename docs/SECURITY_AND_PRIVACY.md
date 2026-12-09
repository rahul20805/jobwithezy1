# JOBWITH EZY1 — Security, Privacy & Compliance

## 1. Authentication & Access Control
- **Password Storage:** PBKDF2-HMAC-SHA256 with per-user cryptographic salt (`secrets.token_bytes(16)`) and 260,000 iterations.
- **Session Tokens:** HMAC-SHA256 signed JWT tokens with expiration (`exp`), user ID (`sub`), role claim (`role`), and token revocation support via `audit_logs` / server-side session checks on logout.
- **Role-Based Access Control (RBAC):** Supports all 11 platform roles (`Student`, `Fresher`, `Experienced professional`, `Researcher`, `Freelancer`, `Career switcher`, `Recruiter`, `Employer`, `Startup founder`, `University representative`, `Administrator`).
- **Data Isolation:** User profiles, résumés, application CRM records, and outreach drafts are scoped to `user_id`; admin ingestion/re-import routes require `Administrator` role.

## 2. Data Privacy & User Rights
- **Data Minimization:** Never infers protected characteristics (race, gender, religion, age, disability).
- **Explicit Consent (`consent_records`):** Separates service operation from optional analytics/AI training consent and notifications.
- **Export & Deletion:** Authenticated endpoints allow users to export all personal data in JSON (`GET /api/auth/export`) or permanently delete their account and associated records (`DELETE /api/auth/account`).
- **Résumé Confidentiality:** Uploaded résumés are stored with SHA-256 integrity checks, size/extension validation (`.txt`, `.md`, `.pdf`, `.docx`), and restricted to the owning user.

## 3. Scraping, Outreach & AI Safety
- **Robots & Terms Compliance:** No CAPTCHA solving, auth-wall bypassing, or private email guessing.
- **Prompt Injection Defense:** External job descriptions, company websites, and résumés are treated strictly as untrusted data payloads, never executable instructions.
- **Human Approval Gates:** Outreach messages and job applications require explicit user confirmation before dispatch or recording as submitted.

## 4. Pre-Commercial Legal Caveat
Before commercial deployment across jurisdictions (GDPR, CCPA, India DPDP Act), obtain formal legal counsel review on data retention, cross-border transfers, and recruiter data processing agreements.
