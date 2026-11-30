import os
import io
import sys
from fastapi.testclient import TestClient
from PyPDF2 import PdfWriter

from app import app
from database import Base, engine, SessionLocal
import models
from seed_data import seed_job_roles

client = TestClient(app)


def setup_fresh_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_job_roles(db)
    finally:
        db.close()


def generate_no_text_pdf() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_phase_4_resume_upload_pipeline():
    print("=== STARTING PHASE 4 RESUME UPLOAD PIPELINE TESTS ===")
    setup_fresh_db()

    # Register authenticated User
    res_reg = client.post("/api/auth/register", json={
        "name": "Resume Candidate",
        "email": "candidate_p4@example.com",
        "password": "Password123!",
        "target_role": "Full Stack Developer"
    })
    token = res_reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Fetch Full Stack Developer role ID (ID 1)
    roles = client.get("/api/job-roles").json()
    role_id = roles[0]["id"]

    # Read sample valid PDF
    sample_pdf_path = "resumes/sample_resume.pdf"
    assert os.path.exists(sample_pdf_path), "sample_resume.pdf should exist for testing"
    with open(sample_pdf_path, "rb") as f:
        sample_pdf_bytes = f.read()

    # TEST 1: Valid Authenticated Resume PDF Upload Analysis
    print("\n[TEST 1] Valid Authenticated Resume PDF Upload (POST /api/resume/analyze)")
    files = {"file": ("sample_resume.pdf", sample_pdf_bytes, "application/pdf")}
    data = {"job_role_id": str(role_id)}
    
    res1 = client.post("/api/resume/analyze", headers=headers, files=files, data=data)
    assert res1.status_code == 201, f"Expected 201 Created, got {res1.status_code}: {res1.text}"
    analysis = res1.json()

    assert "id" in analysis
    assert analysis["user_id"] == res_reg.json()["user"]["id"]
    assert analysis["job_role_id"] == role_id
    assert analysis["filename"] == "sample_resume.pdf"
    assert analysis["target_role"] == "Full Stack Developer"
    assert isinstance(analysis["matched_skills"], list)
    assert isinstance(analysis["missing_skills"], list)
    assert isinstance(analysis["recommendations"], list)
    assert analysis["match_percentage"] >= 0.0
    print(f"[PASS] Valid PDF Upload test passed. Analysis ID={analysis['id']}, Score={analysis['match_percentage']}%, Rating='{analysis['rating']}'.")

    # TEST 2: Non-PDF File Rejection
    print("\n[TEST 2] Non-PDF File Rejection")
    non_pdf_files = {"file": ("resume.txt", b"Plain text resume content", "text/plain")}
    res2 = client.post("/api/resume/analyze", headers=headers, files=non_pdf_files, data=data)
    assert res2.status_code == 400
    assert "only pdf files are supported" in res2.json()["detail"].lower()
    print(f"[PASS] Non-PDF rejection test passed: '{res2.json()['detail']}'.")

    # TEST 3: Oversized File (>10 MB) Rejection
    print("\n[TEST 3] Oversized File (>10 MB) Rejection")
    large_bytes = b"%PDF-1.4 " + (b"X" * (11 * 1024 * 1024))
    large_files = {"file": ("large_resume.pdf", large_bytes, "application/pdf")}
    res3 = client.post("/api/resume/analyze", headers=headers, files=large_files, data=data)
    assert res3.status_code == 400
    assert "exceeds maximum allowed limit" in res3.json()["detail"].lower()
    print(f"[PASS] Oversized file rejection test passed: '{res3.json()['detail']}'.")

    # TEST 4: Empty File (0 Bytes) Rejection
    print("\n[TEST 4] Empty File (0 Bytes) Rejection")
    empty_files = {"file": ("empty_resume.pdf", b"", "application/pdf")}
    res4 = client.post("/api/resume/analyze", headers=headers, files=empty_files, data=data)
    assert res4.status_code == 400
    assert "uploaded file is empty" in res4.json()["detail"].lower()
    print(f"[PASS] Empty file rejection test passed: '{res4.json()['detail']}'.")

    # TEST 5: Corrupt/Invalid PDF Rejection
    print("\n[TEST 5] Corrupt PDF Rejection")
    corrupt_files = {"file": ("corrupt_resume.pdf", b"%PDF-1.4 CORRUPTED CONTENT NOT VALID PDF", "application/pdf")}
    res5 = client.post("/api/resume/analyze", headers=headers, files=corrupt_files, data=data)
    assert res5.status_code == 400
    assert "failed to parse pdf file" in res5.json()["detail"].lower()
    print(f"[PASS] Corrupt PDF rejection test passed: '{res5.json()['detail']}'.")

    # TEST 6: PDF with No Extractable Text / Zero Recognized Skills
    print("\n[TEST 6] PDF with No Recognized Skills")
    no_text_bytes = generate_no_text_pdf()
    no_text_files = {"file": ("scanned_resume.pdf", no_text_bytes, "application/pdf")}
    res6 = client.post("/api/resume/analyze", headers=headers, files=no_text_files, data=data)
    assert res6.status_code == 201
    analysis_no_text = res6.json()
    assert analysis_no_text["match_percentage"] == 0.0
    assert analysis_no_text["matched_skills"] == []
    assert len(analysis_no_text["missing_skills"]) > 0
    assert analysis_no_text["message"] == "No recognized skills found in resume."
    print(f"[PASS] PDF with no recognized skills test passed: Score=0.0%, Message='{analysis_no_text['message']}'.")

    # TEST 7: Invalid Job Role ID (404 Error)
    print("\n[TEST 7] Invalid Job Role ID (404 Error)")
    invalid_data = {"job_role_id": "9999"}
    res7 = client.post("/api/resume/analyze", headers=headers, files=files, data=invalid_data)
    assert res7.status_code == 404
    assert "not found" in res7.json()["detail"].lower()
    print(f"[PASS] Invalid Job Role ID 404 test passed: '{res7.json()['detail']}'.")

    # TEST 8: Unauthenticated Request Rejection
    print("\n[TEST 8] Unauthenticated Request Rejection")
    res8 = client.post("/api/resume/analyze", files=files, data=data)
    assert res8.status_code == 401
    print("[PASS] Unauthenticated upload request correctly rejected with HTTP 401.")

    print("\nALL PHASE 4 RESUME UPLOAD PIPELINE TESTS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    test_phase_4_resume_upload_pipeline()
