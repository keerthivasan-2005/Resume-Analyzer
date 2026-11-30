import re
import os
from typing import List, Set, Dict

# Centralized Master Skill Dictionary mapping Canonical Name to Regex Pattern
MASTER_SKILLS_REGISTRY: Dict[str, str] = {
    # Programming Languages
    "Java": r"\bjava\b",
    "Python": r"\bpython(?:3)?\b",
    "JavaScript": r"\b(javascript|js|ecmascript)\b",
    "TypeScript": r"\b(typescript|ts)\b",
    "C": r"\bc\b",
    "C++": r"\bc\+\+\b",
    "C#": r"\bc#\b",
    "Go": r"\b(golang|go)\b",
    "Rust": r"\brust\b",
    "PHP": r"\bphp\b",
    "Ruby": r"\bruby\b",
    "Kotlin": r"\bkotlin\b",
    "Swift": r"\bswift\b",

    # Frontend Frameworks & Web Tech
    "React": r"\b(react|reactjs|react\.js)\b",
    "Angular": r"\b(angular|angularjs|angular\.js)\b",
    "Vue.js": r"\b(vue|vuejs|vue\.js)\b",
    "HTML": r"\bhtml(?:5)?\b",
    "CSS": r"\bcss(?:3)?\b",
    "Tailwind CSS": r"\btailwind(?:\s*css)?\b",
    "Bootstrap": r"\bbootstrap\b",
    "Next.js": r"\b(next|nextjs|next\.js)\b",
    "Redux": r"\bredux\b",

    # Backend Frameworks & Tech
    "Spring Boot": r"\bspring\s*boot\b",
    "Spring": r"\bspring\s*(?:framework|mvc)?\b",
    "Node.js": r"\b(node|nodejs|node\.js)\b",
    "Express.js": r"\b(express|expressjs|express\.js)\b",
    "FastAPI": r"\bfastapi\b",
    "Django": r"\bdjango\b",
    "Flask": r"\bflask\b",
    "REST API": r"\b(rest|restful)\s*(api|apis|web services)?\b",
    "GraphQL": r"\bgraphql\b",
    "Microservices": r"\bmicroservices\b",

    # Databases & Storage
    "MySQL": r"\bmysql\b",
    "PostgreSQL": r"\b(postgresql|postgres)\b",
    "SQL": r"\bsql\b",
    "MongoDB": r"\b(mongodb|mongo)\b",
    "Redis": r"\bredis\b",
    "SQLite": r"\bsqlite\b",
    "Oracle DB": r"\boracle(?:\s*db)?\b",

    # Cloud & DevOps
    "AWS": r"\b(aws|amazon web services)\b",
    "Docker": r"\bdocker\b",
    "Kubernetes": r"\b(kubernetes|k8s)\b",
    "Git": r"\bgit\b",
    "GitHub": r"\bgithub\b",
    "GitLab": r"\bgitlab\b",
    "CI/CD": r"\b(ci/cd|cicd|continuous integration)\b",
    "Linux": r"\blinux\b",
    "Azure": r"\b(azure|microsoft azure)\b",
    "GCP": r"\b(gcp|google cloud)\b",

    # Data Science & AI/ML
    "Machine Learning": r"\b(machine learning|ml)\b",
    "Deep Learning": r"\b(deep learning|dl)\b",
    "Data Analysis": r"\bdata analysis\b",
    "Pandas": r"\bpandas\b",
    "NumPy": r"\bnumpy\b",
    "Scikit-Learn": r"\b(scikit-learn|sklearn)\b",
    "TensorFlow": r"\btensorflow\b",
    "PyTorch": r"\bpytorch\b",
    "Power BI": r"\bpower\s*bi\b",
    "Tableau": r"\btableau\b",
    "Excel": r"\bexcel\b"
}


def load_custom_skills(file_path: str = "skills.txt") -> Dict[str, str]:
    """
    Loads skills from an external text file and merges them into the registry.
    Prevents duplicate entries and ensures word-boundary regex patterns.
    """
    registry = MASTER_SKILLS_REGISTRY.copy()
    if os.path.exists(file_path):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                lines = f.read().splitlines()
                for line in lines:
                    skill_name = line.strip()
                    if skill_name and skill_name not in registry:
                        # Escape special regex characters like +, #, .
                        escaped = re.escape(skill_name)
                        registry[skill_name] = rf"\b{escaped}\b"
        except Exception:
            pass
    return registry


def extract_skills(text: str, custom_skills_file: str = "skills.txt") -> List[str]:
    """
    Extracts skills from text using regex word-boundary pattern matching.
    Case-insensitive, deduplicated, and returns a sorted list of canonical skill names.
    """
    if not text or not isinstance(text, str):
        return []

    registry = load_custom_skills(custom_skills_file)
    extracted: Set[str] = set()

    for canonical_name, pattern in registry.items():
        if re.search(pattern, text, re.IGNORECASE):
            extracted.add(canonical_name)

    # Specific refinement: If 'Spring Boot' is found, avoid adding generic 'Spring' if it was a false match
    if "Spring Boot" in extracted and "Spring" in extracted:
        # Check if 'Spring' appears standalone without 'Boot'
        text_without_boot = re.sub(r"\bspring\s*boot\b", "", text, flags=re.IGNORECASE)
        if not re.search(r"\bspring\b", text_without_boot, re.IGNORECASE):
            extracted.remove("Spring")

    return sorted(list(extracted))


def get_available_skills(custom_skills_file: str = "skills.txt") -> List[str]:
    """
    Returns the complete list of all supported canonical skills.
    """
    registry = load_custom_skills(custom_skills_file)
    return sorted(list(registry.keys()))
