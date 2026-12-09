# Deployment Guide — JOBWITH EZY1 (`job.ezy1.site`)

## 1. Frontend Deployment on Vercel (`job.ezy1.site`)
1. Authenticate Vercel CLI locally (`vercel login`) or import the GitHub repository (`rahul20805/jobwithezy1`) in the Vercel Dashboard.
2. Set **Root Directory** to `frontend`.
3. Set Environment Variable:
   - `NEXT_PUBLIC_API_BASE` = `https://<your-backend-host>` (for example, your Render/Railway/Cloud Run FastAPI URL).
4. Deploy:
   ```powershell
   cd frontend
   vercel --prod
   ```
5. Attach custom domain **`job.ezy1.site`** in Vercel Project -> **Settings -> Domains**, and configure your DNS provider (`ezy1.site`) with the CNAME record Vercel displays (typically `cname.vercel-dns.com` for subdomain `job`).

## 2. Backend API Deployment (FastAPI + ML Bundle + 24-Sheet Workbook)
Deploy the Dockerized FastAPI backend using `render.yaml` (Render) or `backend/Dockerfile` (Railway / Fly.io / Google Cloud Run):
- Set `DATABASE_URL` to your managed PostgreSQL (`pgvector`) connection string.
- Set `JWT_SECRET` to a strong random secret.
- Set `CORS_ORIGINS=https://job.ezy1.site,https://www.job.ezy1.site`.
- On startup, the backend runs schema migrations, ingests `international_tech_opportunities_cumulative_batch_04.xlsx`, and trains/loads the ML bundle automatically.
