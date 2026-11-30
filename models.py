import datetime
from sqlalchemy import Column, Integer, String, Text, Float, DateTime, ForeignKey, text
from sqlalchemy.orm import relationship
from database import Base, engine


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    target_role = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    analyses = relationship("AnalysisResult", back_populates="user", cascade="all, delete-orphan")


class JobRole(Base):
    __tablename__ = "job_roles"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, unique=True, index=True, nullable=False)
    category = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    required_skills = Column(Text, nullable=False)  # Stored as JSON string
    optional_skills = Column(Text, nullable=True)   # Stored as JSON string
    min_experience = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class AnalysisResult(Base):
    __tablename__ = "analysis_results"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    filename = Column(String, nullable=False)
    file_size = Column(Integer, nullable=False)
    target_role = Column(String, nullable=False)
    job_role_id = Column(Integer, ForeignKey("job_roles.id", ondelete="SET NULL"), nullable=True)
    matched_skills = Column(Text, nullable=False)        # Stored as JSON string
    missing_skills = Column(Text, nullable=False)        # Stored as JSON string
    all_extracted_skills = Column(Text, nullable=False)  # Stored as JSON string
    match_percentage = Column(Float, nullable=False)
    rating = Column(String, nullable=False)
    recommendations = Column(Text, nullable=False)       # Stored as JSON string
    raw_text_snippet = Column(Text, nullable=True)
    # Custom JD Analysis columns (nullable — existing rows are unaffected)
    analysis_mode = Column(String, nullable=True, default="job_role")  # 'job_role' | 'custom_jd'
    jd_text = Column(Text, nullable=True)       # Pasted job description text
    jd_company = Column(String, nullable=True)  # Optional company name from JD
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    user = relationship("User", back_populates="analyses")
    job_role = relationship("JobRole")


def run_migrations():
    """
    Idempotent migration: adds new columns to analysis_results if they don't exist.
    Safe to call on every startup — uses PRAGMA to detect existing columns.
    """
    new_columns = [
        ("analysis_mode", "VARCHAR"),
        ("jd_text",       "TEXT"),
        ("jd_company",    "VARCHAR"),
    ]
    with engine.connect() as conn:
        result = conn.execute(text("PRAGMA table_info(analysis_results)"))
        existing = {row[1] for row in result.fetchall()}
        for col_name, col_type in new_columns:
            if col_name not in existing:
                conn.execute(text(
                    f"ALTER TABLE analysis_results ADD COLUMN {col_name} {col_type}"
                ))
        conn.commit()
