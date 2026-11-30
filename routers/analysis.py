import json
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
import models
import schemas
import auth
from gap_analyzer import calculate_skill_gap
from recommendation_engine import generate_recommendations

router = APIRouter(
    prefix="/api/analysis",
    tags=["Analysis & History"]
)


def format_analysis_response(record: models.AnalysisResult) -> schemas.AnalysisResponse:
    """
    Builds an AnalysisResponse from a DB record, handling both 'job_role' and
    'custom_jd' analysis modes correctly.

    For custom_jd records the primary match data lives in matched_skills /
    missing_skills (required-skill comparison) which is what the job-role mode
    also stores — so the base fields are always consistent.  The extra JD-
    specific fields are additionally populated from the stored JSON columns so
    the history and detail views can render mode-specific UI.
    """
    matched       = json.loads(record.matched_skills)       if record.matched_skills       else []
    missing       = json.loads(record.missing_skills)       if record.missing_skills       else []
    all_extracted = json.loads(record.all_extracted_skills) if record.all_extracted_skills else []
    recs          = json.loads(record.recommendations)      if record.recommendations      else []

    recommendation_items = [
        schemas.RecommendationItem(
            skill=r.get("skill", ""),
            priority=r.get("priority", "Medium"),
            reason=r.get("reason", ""),
            recommended_topics=r.get("recommended_topics", [])
        )
        for r in recs
    ]

    mode = getattr(record, "analysis_mode", None) or "job_role"

    # --- Mode-aware extra fields ---
    # For custom_jd the stored matched_skills == matched_required, and
    # missing_skills == missing_required (see custom_jd.py).
    # required_match_percentage == match_percentage for custom_jd.
    jd_required_skills   = None
    jd_preferred_skills  = None
    matched_required     = None
    missing_required     = None
    required_match_pct   = None

    if mode == "custom_jd":
        # required match data is stored in the base columns (see custom_jd router)
        matched_required    = matched
        missing_required    = missing
        required_match_pct  = record.match_percentage
        # jd_text column holds the raw JD; we don't need to surface it here
        # but we surface the skill lists so the frontend can render them.
        # (These are stored only via CustomJDAnalysisResponse; history entries
        #  don't re-store jd_required separately, so we derive from stored data.)
        jd_required_skills  = sorted(set(matched_required + missing_required))
        jd_preferred_skills = []  # preferred skills not separately stored in base columns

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
        created_at=record.created_at,
        # mode-aware fields
        analysis_mode=mode,
        jd_company=getattr(record, "jd_company", None),
        jd_required_skills=jd_required_skills,
        jd_preferred_skills=jd_preferred_skills,
        matched_required=matched_required,
        missing_required=missing_required,
        required_match_percentage=required_match_pct,
    )


@router.post("/run", response_model=schemas.AnalysisResponse, status_code=status.HTTP_201_CREATED)
def run_analysis_endpoint(
    payload: schemas.AnalysisRunRequest,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """
    Performs skill gap analysis, generates recommendations, and saves the result for the authenticated user.
    """
    try:
        gap_res = calculate_skill_gap(
            extracted_skills=payload.extracted_skills,
            job_role_id=payload.job_role_id,
            db=db
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )

    # Generate recommendations for missing required skills
    recommendations_list = generate_recommendations(
        missing_required_skills=gap_res["missing_skills"]
    )

    # Create & Save AnalysisResult record
    analysis_record = models.AnalysisResult(
        user_id=current_user.id,
        job_role_id=gap_res["job_role_id"],
        filename=payload.filename or "uploaded_resume.pdf",
        file_size=payload.file_size or 1024,
        target_role=gap_res["job_role_title"],
        matched_skills=json.dumps(gap_res["matched_skills"]),
        missing_skills=json.dumps(gap_res["missing_skills"]),
        all_extracted_skills=json.dumps(payload.extracted_skills),
        match_percentage=gap_res["skill_match_percentage"],
        rating=gap_res["rating"],
        recommendations=json.dumps(recommendations_list)
    )

    db.add(analysis_record)
    db.commit()
    db.refresh(analysis_record)

    return format_analysis_response(analysis_record)


@router.get("/history", response_model=List[schemas.AnalysisResponse])
def get_user_analysis_history(
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """
    Retrieves history of previous analysis records belonging exclusively to the authenticated user.
    """
    records = db.query(models.AnalysisResult)\
        .filter(models.AnalysisResult.user_id == current_user.id)\
        .order_by(models.AnalysisResult.created_at.desc())\
        .all()

    return [format_analysis_response(r) for r in records]


@router.get("/{analysis_id}", response_model=schemas.AnalysisResponse)
def get_analysis_by_id(
    analysis_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(get_db)
):
    """
    Retrieves a specific analysis record by ID. Enforces user isolation so User A cannot read User B's record.
    """
    record = db.query(models.AnalysisResult).filter(models.AnalysisResult.id == analysis_id).first()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Analysis record with ID {analysis_id} not found."
        )

    if record.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this analysis record."
        )

    return format_analysis_response(record)
