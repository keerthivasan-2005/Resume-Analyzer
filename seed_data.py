import json
from sqlalchemy.orm import Session
from database import engine, SessionLocal, Base
import models
from skill_engine import get_available_skills

# Canonical Job Roles Dataset utilizing canonical skills from Phase 3.1
INITIAL_JOB_ROLES = [
    {
        "title": "Full Stack Developer",
        "category": "Web Development",
        "description": "Builds end-to-end web applications combining modern frontend user interfaces with scalable backend APIs and databases.",
        "required_skills": ["JavaScript", "React", "Node.js", "REST API", "SQL", "Git", "HTML", "CSS"],
        "optional_skills": ["TypeScript", "Docker", "MongoDB", "AWS", "Tailwind CSS"],
        "min_experience": "0-2 Years"
    },
    {
        "title": "Backend Developer",
        "category": "Software Engineering",
        "description": "Designs and builds server-side business logic, database schemas, REST APIs, microservices, and system architecture.",
        "required_skills": ["Python", "Node.js", "REST API", "SQL", "PostgreSQL", "Git", "Docker"],
        "optional_skills": ["Redis", "Microservices", "AWS", "FastAPI", "CI/CD"],
        "min_experience": "0-2 Years"
    },
    {
        "title": "Frontend Developer",
        "category": "Web Development",
        "description": "Specializes in creating responsive, high-performance web user interfaces and interactive user experiences.",
        "required_skills": ["JavaScript", "React", "HTML", "CSS", "Git"],
        "optional_skills": ["TypeScript", "Redux", "Next.js", "Tailwind CSS", "Bootstrap"],
        "min_experience": "0-2 Years"
    },
    {
        "title": "Java Developer",
        "category": "Software Engineering",
        "description": "Engineers enterprise backend applications, web services, and systems using Java, Spring Boot, and relational databases.",
        "required_skills": ["Java", "Spring Boot", "REST API", "SQL", "MySQL", "Git"],
        "optional_skills": ["Microservices", "Docker", "PostgreSQL", "AWS", "CI/CD"],
        "min_experience": "0-2 Years"
    },
    {
        "title": "Python Developer",
        "category": "Software Engineering",
        "description": "Develops web services, backend APIs, data pipelines, and automation tools using Python frameworks.",
        "required_skills": ["Python", "Django", "FastAPI", "SQL", "REST API", "Git"],
        "optional_skills": ["Docker", "PostgreSQL", "Redis", "Pandas", "AWS"],
        "min_experience": "0-2 Years"
    },
    {
        "title": "AI Engineer",
        "category": "Artificial Intelligence",
        "description": "Builds, trains, and deploys artificial intelligence models, machine learning systems, and deep learning architectures.",
        "required_skills": ["Python", "Machine Learning", "Deep Learning", "TensorFlow", "PyTorch", "Git"],
        "optional_skills": ["Docker", "Pandas", "NumPy", "Scikit-Learn", "AWS"],
        "min_experience": "0-2 Years"
    },
    {
        "title": "Data Analyst",
        "category": "Data Science",
        "description": "Analyzes complex datasets, extracts actionable insights, creates visual dashboards, and aids business decision making.",
        "required_skills": ["SQL", "Python", "Data Analysis", "Pandas", "Excel", "Power BI"],
        "optional_skills": ["NumPy", "Tableau", "MySQL", "PostgreSQL"],
        "min_experience": "0-2 Years"
    }
]


def seed_job_roles(db: Session):
    print("=== STARTING JOB ROLE DATABASE SEEDING ===")
    
    # Verify canonical skill consistency
    available_skills = set(get_available_skills())
    inserted_count = 0
    skipped_count = 0

    for role_data in INITIAL_JOB_ROLES:
        # Validate skills against canonical registry
        invalid_req = [s for s in role_data["required_skills"] if s not in available_skills]
        invalid_opt = [s for s in role_data["optional_skills"] if s not in available_skills]
        
        if invalid_req or invalid_opt:
            print(f"⚠️ Warning: Role '{role_data['title']}' contains unaligned skills: {invalid_req + invalid_opt}")

        # Idempotency check: check if role already exists by title
        existing_role = db.query(models.JobRole).filter(models.JobRole.title == role_data["title"]).first()
        
        if existing_role:
            # Update existing entry cleanly
            existing_role.category = role_data["category"]
            existing_role.description = role_data["description"]
            existing_role.required_skills = json.dumps(role_data["required_skills"])
            existing_role.optional_skills = json.dumps(role_data["optional_skills"])
            existing_role.min_experience = role_data["min_experience"]
            skipped_count += 1
            print(f"[EXISTING - UPDATED] '{role_data['title']}' updated cleanly.")
        else:
            new_role = models.JobRole(
                title=role_data["title"],
                category=role_data["category"],
                description=role_data["description"],
                required_skills=json.dumps(role_data["required_skills"]),
                optional_skills=json.dumps(role_data["optional_skills"]),
                min_experience=role_data["min_experience"]
            )
            db.add(new_role)
            inserted_count += 1
            print(f"[NEW - INSERTED] '{role_data['title']}' created successfully.")

    db.commit()
    print(f"\nSeeding complete: {inserted_count} new inserted, {skipped_count} existing processed.")
    print("=== DATABASE SEEDING FINISHED ===\n")


if __name__ == "__main__":
    # Ensure database tables exist
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    try:
        seed_job_roles(db)
    finally:
        db.close()
