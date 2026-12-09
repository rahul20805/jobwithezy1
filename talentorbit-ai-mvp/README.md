# TalentOrbit AI — local MVP

A privacy-first, source-aware career platform prototype. It is deliberately designed to preserve uncertainty: imported items remain `lead`, `unknown`, or `verified_active` exactly as supplied. It does not scrape sites, send applications, or invent vacancies.

## Run on Windows

```powershell
cd talentorbit
python -m unittest -v
$env:TALENTORBIT_SECRET = "replace-with-a-long-random-secret"
python app.py
```

Open http://127.0.0.1:8000, register an account, paste your résumé text into Profile, then import a CSV export of the Batch 4 Excel workbook.

## Importing the Batch 4 workbook

The referenced `international_tech_opportunities_cumulative_batch_04.xlsx` was not available in this workspace. In Excel, save the opportunity worksheet as **CSV UTF-8**, preserving this minimum header:

```csv
company,title,status,source_url,provenance
```

Useful optional headers are `country,domain,website,careers_url,verification_status,verified_at,category,remote,india_eligible,application_url,stipend,deadline,evidence,required_skills`. Do not turn leads into verified vacancies unless the source evidence has actually been checked.

## Docker

```powershell
cd talentorbit
docker compose up --build
```

## Included MVP features

- local multi-user registration and PBKDF2 password hashing; signed session cookies
- profile and résumé-text skill extraction (no résumé files leave the machine)
- company/opportunity importer with provenance, evidence, eligibility, and status fields
- search/filter, eligibility-aware content-based recommendations, and explicit skill gaps
- personal application tracker and truthful, user-editable outreach drafts
- optional AI is intentionally not enabled by default; an external LLM should only receive user-consented, source-grounded data and must never fabricate eligibility or accomplishments.

## Limits before production

This is a single-process SQLite local MVP, not a hosted service. Add CSRF protection, a production session store, rate limiting, database migrations, secure file-upload/PDF parsing, email verification/reset, role-based admin review, audit trails, consent controls, and an independently validated data-refresh pipeline before public deployment. The CSV form is intentionally used instead of direct `.xlsx` upload to avoid adding a dependency; it preserves supplied content but cannot retain Excel styles/formulas.
