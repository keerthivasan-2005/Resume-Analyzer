import sys
from fastapi.testclient import TestClient

from app import app
from database import Base, engine, SessionLocal
import models
from seed_data import seed_job_roles
from recommendation_engine import generate_recommendations

client = TestClient(app)


def setup_fresh_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_job_roles(db)
    finally:
        db.close()


def test_phase_3_5_suite():
    print("=== STARTING PHASE 3.5 RECOMMENDATIONS & PERSISTENCE TESTS ===")
    setup_fresh_db()

    # TEST 1 & 2: Recommendation Engine Unit Test
    print("\n[TEST 1 & 2] Recommendation Engine: Missing vs Existing Skills")
    missing = ["JavaScript", "Spring Boot"]
    existing = ["React", "Python"]
    recs = generate_recommendations(missing_required_skills=missing)
    rec_skills = [r["skill"] for r in recs]
    
    assert "JavaScript" in rec_skills
    assert "Spring Boot" in rec_skills
    assert "React" not in rec_skills, "Existing skill React should NOT be recommended!"
    assert "Python" not in rec_skills, "Existing skill Python should NOT be recommended!"
    
    for r in recs:
        assert r["priority"] == "High"
        assert len(r["reason"]) > 0
        assert len(r["recommended_topics"]) > 0
    print("[PASS] Recommendation Engine generated correct recommendations for missing skills and excluded existing skills.")

    # Create User A & User B
    res_a = client.post("/api/auth/register", json={
        "name": "User Alpha",
        "email": "user_a@example.com",
        "password": "Password123!"
    })
    token_a = res_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    res_b = client.post("/api/auth/register", json={
        "name": "User Beta",
        "email": "user_b@example.com",
        "password": "Password123!"
    })
    token_b = res_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Fetch Full Stack Developer role ID (ID 1)
    roles = client.get("/api/job-roles").json()
    role_id = roles[0]["id"]

    # TEST 3: Analysis is successfully saved to database for User A
    print("\n[TEST 3] Analysis Persistence for User A (POST /api/analysis/run)")
    run_payload_a = {
        "job_role_id": role_id,
        "filename": "alpha_resume.pdf",
        "file_size": 2048,
        "extracted_skills": ["JavaScript", "React", "Node.js", "HTML", "CSS"]
    }
    res_run_a = client.post("/api/analysis/run", json=run_payload_a, headers=headers_a)
    assert res_run_a.status_code == 201, f"Failed: {res_run_a.text}"
    analysis_a_data = res_run_a.json()
    
    assert "id" in analysis_a_data
    assert analysis_a_data["target_role"] == "Full Stack Developer"
    assert analysis_a_data["match_percentage"] == 62.5  # 5 matched out of 8 required = 62.5%
    assert len(analysis_a_data["recommendations"]) == 3 # 3 missing required skills
    saved_analysis_id_a = analysis_a_data["id"]
    print(f"[PASS] Analysis saved to DB with ID={saved_analysis_id_a}, Score={analysis_a_data['match_percentage']}%.")

    # TEST 4: Authenticated user can retrieve their analysis history
    print("\n[TEST 4] Retrieve History for User A (GET /api/analysis/history)")
    res_hist_a = client.get("/api/analysis/history", headers=headers_a)
    assert res_hist_a.status_code == 200
    history_a = res_hist_a.json()
    assert len(history_a) == 1
    assert history_a[0]["id"] == saved_analysis_id_a
    print("[PASS] User A successfully retrieved their 1 analysis history record.")

    # TEST 5: Unauthenticated user cannot create an analysis or view history
    print("\n[TEST 5] Unauthenticated Request Rejection")
    res_unauth_run = client.post("/api/analysis/run", json=run_payload_a)
    assert res_unauth_run.status_code == 401
    res_unauth_hist = client.get("/api/analysis/history")
    assert res_unauth_hist.status_code == 401
    print("[PASS] Unauthenticated requests correctly rejected with HTTP 401.")

    # TEST 6: User Isolation — User B cannot see User A's history or specific analysis record
    print("\n[TEST 6] User Isolation (User B cannot access User A's records)")
    # User B runs 1 analysis
    run_payload_b = {
        "job_role_id": role_id,
        "filename": "beta_resume.pdf",
        "file_size": 1024,
        "extracted_skills": ["Python", "SQL"]
    }
    client.post("/api/analysis/run", json=run_payload_b, headers=headers_b)

    # User B checks history -> should see only 1 record (User B's), NOT User A's
    res_hist_b = client.get("/api/analysis/history", headers=headers_b)
    history_b = res_hist_b.json()
    assert len(history_b) == 1
    assert history_b[0]["filename"] == "beta_resume.pdf"
    assert history_b[0]["id"] != saved_analysis_id_a

    # User B attempts to directly fetch User A's analysis record by ID
    res_cross_access = client.get(f"/api/analysis/{saved_analysis_id_a}", headers=headers_b)
    assert res_cross_access.status_code == 403, f"Expected 403 Forbidden, got {res_cross_access.status_code}"
    print("[PASS] User isolation verified: User B cannot view User A's history or access User A's analysis ID.")

    print("\nALL PHASE 3.5 TESTS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    test_phase_3_5_suite()
