from pathlib import Path
import sys
import uuid

from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.main import app  # noqa: E402


def test_phase1_full_platform_and_auth():
    with TestClient(app) as client:
        # 1. Health & Phase 1 brand check
        r = client.get("/api/health")
        assert r.status_code == 200
        data = r.json()
        assert data["brand"] == "JOBWITH EZY1"
        assert data["companies_loaded"] >= 1390
        assert data["opportunities_loaded"] > 100
        assert len(data["supported_roles"]) == 11

        # 2. Analytics overview (provenance, aliases, transparent verified vs lead split)
        ov = client.get("/api/analytics/overview")
        assert ov.status_code == 200
        counts = ov.json()["counts"]
        assert counts["master_company_leads"] >= 1390
        assert counts["company_aliases"] >= 1390
        assert counts["company_sources"] >= 1390
        assert counts["verified_open_opportunities"] > 0
        assert counts["verified_open_opportunities"] < counts["master_company_leads"]
        assert counts["country_portals"] == 53
        assert counts["verification_logs"] == 206

        # 3. User Registration, Email Verification, Login, Password Reset & RBAC
        test_email = f"student_{uuid.uuid4().hex[:8]}@example.com"
        reg = client.post(
            "/api/auth/register",
            json={
                "email": test_email,
                "password": "StrongPassword123!",
                "full_name": "Test Student",
                "role": "Student",
                "consent_service_terms": True,
                "consent_ai_training": False,
            },
        )
        assert reg.status_code == 200
        reg_data = reg.json()
        user_token = reg_data["access_token"]
        ver_token = reg_data["verification_token_dev_only"]
        headers = {"Authorization": f"Bearer {user_token}"}

        ver = client.post("/api/auth/verify-email", json={"token": ver_token})
        assert ver.status_code == 200
        assert ver.json()["verified"] is True

        # Non-admin blocked from admin routes (RBAC)
        forbidden = client.get("/api/admin/ingestion-runs", headers=headers)
        assert forbidden.status_code == 403

        # Admin login allowed on admin routes
        admin_login = client.post(
            "/api/auth/login",
            json={"email": "admin@jobwithezy1.ai", "password": "Admin@JobWithEzy1!"},
        )
        assert admin_login.status_code == 200
        admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
        runs = client.get("/api/admin/ingestion-runs", headers=admin_headers)
        assert runs.status_code == 200
        assert len(runs.json()["items"]) >= 1

        csv_export = client.get("/api/admin/export/companies.csv", headers=admin_headers)
        assert csv_export.status_code == 200
        assert "canonical_key" in csv_export.text

        # TalentOrbit CSV compatibility import (preserves lead & unknown statuses)
        csv_imp = client.post(
            "/api/admin/import-csv",
            headers=admin_headers,
            files={
                "file": (
                    "to_sample.csv",
                    b"company,title,status,india_eligible,source_url,required_skills\nTalentOrbitSeedLab,Research Intern,lead,unknown,https://example.org,python, pytorch\n",
                    "text/csv",
                )
            },
        )
        assert csv_imp.status_code == 200
        assert csv_imp.json()["status"] == "imported"

        # ML Pipeline training & held-out evaluation metrics
        ml_res = client.post("/api/ml/train")
        assert ml_res.status_code == 200
        ml_data = ml_res.json()
        assert ml_data["training_corpus"]["companies_count"] >= 1390
        assert ml_data["classification_evaluation_heldout"]["random_forest_model"]["ndcg_at_10"] >= 0.0
        assert ml_data["clustering_and_anomaly_detection"]["kmeans_clusters"] == 10

        # 4. Secure Resume Upload (both unauthenticated guest & authenticated user) + SHA-256 verification
        guest_up = client.post(
            "/api/resumes/upload",
            files={"file": ("guest_cv.txt", b"Python, SQL, Pandas, Machine Learning, Statistics", "text/plain")},
        )
        assert guest_up.status_code == 200
        assert guest_up.json()["text_extracted"] is True
        assert guest_up.json()["saved_to_account"] is False

        up = client.post(
            "/api/resumes/upload",
            headers=headers,
            files={"file": ("cv.txt", b"Python, C++, SQL, Linear Algebra, PyTorch, Machine Learning", "text/plain")},
        )
        assert up.status_code == 200
        assert up.json()["text_extracted"] is True
        assert up.json()["saved_to_account"] is True
        assert len(up.json()["sha256_hash"]) == 64

        # 5. Consent update & Data Export
        consent_res = client.post(
            "/api/auth/consent",
            headers=headers,
            json={"consent_type": "ai_training", "granted": True},
        )
        assert consent_res.status_code == 200
        exp = client.get("/api/auth/export", headers=headers)
        assert exp.status_code == 200
        assert exp.json()["user"]["email"] == test_email

        # 6. Companies & Opportunities Stage 1 + Stage 2 matching + Phase 2 Detail/Follow/Compare/Bookmark/Notifications
        comp = client.get("/api/companies?q=1Password&limit=10")
        assert comp.status_code == 200
        assert comp.json()["total"] >= 1
        cid1 = comp.json()["items"][0]["id"]

        comp_detail = client.get(f"/api/companies/{cid1}", headers=headers)
        assert comp_detail.status_code == 200
        assert comp_detail.json()["name"]

        comp_cmp = client.get("/api/companies/compare?ids=1,2")
        assert comp_cmp.status_code == 200
        assert len(comp_cmp.json()["items"]) == 2

        follow_res = client.post(f"/api/companies/{cid1}/follow", headers=headers)
        assert follow_res.status_code == 200 and follow_res.json()["following"] is True

        opps = client.get("/api/opportunities?verified_only=true&limit=15", headers=headers)
        assert opps.status_code == 200
        items = opps.json()["items"]
        assert len(items) > 0
        first = items[0]
        oid = first["id"]

        opp_detail = client.get(f"/api/opportunities/{oid}", headers=headers)
        assert opp_detail.status_code == 200
        assert "score_breakdown" in opp_detail.json()

        save_opp = client.post(f"/api/opportunities/{oid}/save", headers=headers)
        assert save_opp.status_code == 200 and save_opp.json()["saved"] is True
        saved_list = client.get("/api/opportunities/saved/list", headers=headers)
        assert saved_list.status_code == 200 and oid in saved_list.json()["ids"]

        gen_alerts = client.post("/api/notifications/generate-alerts", headers=headers)
        assert gen_alerts.status_code == 200
        notifs = client.get("/api/notifications", headers=headers)
        assert notifs.status_code == 200 and len(notifs.json()["items"]) >= 1

        an_res = client.get("/api/applications/analytics", headers=headers)
        assert an_res.status_code == 200 and len(an_res.json()["stages"]) == 11
        assert first["eligibility_status"] in ("eligible", "unclear", "ineligible")
        bd = first["score_breakdown"]
        expected_s = round(
            0.35 * bd["K_technical_skills"]
            + 0.20 * bd["R_career_relevance"]
            + 0.15 * bd["E_education_experience"]
            + 0.10 * bd["L_location_preference"]
            + 0.10 * bd["P_compensation_preference"]
            + 0.05 * bd["F_listing_freshness"]
            + 0.05 * bd["V_verification_confidence"],
            1,
        )
        if first["eligibility_status"] != "ineligible":
            assert abs(bd["total_score"] - expected_s) <= 0.2

        # 7. MILP Skill-to-Career Optimizer
        opt = client.post(
            "/api/roadmap/optimize",
            json={
                "target_role": "AI / ML Engineer",
                "daily_hours": 2.0,
                "weeks": 3,
                "current_skills": ["python", "sql", "mathematics"],
            },
        )
        assert opt.status_code == 200
        opt_data = opt.json()
        assert opt_data["allocated_hours"] <= opt_data["total_budget_hours"]
        assert len(opt_data["selected_roadmap"]) >= 1
        assert "market_demand_mentions" in opt_data["selected_roadmap"][0]

        # 7b. Dynamic DB-grounded Resume Analyzer & Interview Simulator
        cv_an = client.post(
            "/api/resume/analyze",
            json={
                "resume_text": "B.Tech Mathematics and Computing. Python, SQL, PyTorch, Linear Algebra, Statistics.",
                "target_role": "AI / Machine Learning Intern",
            },
        )
        assert cv_an.status_code == 200
        assert "database" in cv_an.json()["comparison_source"]

        iv_sess = client.post(
            "/api/interview/session",
            json={"domain": "AI / Machine Learning", "company_name": "Max Planck CIS"},
        )
        assert iv_sess.status_code == 200
        iv_data = iv_sess.json()
        assert iv_data["grounded_in_database"] is True
        assert len(iv_data["questions"]) >= 1
        iv_eval = client.post(
            "/api/interview/evaluate",
            json={
                "question": iv_data["questions"][0]["question"],
                "answer": "We separate deterministic eligibility filters from TF-IDF and SVD ranking and run production testing.",
                "expected_concepts": iv_data["questions"][0]["expected_concepts"],
            },
        )
        assert iv_eval.status_code == 200
        assert "semantic_alignment_pct" in iv_eval.json()

        # 8. Application Tracker CRUD (scoped to authenticated user)
        created = client.post(
            "/api/applications",
            headers=headers,
            json={
                "company_name": "TestLab AI",
                "role_title": "ML Intern",
                "stage": "Discovered",
            },
        )
        assert created.status_code == 200
        app_id = created.json()["id"]

        patched = client.patch(
            f"/api/applications/{app_id}",
            headers=headers,
            json={"stage": "Applied", "email_sent": "Yes"},
        )
        assert patched.status_code == 200
        assert patched.json()["stage"] == "Applied"

        deleted = client.delete(f"/api/applications/{app_id}", headers=headers)
        assert deleted.status_code == 200

        # 9. Password Reset flow & Account Deletion + Logout revocation
        reset_req = client.post("/api/auth/password-reset/request", json={"email": test_email})
        assert reset_req.status_code == 200
        rtok = reset_req.json()["reset_token_dev_only"]
        reset_conf = client.post(
            "/api/auth/password-reset/confirm",
            json={"token": rtok, "new_password": "NewStrongPassword456!"},
        )
        assert reset_conf.status_code == 200

        relogin = client.post(
            "/api/auth/login",
            json={"email": test_email, "password": "NewStrongPassword456!"},
        )
        assert relogin.status_code == 200
        new_headers = {"Authorization": f"Bearer {relogin.json()['access_token']}"}

        del_acc = client.delete("/api/auth/account", headers=new_headers)
        assert del_acc.status_code == 200
        after_del = client.get("/api/auth/me", headers=new_headers)
        assert after_del.status_code == 401
