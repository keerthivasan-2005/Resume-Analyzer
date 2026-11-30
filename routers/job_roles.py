import json
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
import models
import schemas

router = APIRouter(
    prefix="/api/job-roles",
    tags=["Job Roles"]
)


def format_job_role_response(role: models.JobRole) -> schemas.JobRoleResponse:
    req_skills = json.loads(role.required_skills) if role.required_skills else []
    opt_skills = json.loads(role.optional_skills) if role.optional_skills else []
    return schemas.JobRoleResponse(
        id=role.id,
        title=role.title,
        category=role.category,
        description=role.description,
        required_skills=req_skills,
        optional_skills=opt_skills,
        min_experience=role.min_experience
    )


@router.get("", response_model=List[schemas.JobRoleResponse])
@router.get("/", response_model=List[schemas.JobRoleResponse], include_in_schema=False)
def get_all_job_roles(db: Session = Depends(get_db)):
    """
    Returns a list of all available job roles stored in the database.
    """
    roles = db.query(models.JobRole).all()
    return [format_job_role_response(r) for r in roles]


@router.get("/{role_id}", response_model=schemas.JobRoleResponse)
def get_job_role_by_id(role_id: int, db: Session = Depends(get_db)):
    """
    Returns a specific job role by ID. Returns 404 if the ID does not exist.
    """
    role = db.query(models.JobRole).filter(models.JobRole.id == role_id).first()
    if not role:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job role with ID {role_id} not found."
        )
    return format_job_role_response(role)
