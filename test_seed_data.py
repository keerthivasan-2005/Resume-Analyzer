import sys
import json
from fastapi.testclient import TestClient

from app import app
from database import Base, engine, SessionLocal
import models
from seed_data import seed_job_roles, INITIAL_JOB_ROLES

client = TestClient(app)


def test_job_roles_and_seeding():
    print("=== STARTING JOB ROLE & SEEDING TESTS ===")

    # Reset database for fresh test
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    # Test 1: First Seeding Run
    db = SessionLocal()
    try:
        print("\n--- FIRST SEED RUN ---")
        seed_job_roles(db)
        total_roles_after_first = db.query(models.JobRole).count()
        assert total_roles_after_first == len(INITIAL_JOB_ROLES), f"Expected {len(INITIAL_JOB_ROLES)} roles, got {total_roles_after_first}"
        print(f"[PASS] First seed run successfully created {total_roles_after_first} job roles.")
    finally:
        db.close()

    # Test 2: Second Seeding Run (Idempotency check)
    db2 = SessionLocal()
    try:
        print("\n--- SECOND SEED RUN (IDEMPOTENCY CHECK) ---")
        seed_job_roles(db2)
        total_roles_after_second = db2.query(models.JobRole).count()
        assert total_roles_after_second == total_roles_after_first, f"Duplicate roles created! Expected {total_roles_after_first}, got {total_roles_after_second}"
        print(f"[PASS] Second seed run verified: 0 duplicates created, total count remains {total_roles_after_second}.")
    finally:
        db2.close()

    # Test 3: API Endpoint GET /api/roles
    res = client.get("/api/roles")
    assert res.status_code == 200, f"Failed GET /api/roles: {res.text}"
    roles = res.json()
    assert len(roles) == len(INITIAL_JOB_ROLES)
    
    role_titles = [r["title"] for r in roles]
    expected_titles = [
        "Full Stack Developer", "Backend Developer", "Frontend Developer",
        "Java Developer", "Python Developer", "AI Engineer", "Data Analyst"
    ]
    for expected in expected_titles:
        assert expected in role_titles, f"Expected role '{expected}' missing from API response!"
    print("[PASS] GET /api/roles API endpoint returned all 7 job roles cleanly.")

    # Test 4: API Endpoint GET /api/roles/{role_id}
    first_role_id = roles[0]["id"]
    res_single = client.get(f"/api/roles/{first_role_id}")
    assert res_single.status_code == 200
    single_role = res_single.json()
    assert single_role["title"] == roles[0]["title"]
    assert isinstance(single_role["required_skills"], list)
    assert len(single_role["required_skills"]) > 0
    print(f"[PASS] GET /api/roles/{first_role_id} API endpoint returned valid role details.")

    print("\nALL JOB ROLE & SEEDING TESTS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    test_job_roles_and_seeding()
