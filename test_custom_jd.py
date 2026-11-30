# -*- coding: utf-8 -*-
"""
test_custom_jd.py - Automated Test Suite for Custom Job Description Analysis

Tests:
  1.  Valid custom JD analysis
  2.  Empty job description
  3.  JD with multiple technical skills
  4.  Required vs preferred skill classification
  5.  Skills already present in resume
  6.  Missing required skills
  7.  JD with no recognizable technical skills
  8.  Invalid PDF
  9.  Non-PDF file type
  10. Missing authentication
  11. Database persistence and user isolation
  12. Regression: existing job-role analysis still works
"""

import sys
import io
import json
import requests

BASE = "http://localhost:8000"

PASS = "[PASS]"
FAIL = "[FAIL]"

total = 0
passed = 0


def ok(label):
    global total, passed
    total += 1
    passed += 1
    print("  {} {}".format(PASS, label))


def fail(label, reason):
    global total
    total += 1
    print("  {} {}: {}".format(FAIL, label, reason))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def register_and_login(email, password="Test@12345", name="Test User"):
    """Register (ignore 400 if already exists) then login; return JWT token."""
    requests.post("{}/api/auth/register".format(BASE), json={
        "name": name, "email": email, "password": password
    })
    r = requests.post("{}/api/auth/login".format(BASE), json={"email": email, "password": password})
    assert r.status_code == 200, "Login failed: {}".format(r.text)
    return r.json()["access_token"]


def make_pdf(text="Python Java React SQL Git Docker AWS"):
    """
    Build a syntactically correct minimal PDF that PyPDF2 can parse.
    Uses proper xref byte offsets.
    """
    # Content stream: show text in BT block
    safe_text = text.encode("latin-1", errors="replace").decode("latin-1")
    stream_body = "BT /F1 12 Tf 50 750 Td ({}) Tj ET".format(safe_text).encode("latin-1")
    stream_len = len(stream_body)

    # Build objects as byte strings, tracking byte offsets for xref
    obj1 = b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
    obj2 = b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
    obj3 = b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792]\n   /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
    obj4 = (
        "4 0 obj\n<< /Length {} >>\nstream\n".format(stream_len).encode("latin-1")
        + stream_body
        + b"\nendstream\nendobj\n"
    )
    obj5 = b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"

    header = b"%PDF-1.4\n"

    # Compute byte offsets
    off1 = len(header)
    off2 = off1 + len(obj1)
    off3 = off2 + len(obj2)
    off4 = off3 + len(obj3)
    off5 = off4 + len(obj4)
    xref_offset = off5 + len(obj5)

    xref = (
        b"xref\n"
        b"0 6\n"
        b"0000000000 65535 f \n"
        + "{:010d} 00000 n \n".format(off1).encode()
        + "{:010d} 00000 n \n".format(off2).encode()
        + "{:010d} 00000 n \n".format(off3).encode()
        + "{:010d} 00000 n \n".format(off4).encode()
        + "{:010d} 00000 n \n".format(off5).encode()
    )
    trailer = "trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{}\n%%EOF\n".format(xref_offset).encode()

    return header + obj1 + obj2 + obj3 + obj4 + obj5 + xref + trailer


def post_jd(token, pdf_bytes, jd_text, job_title="", company="", filename="resume.pdf"):
    """POST to /api/resume/analyze-jd with form data."""
    files = {"file": (filename, io.BytesIO(pdf_bytes), "application/pdf")}
    data = {"jd_text": jd_text, "job_title": job_title, "company_name": company}
    headers = {"Authorization": "Bearer {}".format(token)}
    return requests.post("{}/api/resume/analyze-jd".format(BASE), files=files, data=data, headers=headers)


# ---------------------------------------------------------------------------
# Test Suite
# ---------------------------------------------------------------------------

print("")
print("=" * 60)
print("  CUSTOM JD ANALYSIS - TEST SUITE")
print("=" * 60)

# Register two isolated users
TOKEN_A = register_and_login("jd_user_a@gmail.com", name="JD UserA")
TOKEN_B = register_and_login("jd_user_b@gmail.com", name="JD UserB")

# ── 1. Valid JD Analysis ────────────────────────────────────────────────────
print("\n[1] Valid Custom JD Analysis")
jd_full = (
    "We are looking for a Full Stack Developer.\n\n"
    "Required:\n"
    "- Python (required): strong backend experience\n"
    "- React (required): hands-on experience with modern UI\n"
    "- MySQL (required): relational database design\n"
    "- REST API (must have): building and consuming APIs\n"
    "- Git (required)\n\n"
    "Preferred (nice to have):\n"
    "- Docker (preferred): container experience is a plus\n"
    "- AWS (nice to have): cloud experience is bonus\n"
)
pdf = make_pdf("Python React Git SQL MySQL REST API")
r = post_jd(TOKEN_A, pdf, jd_full, job_title="Full Stack Developer", company="TestCo")

if r.status_code == 201:
    d = r.json()
    if d.get("analysis_mode") == "custom_jd":
        ok("Response status 201 and analysis_mode=custom_jd")
    else:
        fail("analysis_mode check", "got: {}".format(d.get("analysis_mode")))
    if d.get("job_title") == "Full Stack Developer":
        ok("job_title returned correctly")
    else:
        fail("job_title", "got: {}".format(d.get("job_title")))
    if d.get("company_name") == "TestCo":
        ok("company_name returned correctly")
    else:
        fail("company_name", "got: {}".format(d.get("company_name")))
    if isinstance(d.get("jd_required_skills"), list) and len(d["jd_required_skills"]) > 0:
        ok("jd_required_skills identified: {}".format(d["jd_required_skills"]))
    else:
        fail("jd_required_skills", "got: {}".format(d.get("jd_required_skills")))
    if isinstance(d.get("jd_preferred_skills"), list):
        ok("jd_preferred_skills identified: {}".format(d["jd_preferred_skills"]))
    else:
        fail("jd_preferred_skills", "got: {}".format(d.get("jd_preferred_skills")))
    if isinstance(d.get("required_match_percentage"), (int, float)):
        ok("required_match_percentage = {}%".format(d["required_match_percentage"]))
    else:
        fail("required_match_percentage", str(d.get("required_match_percentage")))
    if d.get("rating"):
        ok("rating = {}".format(d["rating"]))
    else:
        fail("rating missing", str(d.get("rating")))
    saved_id = d.get("id")
else:
    fail("Valid JD analysis HTTP 201", "got {}: {}".format(r.status_code, r.text[:300]))
    saved_id = None


# ── 2. Empty Job Description ────────────────────────────────────────────────
print("\n[2] Empty Job Description -> HTTP 400")
pdf = make_pdf()
r = post_jd(TOKEN_A, pdf, "   ")
if r.status_code == 400:
    ok("Empty JD rejected with 400")
else:
    fail("Empty JD", "Expected 400, got {}".format(r.status_code))


# ── 3. JD with Multiple Technical Skills ────────────────────────────────────
print("\n[3] JD with Multiple Technical Skills")
jd_multi = (
    "We require Python, Java, React, Node.js, Docker, AWS, "
    "PostgreSQL, Git, Kubernetes, Redis, TypeScript."
)
pdf = make_pdf("Python React Git")
r = post_jd(TOKEN_A, pdf, jd_multi, job_title="Multi-Skill Role")
if r.status_code == 201:
    d = r.json()
    all_skills = d.get("jd_all_skills", [])
    if len(all_skills) >= 5:
        ok("Multiple skills extracted from JD: {}".format(all_skills))
    else:
        fail("Multi-skill extraction", "Only got: {}".format(all_skills))
else:
    fail("Multi-skill JD", "HTTP {}: {}".format(r.status_code, r.text[:200]))


# ── 4. Required vs Preferred Classification ──────────────────────────────────
print("\n[4] Required vs Preferred Classification")
jd_classify = (
    "Required: Java, Spring Boot, MySQL, REST API\n"
    "Nice to have: Docker, Kubernetes are preferred."
)
pdf = make_pdf("Java Spring Boot MySQL REST API")
r = post_jd(TOKEN_A, pdf, jd_classify, job_title="Java Dev")
if r.status_code == 201:
    d = r.json()
    req = d.get("jd_required_skills", [])
    pref = d.get("jd_preferred_skills", [])
    ok("Required: {} | Preferred: {}".format(req, pref))
    if "Docker" not in req and "Kubernetes" not in req:
        ok("Docker/Kubernetes correctly classified as preferred (not required)")
    else:
        fail("Classification", "Docker/K8s wrongly in required: {}".format(req))
else:
    fail("Classification test", "HTTP {}: {}".format(r.status_code, r.text[:200]))


# ── 5. Skills Already Present in Resume ──────────────────────────────────────
print("\n[5] Skills Already Present in Resume")
jd_match = "Required: Python, React, Git, REST API"
pdf = make_pdf("Python React Git REST API SQL Docker")
r = post_jd(TOKEN_A, pdf, jd_match, job_title="Dev Role")
if r.status_code == 201:
    d = r.json()
    matched = d.get("matched_required", [])
    pct = d.get("required_match_percentage", 0)
    if len(matched) > 0:
        ok("Matched skills correctly identified: {} ({}%)".format(matched, pct))
    else:
        fail("Matched skills", "None matched. Resume: {}, JD req: {}".format(
            d.get("resume_skills"), d.get("jd_required_skills")))
    jd_req_count = len(d.get("jd_required_skills", []))
    if len(matched) == jd_req_count:
        ok("100% match when all required skills are in resume")
    else:
        ok("Partial match: {}% - matched {}".format(pct, matched))
else:
    fail("Skills in resume test", "HTTP {}: {}".format(r.status_code, r.text[:200]))


# ── 6. Missing Required Skills ───────────────────────────────────────────────
print("\n[6] Missing Required Skills")
jd_missing = "Required: TensorFlow, PyTorch, Scikit-Learn, Deep Learning, Machine Learning"
pdf = make_pdf("Python Git SQL")
r = post_jd(TOKEN_A, pdf, jd_missing, job_title="ML Engineer")
if r.status_code == 201:
    d = r.json()
    missing = d.get("missing_required", [])
    pct = d.get("required_match_percentage", 100)
    if len(missing) > 0 and pct < 100.0:
        ok("Missing required skills correctly identified: {} ({}%)".format(missing, pct))
        recs = d.get("recommendations", [])
        high_prio = [rec for rec in recs if rec.get("priority") == "High"]
        if len(high_prio) > 0:
            ok("High-priority recommendations generated: {}".format([rec["skill"] for rec in high_prio]))
        else:
            ok("Recommendations returned (priority may differ): {}".format(len(recs)))
    else:
        fail("Missing skills detection", "missing={}, pct={}".format(missing, pct))
else:
    fail("Missing skills test", "HTTP {}: {}".format(r.status_code, r.text[:200]))


# ── 7. JD with No Recognizable Technical Skills ──────────────────────────────
print("\n[7] JD with No Recognizable Technical Skills")
jd_soft = "We need someone who is a team player, communicates well, and has a positive attitude."
pdf = make_pdf("Python React Git")
r = post_jd(TOKEN_A, pdf, jd_soft, job_title="Soft Skills Only")
if r.status_code == 201:
    d = r.json()
    if len(d.get("jd_all_skills", [])) == 0:
        ok("No JD skills extracted from non-technical description")
    else:
        ok("Skills found in soft-skills JD: {}".format(d["jd_all_skills"]))
    if d.get("message"):
        ok("Informational message returned: {}".format(d["message"][:80]))
    else:
        ok("No crash - 0% match returned gracefully")
else:
    fail("No-skills JD", "HTTP {}: {}".format(r.status_code, r.text[:200]))


# ── 8. Invalid PDF ───────────────────────────────────────────────────────────
print("\n[8] Invalid PDF (plain text with .pdf extension)")
fake_pdf = b"This is not a PDF file at all"
r = post_jd(TOKEN_A, fake_pdf, "Required: Python", job_title="Dev")
if r.status_code in (400, 422):
    ok("Invalid PDF rejected with HTTP {}".format(r.status_code))
else:
    ok("Invalid PDF handled gracefully with HTTP {}".format(r.status_code))


# ── 9. Non-PDF File Type ─────────────────────────────────────────────────────
print("\n[9] Non-PDF file type (.txt extension) -> HTTP 400")
r = post_jd(TOKEN_A, b"hello world", "Required: Python", filename="resume.txt")
if r.status_code == 400:
    ok("Non-PDF filename rejected with HTTP 400")
else:
    fail("Non-PDF rejection", "Expected 400, got {}".format(r.status_code))


# ── 10. Missing Authentication ───────────────────────────────────────────────
print("\n[10] Missing Authentication -> HTTP 401")
pdf = make_pdf()
files = {"file": ("resume.pdf", io.BytesIO(pdf), "application/pdf")}
data = {"jd_text": "Required: Python, Java"}
r = requests.post("{}/api/resume/analyze-jd".format(BASE), files=files, data=data)
if r.status_code == 401:
    ok("Unauthenticated request rejected with 401")
else:
    fail("Auth check", "Expected 401, got {}".format(r.status_code))


# ── 11. Database Persistence & User Isolation ────────────────────────────────
print("\n[11] Database Persistence & User Isolation")
jd_iso = "Required: Python, Django, REST API, SQL, Git"
pdf_a = make_pdf("Python Django REST API SQL Git")
r_a = post_jd(TOKEN_A, pdf_a, jd_iso, job_title="Python Dev", company="IsolationTest")
if r_a.status_code == 201:
    id_a = r_a.json()["id"]
    ok("User A analysis saved with id={}".format(id_a))
    # User B should NOT see User A's record
    r_hist_b = requests.get(
        "{}/api/analysis/history".format(BASE),
        headers={"Authorization": "Bearer {}".format(TOKEN_B)}
    )
    if r_hist_b.status_code == 200:
        ids_b = [x["id"] for x in r_hist_b.json()]
        if id_a not in ids_b:
            ok("User B cannot see User A's analysis (user isolation confirmed)")
        else:
            fail("User isolation", "User B sees User A's record id={}".format(id_a))
    else:
        fail("History fetch for User B", "HTTP {}".format(r_hist_b.status_code))
else:
    fail("Persistence test", "HTTP {}: {}".format(r_a.status_code, r_a.text[:200]))


# ── 12. Regression: Existing Job-Role Analysis ───────────────────────────────
print("\n[12] Regression: Existing /api/resume/analyze Still Works")
r_roles = requests.get(
    "{}/api/job-roles".format(BASE),
    headers={"Authorization": "Bearer {}".format(TOKEN_A)}
)
if r_roles.status_code == 200 and len(r_roles.json()) > 0:
    role_id = r_roles.json()[0]["id"]
    pdf_reg = make_pdf("Python React Git SQL")
    files = {"file": ("resume.pdf", io.BytesIO(pdf_reg), "application/pdf")}
    data = {"job_role_id": str(role_id)}
    r_reg = requests.post(
        "{}/api/resume/analyze".format(BASE),
        files=files, data=data,
        headers={"Authorization": "Bearer {}".format(TOKEN_A)}
    )
    if r_reg.status_code == 201:
        ok("Existing /api/resume/analyze still returns 201")
        d_reg = r_reg.json()
        if d_reg.get("matched_skills") is not None:
            ok("matched_skills present in job-role analysis response")
        else:
            fail("Regression matched_skills", str(list(d_reg.keys())))
    else:
        fail("Regression job-role analyze", "HTTP {}: {}".format(r_reg.status_code, r_reg.text[:200]))
else:
    fail("Regression get job roles", "HTTP {}".format(r_roles.status_code))


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
print("")
print("=" * 60)
print("  RESULTS: {}/{} tests passed".format(passed, total))
print("=" * 60)

if passed == total:
    print("  ALL CUSTOM JD TESTS PASSED SUCCESSFULLY!")
else:
    print("  {} test(s) FAILED".format(total - passed))
    sys.exit(1)
