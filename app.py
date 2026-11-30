import os
from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
import PyPDF2
import io
from dotenv import load_dotenv

load_dotenv()

from database import engine, get_db, Base
import models
import schemas
import auth
from skill_engine import extract_skills, get_available_skills
from routers import job_roles, skill_gap, analysis, resume, custom_jd

# Ensure database tables exist
Base.metadata.create_all(bind=engine)

# Apply incremental column migrations (idempotent, safe to run every startup)
from models import run_migrations
run_migrations()

app = FastAPI(
    title="AI-Powered Placement & Skill Gap Analyzer API",
    version="1.0.0"
)

# ---------------------------------------------------------------------------
# SECURITY: CORS configuration
# allow_origins=["*"] combined with allow_credentials=True is a browser
# security violation — browsers will block such responses.
# We read allowed origins from CORS_ORIGINS env var (comma-separated list).
# Default is permissive for local development only.
# In production, set CORS_ORIGINS=https://your-frontend-domain.com
# ---------------------------------------------------------------------------
_raw_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:4173,http://127.0.0.1:5173")
ALLOWED_ORIGINS: list[str] = [o.strip() for o in _raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)

# Include Routers
app.include_router(job_roles.router)
app.include_router(skill_gap.router)
app.include_router(analysis.router)
app.include_router(resume.router)
app.include_router(custom_jd.router)


@app.get("/")
def home():
    return {
        "status": "online",
        "message": "Resume Analyzer API is running"
    }


# --- AUTHENTICATION ENDPOINTS (PRESERVED) ---

@app.post("/api/auth/register", response_model=schemas.Token, status_code=status.HTTP_201_CREATED)
def register(user_data: schemas.UserCreate, db: Session = Depends(get_db)):
    existing_user = db.query(models.User).filter(models.User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email address already exists."
        )
    
    hashed_pwd = auth.hash_password(user_data.password)
    new_user = models.User(
        name=user_data.name,
        email=user_data.email.lower(),
        hashed_password=hashed_pwd,
        target_role=user_data.target_role
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    access_token = auth.create_access_token(data={"sub": new_user.email})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": new_user
    }


@app.post("/api/auth/login", response_model=schemas.Token)
def login(login_data: schemas.UserLogin, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == login_data.email.lower()).first()
    if not user or not auth.verify_password(login_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password."
        )
    
    access_token = auth.create_access_token(data={"sub": user.email})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user
    }


@app.get("/api/auth/me", response_model=schemas.UserResponse)
def get_me(current_user: models.User = Depends(auth.get_current_user)):
    return current_user


# --- EXISTING UNPROTECTED ANALYZE ENDPOINT (PRESERVED FOR BACKWARD COMPATIBILITY) ---

@app.post("/analyze")
async def analyze_resume(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        return {
            "success": False,
            "message": "Please upload a PDF resume."
        }

    contents = await file.read()
    pdf_file = io.BytesIO(contents)
    try:
        reader = PyPDF2.PdfReader(pdf_file)
        resume_text = ""
        for page in reader.pages:
            text = page.extract_text()
            if text:
                resume_text += text + "\n"
    except Exception as e:
        return {
            "success": False,
            "message": f"Failed to parse PDF file: {str(e)}"
        }

    found_skills = extract_skills(resume_text)
    all_supported_skills = get_available_skills()
    missing_skills = [s for s in all_supported_skills if s not in found_skills]

    found_count = len(found_skills)
    total_skills = len(all_supported_skills)
    score = (found_count / total_skills * 100) if total_skills > 0 else 0.0

    if score >= 35:
        rating = "Excellent"
    elif score >= 20:
        rating = "Good"
    elif score >= 10:
        rating = "Average"
    else:
        rating = "Needs Improvement"

    suggestions = [f"Learn {skill}" for skill in missing_skills[:10]]

    return {
        "success": True,
        "filename": file.filename,
        "score": round(score, 2),
        "rating": rating,
        "skills_found": found_skills,
        "skills_missing": missing_skills,
        "suggestions": suggestions
    }