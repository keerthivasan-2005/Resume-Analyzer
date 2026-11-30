import json
from typing import List, Dict, Any
from sqlalchemy.orm import Session

import models


def calculate_rating(percentage: float) -> str:
    """
    Determines performance rating category based on match percentage score.
    """
    if percentage >= 80.0:
        return "Excellent Match"
    elif percentage >= 60.0:
        return "Good Match"
    elif percentage >= 40.0:
        return "Moderate Skill Gap"
    else:
        return "Significant Skill Gap"


def calculate_skill_gap(
    extracted_skills: List[str],
    job_role_id: int,
    db: Session
) -> Dict[str, Any]:
    """
    Core business logic for calculating skill gap match percentage.
    Compares canonical resume skills against a job role's required and optional skills.
    
    Formula:
      skill_match_percentage = (matched_count / total_required_skills) * 100
    """
    # Fetch job role from database
    job_role = db.query(models.JobRole).filter(models.JobRole.id == job_role_id).first()
    if not job_role:
        raise ValueError(f"Job role with ID {job_role_id} not found.")

    # Parse required and optional skills
    required_skills = json.loads(job_role.required_skills) if job_role.required_skills else []
    optional_skills = json.loads(job_role.optional_skills) if job_role.optional_skills else []

    # Deduplicate input resume skills to prevent duplicate score inflated calculation
    unique_extracted = set(extracted_skills) if extracted_skills else set()

    # Identify matched and missing required skills
    matched_skills = [skill for skill in required_skills if skill in unique_extracted]
    missing_skills = [skill for skill in required_skills if skill not in unique_extracted]

    # Identify optional skills present in resume (does not alter required percentage)
    optional_matched_skills = [skill for skill in optional_skills if skill in unique_extracted]

    total_required = len(required_skills)
    matched_count = len(matched_skills)
    missing_count = len(missing_skills)

    # Core Formula Calculation
    if total_required > 0:
        percentage = round((matched_count / total_required) * 100.0, 2)
    else:
        percentage = 0.0

    rating = calculate_rating(percentage)

    return {
        "job_role_id": job_role.id,
        "job_role_title": job_role.title,
        "total_required_skills": total_required,
        "matched_count": matched_count,
        "missing_count": missing_count,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "optional_matched_skills": optional_matched_skills,
        "skill_match_percentage": percentage,
        "rating": rating
    }
