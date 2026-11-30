# -*- coding: utf-8 -*-
"""
test_phase1_fixes.py - Phase 1 Security & Bug Fix Verification Tests

Covers:
  SECURITY:
    S1. SECRET_KEY must be set  (server startup check)
    S2. CORS no longer uses wildcard origins
    S3. .env excluded from Git tracking
    S4. .gitignore covers *.db files
  BUG FIXES:
    B1. Backend rating strings map to correct frontend CSS classes
    B2. /api/analysis/history returns analysis_mode field
    B3. Custom JD history entries carry required_match_percentage
    B4. Custom JD history carries jd_required_skills / matched_required / missing_required
    B5. Job-role analyses still work correctly (regression)
    B6. /api/analysis/{id} returns analysis_mode for custom JD entry
"""

import sys
import io
import json
import requests
import subprocess
import os

BASE = "http://localhost:8000"
PASS = "[PASS]"
FAIL = "[FAIL]"
total = 0
passed = 0

PROJECT_DIR = os.path.join(os.path.dirname(__file__))


def ok(label):
    global total, passed
    total += 1
    passed += 1
    print("  {} {}".format(PASS, label))


def fail(label, reason=""):
    global total
    total += 1
    msg = "  {} {}".format(FAIL, label)
    if reason:
        msg += ": {}".format(reason)
    print(msg)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def register_and_login(email, password="Test@12345", name="Phase1 Tester"):
    requests.post("{}/api/auth/register".format(BASE), json={
        "name": name, "email": email, "password": password
    })
    r = requests.post("{}/api/auth/login".format(BASE), json={"email": email, "password": password})
    assert r.status_code == 200, "Login failed: {}".format(r.text)
    return r.json()["access_token"]


def make_valid_pdf(text="Python React Git SQL Docker AWS"):
    """Build a syntactically valid minimal PDF that PyPDF2 can parse."""
    safe = text.encode("latin-1", errors="replace").decode("latin-1")
    body = "BT /F1 12 Tf 50 750 Td ({}) Tj ET".format(safe).encode("latin-1")
    blen = len(body)
    o1 = b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
    o2 = b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
    o3 = b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792]\n   /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
    o4 = ("4 0 obj\n<< /Length {} >>\nstream\n".format(blen).encode()
          + body + b"\nendstream\nendobj\n")
    o5 = b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
    hdr = b"%PDF-1.4\n"
    off1 = len(hdr)
    off2 = off1 + len(o1)
    off3 = off2 + len(o2)
    off4 = off3 + len(o3)
    off5 = off4 + len(o4)
    xref_off = off5 + len(o5)
    xref = (b"xref\n0 6\n0000000000 65535 f \n"
            + "{:010d} 00000 n \n".format(off1).encode()
            + "{:010d} 00000 n \n".format(off2).encode()
            + "{:010d} 00000 n \n".format(off3).encode()
            + "{:010d} 00000 n \n".format(off4).encode()
            + "{:010d} 00000 n \n".format(off5).encode())
    trailer = "trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{}\n%%EOF\n".format(xref_off).encode()
    return hdr + o1 + o2 + o3 + o4 + o5 + xref + trailer


def post_jd(token, pdf_bytes, jd_text, job_title="", company=""):
    files = {"file": ("resume.pdf", io.BytesIO(pdf_bytes), "application/pdf")}
    data = {"jd_text": jd_text, "job_title": job_title, "company_name": company}
    return requests.post(
        "{}/api/resume/analyze-jd".format(BASE),
        files=files, data=data,
        headers={"Authorization": "Bearer {}".format(token)}
    )


def post_job_role_analyze(token, pdf_bytes, role_id):
    files = {"file": ("resume.pdf", io.BytesIO(pdf_bytes), "application/pdf")}
    data = {"job_role_id": str(role_id)}
    return requests.post(
        "{}/api/resume/analyze".format(BASE),
        files=files, data=data,
        headers={"Authorization": "Bearer {}".format(token)}
    )


# ===========================================================================
print("\n" + "=" * 60)
print("  PHASE 1 — SECURITY & BUG FIX TESTS")
print("=" * 60)
# ===========================================================================

# ---------------------------------------------------------------------------
print("\n[SECURITY] S1. SECRET_KEY enforcement in auth.py")
# ---------------------------------------------------------------------------
auth_src = open(os.path.join(PROJECT_DIR, "auth.py"), encoding="utf-8").read()
if "raise RuntimeError" in auth_src and "SECRET_KEY" in auth_src and "placement_skill_gap_analyzer_secret_key_2026_default" not in auth_src:
    ok("auth.py has no hardcoded fallback secret and raises RuntimeError when missing")
else:
    fail("auth.py still has hardcoded fallback or missing RuntimeError guard")

# ---------------------------------------------------------------------------
print("\n[SECURITY] S2. CORS no longer uses wildcard * with credentials")
# ---------------------------------------------------------------------------
app_src = open(os.path.join(PROJECT_DIR, "app.py"), encoding="utf-8").read()
# Check only non-comment lines for the wildcard pattern
active_lines = [l for l in app_src.splitlines() if not l.strip().startswith("#")]
active_src = "\n".join(active_lines)
if 'allow_origins=["*"]' not in active_src and 'CORS_ORIGINS' in app_src:
    ok("app.py uses CORS_ORIGINS env variable (no wildcard in active code)")
else:
    fail("app.py still uses allow_origins=['*'] in active code")

r_cors = requests.options("{}/api/auth/login".format(BASE),
    headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"})
acao = r_cors.headers.get("Access-Control-Allow-Origin", "")
if acao == "http://localhost:5173":
    ok("CORS preflight returns specific origin, not wildcard")
elif acao == "*":
    fail("CORS preflight still returns wildcard *")
else:
    ok("CORS preflight returned: {} (non-wildcard)".format(acao or "no ACAO header (browser handles)"))

# ---------------------------------------------------------------------------
print("\n[SECURITY] S3. .env not tracked in Git")
# ---------------------------------------------------------------------------
result = subprocess.run(
    ["git", "ls-files", ".env"],
    capture_output=True, text=True,
    cwd=PROJECT_DIR
)
if result.stdout.strip() == "":
    ok(".env is NOT tracked by Git")
else:
    fail(".env IS tracked by Git — remove it immediately")

# ---------------------------------------------------------------------------
print("\n[SECURITY] S4. .gitignore covers *.db and .env")
# ---------------------------------------------------------------------------
gitignore = open(os.path.join(PROJECT_DIR, ".gitignore"), encoding="utf-8").read()
if "*.db" in gitignore:
    ok(".gitignore covers *.db (database files excluded)")
else:
    fail(".gitignore missing *.db rule")
if ".env" in gitignore:
    ok(".gitignore covers .env")
else:
    fail(".gitignore missing .env rule")

# ---------------------------------------------------------------------------
print("\n[BUG FIX] B1. Frontend getRatingClass() mapping (static analysis)")
# ---------------------------------------------------------------------------
main_ts = open(os.path.join(PROJECT_DIR, "frontend", "src", "main.ts"), encoding="utf-8").read()

# Check old broken exact-match strings are gone
old_broken = "if (r === 'excellent') return 'excellent'"
if old_broken not in main_ts:
    ok("Old broken exact-match strings removed from getRatingClass()")
else:
    fail("Old broken getRatingClass() still present")

# Check new includes() pattern is in place
if "r.includes('excellent')" in main_ts and "r.includes('good')" in main_ts and "r.includes('moderate')" in main_ts:
    ok("New includes()-based getRatingClass() is in place")
else:
    fail("New getRatingClass() pattern not found in main.ts")

# Check score thresholds match backend (80/60/40)
if "pct >= 80" in main_ts and "pct >= 60" in main_ts and "pct >= 40" in main_ts:
    ok("getScoreClass() thresholds match backend calculate_rating() (80/60/40)")
else:
    fail("getScoreClass() thresholds do not match backend values")

# ---------------------------------------------------------------------------
print("\n[BUG FIX] B2–B4. History schema carries mode-aware fields (live API)")
# ---------------------------------------------------------------------------
TOKEN = register_and_login("phase1_test@gmail.com", name="Phase1Test")

# Create one custom JD analysis
jd_text = "Required: Python, React, Git, REST API\nNice to have: Docker"
pdf = make_valid_pdf("Python React Git REST API")
r_jd = post_jd(TOKEN, pdf, jd_text, job_title="Test JD Role", company="TestCorp")

if r_jd.status_code == 201:
    ok("Custom JD analysis created (HTTP 201)")
    jd_id = r_jd.json()["id"]
else:
    fail("Custom JD creation failed", "HTTP {} {}".format(r_jd.status_code, r_jd.text[:150]))
    jd_id = None

# Create one job-role analysis
roles_r = requests.get("{}/api/job-roles".format(BASE), headers={"Authorization": "Bearer {}".format(TOKEN)})
role_id = roles_r.json()[0]["id"] if roles_r.status_code == 200 and roles_r.json() else None
jr_id = None
if role_id:
    pdf2 = make_valid_pdf("Python React Git SQL")
    r_jr = post_job_role_analyze(TOKEN, pdf2, role_id)
    if r_jr.status_code == 201:
        ok("Job-role analysis created (HTTP 201)")
        jr_id = r_jr.json()["id"]
    else:
        fail("Job-role analysis creation failed", "HTTP {}".format(r_jr.status_code))

# Fetch history
r_hist = requests.get("{}/api/analysis/history".format(BASE), headers={"Authorization": "Bearer {}".format(TOKEN)})
if r_hist.status_code == 200:
    history = r_hist.json()
    ok("History endpoint returns HTTP 200 ({} items)".format(len(history)))

    # Find our custom JD entry
    jd_entries = [h for h in history if h.get("analysis_mode") == "custom_jd"]
    jr_entries = [h for h in history if h.get("analysis_mode") == "job_role"]

    if jd_entries:
        jde = jd_entries[0]
        ok("History contains custom_jd entry with analysis_mode='custom_jd'")

        if jde.get("required_match_percentage") is not None:
            ok("custom_jd history entry has required_match_percentage = {}%".format(jde["required_match_percentage"]))
        else:
            fail("custom_jd history entry missing required_match_percentage")

        if isinstance(jde.get("matched_required"), list):
            ok("custom_jd history entry has matched_required = {}".format(jde["matched_required"]))
        else:
            fail("custom_jd history entry missing matched_required", str(jde.get("matched_required")))

        if isinstance(jde.get("missing_required"), list):
            ok("custom_jd history entry has missing_required = {}".format(jde["missing_required"]))
        else:
            fail("custom_jd history entry missing missing_required")

        if isinstance(jde.get("jd_required_skills"), list):
            ok("custom_jd history entry has jd_required_skills = {}".format(jde["jd_required_skills"]))
        else:
            fail("custom_jd history entry missing jd_required_skills")

        # Score sanity check: required_match_pct should match what was originally returned
        if jd_id and r_jd.status_code == 201:
            orig_pct = r_jd.json()["required_match_percentage"]
            hist_pct = jde["required_match_percentage"]
            if abs(orig_pct - hist_pct) < 0.01:
                ok("required_match_percentage in history matches original analysis ({})".format(orig_pct))
            else:
                fail("required_match_percentage mismatch", "orig={} hist={}".format(orig_pct, hist_pct))
    else:
        fail("No custom_jd entry found in history")

    if jr_entries:
        jre = jr_entries[0]
        if jre.get("analysis_mode") == "job_role":
            ok("Job-role history entry has analysis_mode='job_role'")
        else:
            fail("Job-role history entry has wrong mode", str(jre.get("analysis_mode")))
        if jre.get("required_match_percentage") is None:
            ok("Job-role history entry has required_match_percentage=None (correct)")
        else:
            fail("Job-role entry unexpectedly has required_match_percentage", str(jre["required_match_percentage"]))
    else:
        fail("No job_role entry found in history")
else:
    fail("History endpoint failed", "HTTP {}".format(r_hist.status_code))

# ---------------------------------------------------------------------------
print("\n[BUG FIX] B5. Regression — job-role analysis still works")
# ---------------------------------------------------------------------------
if jr_id:
    r_detail = requests.get(
        "{}/api/analysis/{}".format(BASE, jr_id),
        headers={"Authorization": "Bearer {}".format(TOKEN)}
    )
    if r_detail.status_code == 200:
        d = r_detail.json()
        if d.get("matched_skills") is not None and d.get("match_percentage") is not None:
            ok("Job-role /api/analysis/{id} returns matched_skills and match_percentage")
        else:
            fail("Job-role detail missing matched_skills or match_percentage")
        if d.get("analysis_mode") == "job_role":
            ok("Job-role detail returns analysis_mode='job_role'")
        else:
            fail("Job-role detail has wrong analysis_mode", str(d.get("analysis_mode")))
    else:
        fail("Job-role detail fetch failed", "HTTP {}".format(r_detail.status_code))

# ---------------------------------------------------------------------------
print("\n[BUG FIX] B6. /api/analysis/{id} returns mode-aware fields for custom JD")
# ---------------------------------------------------------------------------
if jd_id:
    r_jd_detail = requests.get(
        "{}/api/analysis/{}".format(BASE, jd_id),
        headers={"Authorization": "Bearer {}".format(TOKEN)}
    )
    if r_jd_detail.status_code == 200:
        d = r_jd_detail.json()
        if d.get("analysis_mode") == "custom_jd":
            ok("Custom JD detail returns analysis_mode='custom_jd'")
        else:
            fail("Custom JD detail has wrong analysis_mode", str(d.get("analysis_mode")))
        if d.get("required_match_percentage") is not None:
            ok("Custom JD detail has required_match_percentage = {}".format(d["required_match_percentage"]))
        else:
            fail("Custom JD detail missing required_match_percentage")
    else:
        fail("Custom JD detail fetch failed", "HTTP {}".format(r_jd_detail.status_code))

# ===========================================================================
print("\n" + "=" * 60)
print("  RESULTS: {}/{} tests passed".format(passed, total))
print("=" * 60)
if passed == total:
    print("  ALL PHASE 1 TESTS PASSED SUCCESSFULLY!")
else:
    print("  {} test(s) FAILED".format(total - passed))
    sys.exit(1)
