from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
import schemas
from gap_analyzer import calculate_skill_gap

router = APIRouter(
    prefix="/api/skill-gap",
    tags=["Skill Gap Calculation"]
)


@router.post("/calculate", response_model=schemas.SkillGapResponse)
def calculate_gap_endpoint(
    payload: schemas.SkillGapRequest,
    db: Session = Depends(get_db)
):
    """
    Calculates the skill gap and match percentage between extracted resume skills
    and a target job role. Returns HTTP 404 if the job role ID is invalid.
    """
    try:
        result = calculate_skill_gap(
            extracted_skills=payload.extracted_skills,
            job_role_id=payload.job_role_id,
            db=db
        )
        return result
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
