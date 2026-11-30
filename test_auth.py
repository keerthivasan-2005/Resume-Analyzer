import sys
from fastapi.testclient import TestClient

from app import app
from database import Base, engine
import models

# Recreate database tables for testing
Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)

client = TestClient(app)


def test_auth_flow():
    print("=== STARTING AUTHENTICATION FLOW TESTS ===")
    
    # Test 1: Health check
    res = client.get("/")
    assert res.status_code == 200
    print("[PASS] Health check passed")

    # Test 2: Register User 1
    register_payload = {
        "name": "Test Candidate",
        "email": "candidate@example.com",
        "password": "SecurePassword123!",
        "target_role": "Full Stack Developer"
    }
    res = client.post("/api/auth/register", json=register_payload)
    assert res.status_code == 201, f"Registration failed: {res.text}"
    data = res.json()
    assert "access_token" in data
    assert data["user"]["email"] == "candidate@example.com"
    token = data["access_token"]
    print("[PASS] User Registration test passed")

    # Test 3: Duplicate Registration prevention
    res_dup = client.post("/api/auth/register", json=register_payload)
    assert res_dup.status_code == 400
    assert "already exists" in res_dup.json()["detail"]
    print("[PASS] Duplicate Registration rejection test passed")

    # Test 4: Login with valid credentials
    login_payload = {
        "email": "candidate@example.com",
        "password": "SecurePassword123!"
    }
    res_login = client.post("/api/auth/login", json=login_payload)
    assert res_login.status_code == 200
    login_data = res_login.json()
    assert "access_token" in login_data
    token = login_data["access_token"]
    print("[PASS] User Login test passed")

    # Test 5: Login with wrong password
    invalid_login = {
        "email": "candidate@example.com",
        "password": "WrongPassword!"
    }
    res_invalid = client.post("/api/auth/login", json=invalid_login)
    assert res_invalid.status_code == 401
    print("[PASS] Invalid Password rejection test passed")

    # Test 6: Protected endpoint /api/auth/me with valid Bearer token
    headers = {"Authorization": f"Bearer {token}"}
    res_me = client.get("/api/auth/me", headers=headers)
    assert res_me.status_code == 200
    me_data = res_me.json()
    assert me_data["email"] == "candidate@example.com"
    assert me_data["name"] == "Test Candidate"
    print("[PASS] Protected /api/auth/me token authorization test passed")

    # Test 7: Protected endpoint /api/auth/me without token
    res_unauth = client.get("/api/auth/me")
    assert res_unauth.status_code == 401
    print("[PASS] Unauthenticated request rejection test passed")

    print("\nALL AUTHENTICATION TESTS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    test_auth_flow()
