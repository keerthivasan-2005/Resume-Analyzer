import sys
from fastapi.testclient import TestClient

from app import app
from database import Base, engine, SessionLocal
import models
from seed_data import seed_job_roles, INITIAL_JOB_ROLES
from gap_analyzer import calculate_skill_gap

client = TestClient(app)


def test_skill_gap_engine_and_api():
    print("=== STARTING SKILL GAP CALCULATION ENGINE & API TESTS ===")

    # Reset and seed DB
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_job_roles(db)
        # Fetch Full Stack Developer role (Role 1)
        role = db.query(models.JobRole).filter(models.JobRole.title == "Full Stack Developer").first()
        assert role is not None
        role_id = role.id
        # Required skills for Full Stack Developer:
        # ["JavaScript", "React", "Node.js", "REST API", "SQL", "Git", "HTML", "CSS"] (Total: 8)

        # TEST 1: Resume contains ALL required skills -> Expected score = 100%
        print("\n[TEST 1] Resume contains ALL required skills")
        all_req_skills = ["JavaScript", "React", "Node.js", "REST API", "SQL", "Git", "HTML", "CSS"]
        res1 = calculate_skill_gap(all_req_skills, role_id, db)
        assert res1["skill_match_percentage"] == 100.0, f"Expected 100.0%, got {res1['skill_match_percentage']}%"
        assert res1["matched_count"] == 8
        assert res1["missing_count"] == 0
        assert res1["missing_skills"] == []
        print(f"[PASS] All required skills test passed: Score = {res1['skill_match_percentage']}% ({res1['rating']})")

        # TEST 2: Resume contains SOME required skills -> Score calculated correctly (e.g. 4 out of 8 = 50.0%)
        print("\n[TEST 2] Resume contains SOME required skills (4 of 8)")
        some_skills = ["JavaScript", "React", "HTML", "CSS"]
        res2 = calculate_skill_gap(some_skills, role_id, db)
        assert res2["skill_match_percentage"] == 50.0, f"Expected 50.0%, got {res2['skill_match_percentage']}%"
        assert res2["matched_count"] == 4
        assert res2["missing_count"] == 4
        assert set(res2["matched_skills"]) == {"JavaScript", "React", "HTML", "CSS"}
        assert set(res2["missing_skills"]) == {"Node.js", "REST API", "SQL", "Git"}
        print(f"[PASS] Partial skills test passed: Score = {res2['skill_match_percentage']}% (Matched: {res2['matched_count']}/8)")

        # TEST 3: Resume contains NONE of the required skills -> Expected score = 0%
        print("\n[TEST 3] Resume contains NONE of the required skills")
        no_skills = ["Machine Learning", "TensorFlow", "PyTorch"]
        res3 = calculate_skill_gap(no_skills, role_id, db)
        assert res3["skill_match_percentage"] == 0.0, f"Expected 0.0%, got {res3['skill_match_percentage']}%"
        assert res3["matched_count"] == 0
        assert res3["missing_count"] == 8
        print(f"[PASS] Zero required skills test passed: Score = {res3['skill_match_percentage']}%")

        # TEST 4: Duplicate resume skills do NOT increase the score
        print("\n[TEST 4] Duplicate resume skills check")
        duplicate_skills = ["React", "React", "React", "JavaScript", "JavaScript", "HTML"]
        res4 = calculate_skill_gap(duplicate_skills, role_id, db)
        # 3 unique required matched out of 8 = (3/8)*100 = 37.5%
        assert res4["matched_count"] == 3, f"Expected matched_count=3, got {res4['matched_count']}"
        assert res4["skill_match_percentage"] == 37.5, f"Expected 37.5%, got {res4['skill_match_percentage']}%"
        print(f"[PASS] Duplicate skills check passed: Matched unique skills count = {res4['matched_count']}, Score = {res4['skill_match_percentage']}%")

        # TEST 5: Invalid job role ID returns appropriate error via API
        print("\n[TEST 5] API Invalid Job Role ID (404 Error)")
        payload_invalid = {
            "job_role_id": 9999,
            "extracted_skills": ["Python", "Java"]
        }
        res_api_invalid = client.post("/api/skill-gap/calculate", json=payload_invalid)
        assert res_api_invalid.status_code == 404
        assert "not found" in res_api_invalid.json()["detail"].lower()
        print(f"[PASS] Invalid job role ID returned 404 Not Found error as expected.")

        # TEST 6: Empty resume skill list handling
        print("\n[TEST 6] Empty resume skill list handling")
        empty_skills = []
        res6 = calculate_skill_gap(empty_skills, role_id, db)
        assert res6["skill_match_percentage"] == 0.0
        assert res6["matched_count"] == 0
        assert res6["missing_count"] == 8
        assert res6["missing_skills"] == all_req_skills
        print(f"[PASS] Empty skill list test passed: Score = {res6['skill_match_percentage']}%")

        # TEST 7: Full API Endpoint POST /api/skill-gap/calculate
        print("\n[TEST 7] API Endpoint POST /api/skill-gap/calculate")
        payload_api = {
            "job_role_id": role_id,
            "extracted_skills": ["JavaScript", "React", "Node.js", "REST API", "SQL", "Git"]
        }
        res_api = client.post("/api/skill-gap/calculate", json=payload_api)
        assert res_api.status_code == 200
        data_api = res_api.json()
        assert data_api["job_role_title"] == "Full Stack Developer"
        assert data_api["matched_count"] == 6
        assert data_api["total_required_skills"] == 8
        assert data_api["skill_match_percentage"] == 75.0
        print(f"[PASS] API Endpoint returned valid response: Match = {data_api['skill_match_percentage']}% ({data_api['rating']})")

    finally:
        db.close()

    print("\nALL SKILL GAP CALCULATION ENGINE & API TESTS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    test_skill_gap_engine_and_api()
