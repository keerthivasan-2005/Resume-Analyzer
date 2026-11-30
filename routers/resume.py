import json
import io
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session
import PyPDF2

from database import get_db
import models
import schemas
import auth
from skill_engine import extract_skills
from gap_analyzer import calculate_skill_gap
from recommendation_engine import generate_recommendations

router = APIRouter(
    prefix="/api/resume",
    tags=["Resume Analysis Pipeline"]
)


def format_resume_analysis_response(
    record: models.AnalysisResult,
    message: Optional[str] = None
) -> schemas.AnalysisResponse:
    matched = json.loads(record.matched_skills) if record.matched_skills else []
    missing = json.loads(record.missing_skills) if record.missing_skills else []
    all_extracted = json.loads(record.all_extracted_skills) if record.all_extracted_skills else []
    recs = json.loads(record.recommendations) if record.recommendations else []
    
    recommendation_items = []
    for r in recs:
        recommendation_items.append(schemas.RecommendationItem(
            skill=r.get("skill", ""),
            priority=r.get("priority", "High"),
            reason=r.get("reason", ""),
            recommended_topics=r.get("recommended_topics", [])
        ))

    return schemas.AnalysisResponse(
        id=record.id,
        user_id=record.user_id,
        job_role_id=record.job_role_id,
        filename=record.filename,
        file_size=record.file_size,
        target_role=record.target_role,
        matched_skills=matched,
        missing_skills=missing,
        optional_matched_skills=[],
        all_extracted_skills=all_extracted,
        match_percentage=record.match_percentage,
        rating=record.rating,
        recommendations=recommendation_items,
        message=message,
        created_at=record.created_at
    )


@router.post("/analyze", response_model=schemas.AnalysisResponse, status_code=status.HTTP_201_CREATED)
async def analyze_resume_upload(
    file: UploadFile = File(...),
    job_role_id: int = Form(...),
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """
    Complete Resume Upload Analysis Pipeline:
    PDF Upload -> File Validation -> PyPDF2 Text Extraction -> Skill Extraction ->
    Job Role Fetch -> Skill Gap Calculation -> Recommendation Generation -> DB Persistence -> Response
    """
    # 1. File extension validation
    filename = file.filename or "resume.pdf"
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are supported."
        )

    # 2. Read contents & validate empty file / size limit (10MB max)
    contents = await file.read()
    file_size = len(contents)

    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty."
        )

    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File size exceeds maximum allowed limit of 10 MB."
        )

    # 3. Validate job role exists
    job_role = db.query(models.JobRole).filter(models.JobRole.id == job_role_id).first()
    if not job_role:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job role with ID {job_role_id} not found."
        )

    # 4. Extract text from PDF with error handling for corrupt/encrypted files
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
            detail="Failed to parse PDF file. The file may be corrupt or encrypted."
        )

    # 5. Extract Skills using Skill Extraction Engine (Phase 3.1)
    extracted_skills = extract_skills(resume_text)
    message_note = None
    if len(extracted_skills) == 0:
        message_note = "No recognized skills found in resume."

    # 6. Calculate Skill Gap (Phase 3.4)
    gap_res = calculate_skill_gap(
        extracted_skills=extracted_skills,
        job_role_id=job_role.id,
        db=db
    )

    # 7. Generate Recommendations (Phase 3.5)
    recommendations_list = generate_recommendations(
        missing_required_skills=gap_res["missing_skills"]
    )

    # 8. Save Analysis Result to Database for authenticated user
    analysis_record = models.AnalysisResult(
        user_id=current_user.id,
        job_role_id=job_role.id,
        filename=filename,
        file_size=file_size,
        target_role=job_role.title,
        matched_skills=json.dumps(gap_res["matched_skills"]),
        missing_skills=json.dumps(gap_res["missing_skills"]),
        all_extracted_skills=json.dumps(extracted_skills),
        match_percentage=gap_res["skill_match_percentage"],
        rating=gap_res["rating"],
        recommendations=json.dumps(recommendations_list)
    )

    db.add(analysis_record)
    db.commit()
    db.refresh(analysis_record)

    # 9. Return structured response
    return format_resume_analysis_response(analysis_record, message=message_note)
