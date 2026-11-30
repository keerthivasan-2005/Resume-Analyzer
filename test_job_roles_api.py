import sys
from fastapi.testclient import TestClient

from app import app
from database import Base, engine, SessionLocal
from seed_data import seed_job_roles

client = TestClient(app)


def test_job_roles_router():
    print("=== STARTING JOB ROLES ROUTER API TESTS ===")

    # Ensure database tables exist and seed data is present
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_job_roles(db)
    finally:
        db.close()

    # Test 1: GET /api/job-roles
    print("\n[TEST 1] GET /api/job-roles")
    res_all = client.get("/api/job-roles")
    assert res_all.status_code == 200, f"Expected 200 OK, got {res_all.status_code}: {res_all.text}"
    roles = res_all.json()
    assert isinstance(roles, list), "Response must be a JSON array"
    assert len(roles) >= 7, f"Expected at least 7 job roles, got {len(roles)}"
    print(f"[PASS] GET /api/job-roles returned {len(roles)} roles successfully.")
    print("Sample Role 1 Title:", roles[0]["title"])
    print("Sample Role 1 Required Skills:", roles[0]["required_skills"])

    # Test 2: GET /api/job-roles/{id} for valid ID
    valid_id = roles[0]["id"]
    print(f"\n[TEST 2] GET /api/job-roles/{valid_id}")
    res_single = client.get(f"/api/job-roles/{valid_id}")
    assert res_single.status_code == 200, f"Expected 200 OK, got {res_single.status_code}: {res_single.text}"
    single_role = res_single.json()
    assert single_role["id"] == valid_id
    assert single_role["title"] == roles[0]["title"]
    assert isinstance(single_role["required_skills"], list)
    assert isinstance(single_role["optional_skills"], list)
    print(f"[PASS] GET /api/job-roles/{valid_id} returned valid role detail for '{single_role['title']}'.")

    # Test 3: GET /api/job-roles/{id} for invalid/non-existing ID
    invalid_id = 9999
    print(f"\n[TEST 3] GET /api/job-roles/{invalid_id} (Invalid ID)")
    res_invalid = client.get(f"/api/job-roles/{invalid_id}")
    assert res_invalid.status_code == 404, f"Expected 404 Not Found, got {res_invalid.status_code}"
    error_detail = res_invalid.json()["detail"]
    assert "not found" in error_detail.lower()
    print(f"[PASS] Invalid ID returned HTTP 404 error as expected: '{error_detail}'.")

    print("\nALL JOB ROLE ROUTER API TESTS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    test_job_roles_router()
