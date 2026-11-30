"""
routers/custom_jd.py — Custom Job Description Analysis Endpoint

POST /api/resume/analyze-jd
  - Accepts: PDF resume (UploadFile) + pasted JD text + optional job title & company (Form fields)
  - Reuses: PDF validation, PyPDF2 text extraction, extract_skills(), generate_recommendations()
  - Does NOT depend on the JobRole table
  - Saves result to analysis_results with analysis_mode='custom_jd'
  - Returns CustomJDAnalysisResponse
"""

import json
import io
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session
import PyPDF2

from database import get_db
import models
import schemas
import auth
from skill_engine import extract_skills
from gap_analyzer import calculate_rating
from recommendation_engine import generate_recommendations
from jd_parser import parse_jd

router = APIRouter(
    prefix="/api/resume",
    tags=["Custom JD Analysis"]
)

MAX_FILE_SIZE = 10 * 1024 * 1024      # 10 MB
MAX_JD_LENGTH = 20_000                 # 20 000 characters — reasonable JD cap


@router.post(
    "/analyze-jd",
    response_model=schemas.CustomJDAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Analyze resume against a custom pasted job description",
)
async def analyze_resume_against_jd(
    file: UploadFile = File(..., description="PDF resume file"),
    jd_text: str = Form(..., description="Full job description text pasted from LinkedIn / Naukri"),
    job_title: Optional[str] = Form(None, description="Optional job title from the posting"),
    company_name: Optional[str] = Form(None, description="Optional company name from the posting"),
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db),
):
    """
    Full Custom JD Analysis Pipeline:
    PDF Upload → Validation → PyPDF2 Text Extraction → Resume Skill Extraction →
    JD Parsing (required vs preferred) → Gap Comparison → Recommendations → DB Save → Response
    """

    # ── 1. PDF File Validation ──────────────────────────────────────────────
    filename = (file.filename or "resume.pdf").strip()
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are accepted. Please upload a .pdf resume.",
        )

    contents = await file.read()
    file_size = len(contents)

    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded PDF file is empty.",
        )
    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File size exceeds the 10 MB maximum allowed limit.",
        )

    # ── 2. Job Description Validation ───────────────────────────────────────
    jd_stripped = jd_text.strip() if jd_text else ""
    if not jd_stripped:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Job description cannot be empty. Please paste the full JD text.",
        )
    if len(jd_stripped) > MAX_JD_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Job description is too long ({len(jd_stripped)} chars). Maximum is {MAX_JD_LENGTH} characters.",
        )

    # Sanitise optional metadata
    job_title_clean = (job_title or "Custom Job Role").strip() or "Custom Job Role"
    company_name_clean = (company_name or "").strip() or None

    # ── 3. PDF Text Extraction ──────────────────────────────────────────────
    pdf_file = io.BytesIO(contents)
    resume_text = ""
    try:
        reader = PyPDF2.PdfReader(pdf_file)
        for page in reader.pages:
            text = page.extract_text()
            if text:
                resume_text += text + "\n"
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to parse the PDF. The file may be corrupt, password-protected, or not a valid PDF.",
        )

    # ── 4. Extract Resume Skills ────────────────────────────────────────────
    resume_skills = extract_skills(resume_text)
    message_note: Optional[str] = None
    if not resume_skills:
        message_note = "No recognized technical skills were found in the resume."

    # ── 5. Parse Job Description ────────────────────────────────────────────
    jd_parsed = parse_jd(jd_stripped)
    jd_required = jd_parsed["required_skills"]
    jd_preferred = jd_parsed["preferred_skills"]
    jd_all = jd_parsed["all_jd_skills"]
    experience_requirements = jd_parsed["experience_requirements"]

    if not jd_all:
        message_note = (
            message_note or ""
        ) + " No recognized technical skills were found in the job description."

    # ── 6. Skill Gap Comparison ─────────────────────────────────────────────
    resume_set = set(resume_skills)

    matched_required = sorted([s for s in jd_required if s in resume_set])
    missing_required = sorted([s for s in jd_required if s not in resume_set])
    matched_preferred = sorted([s for s in jd_preferred if s in resume_set])
    missing_preferred = sorted([s for s in jd_preferred if s not in resume_set])

    # ── 7. Score Calculation ────────────────────────────────────────────────
    # Primary score: based ONLY on required skills (transparent formula)
    total_required = len(jd_required)
    if total_required > 0:
        required_pct = round((len(matched_required) / total_required) * 100.0, 2)
    else:
        required_pct = 0.0

    # Secondary score: preferred skills (displayed separately, not mixed in)
    total_preferred = len(jd_preferred)
    if total_preferred > 0:
        preferred_pct: Optional[float] = round(
            (len(matched_preferred) / total_preferred) * 100.0, 2
        )
    else:
        preferred_pct = None

    rating = calculate_rating(required_pct)

    # ── 8. Generate Recommendations ─────────────────────────────────────────
    recommendations = generate_recommendations(
        missing_required_skills=missing_required,
        missing_optional_skills=missing_preferred,
    )

    # ── 9. Persist to Database ──────────────────────────────────────────────
    # We store:
    #   target_role         = job_title_clean
    #   matched_skills      = matched_required   (primary gap data)
    #   missing_skills      = missing_required
    #   all_extracted_skills= resume_skills
    #   match_percentage    = required_pct
    #   jd_text             = jd_stripped (capped to avoid huge DB rows)
    #   jd_company          = company_name_clean
    #   analysis_mode       = "custom_jd"
    # We store preferred skill data inside the recommendations JSON.

    analysis_record = models.AnalysisResult(
        user_id=current_user.id,
        job_role_id=None,                           # not linked to a predefined JobRole
        filename=filename,
        file_size=file_size,
        target_role=job_title_clean,
        matched_skills=json.dumps(matched_required),
        missing_skills=json.dumps(missing_required),
        all_extracted_skills=json.dumps(resume_skills),
        match_percentage=required_pct,
        rating=rating,
        recommendations=json.dumps(recommendations),
        analysis_mode="custom_jd",
        jd_text=jd_stripped[:5000],                # store first 5 000 chars only
        jd_company=company_name_clean,
    )

    db.add(analysis_record)
    db.commit()
    db.refresh(analysis_record)

    # ── 10. Build and Return Response ───────────────────────────────────────
    rec_items = [
        schemas.RecommendationItem(
            skill=r["skill"],
            priority=r["priority"],
            reason=r["reason"],
            recommended_topics=r["recommended_topics"],
        )
        for r in recommendations
    ]

    return schemas.CustomJDAnalysisResponse(
        id=analysis_record.id,
        user_id=analysis_record.user_id,
        filename=analysis_record.filename,
        file_size=analysis_record.file_size,
        analysis_mode="custom_jd",
        job_title=job_title_clean,
        company_name=company_name_clean,
        jd_required_skills=jd_required,
        jd_preferred_skills=jd_preferred,
        jd_all_skills=jd_all,
        resume_skills=resume_skills,
        matched_required=matched_required,
        missing_required=missing_required,
        matched_preferred=matched_preferred,
        missing_preferred=missing_preferred,
        required_match_percentage=required_pct,
        preferred_match_percentage=preferred_pct,
        rating=rating,
        experience_requirements=experience_requirements,
        recommendations=rec_items,
        message=message_note.strip() if message_note else None,
        created_at=analysis_record.created_at,
    )
