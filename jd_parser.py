"""
jd_parser.py — Job Description Skill Parser

Parses raw job description text pasted from LinkedIn, Naukri, or any portal.
Identifies required vs. preferred technical skills using keyword heuristics.
Reuses MASTER_SKILLS_REGISTRY from skill_engine — NO duplicate skill lists.
Also extracts experience requirement hints from the JD text.
"""

import re
from typing import Dict, List, Any

from skill_engine import load_custom_skills

# ---------------------------------------------------------------------------
# Keyword heuristics to classify a skill as Required vs Preferred
# We look at the sentence/clause surrounding each skill match.
# ---------------------------------------------------------------------------

# Words that appear near a skill and strongly indicate it is PREFERRED/OPTIONAL
_PREFERRED_SIGNALS = [
    r"prefer(?:red|ably)?",
    r"nice[\s\-]to[\s\-]have",
    r"good[\s\-]to[\s\-]have",
    r"bonus",
    r"advantage",
    r"plus",
    r"desired",
    r"beneficial",
    r"optionally?",
    r"familiarity with",
    r"exposure to",
    r"knowledge of",   # soft signal — only used when no required signal present
    r"experience with is a plus",
]

# Words that appear near a skill and strongly indicate it is REQUIRED/MANDATORY
_REQUIRED_SIGNALS = [
    r"require[ds]?",
    r"must\s+have",
    r"mandatory",
    r"essential",
    r"minimum\s+\d+\s+years?",
    r"at\s+least\s+\d+\s+years?",
    r"\d+\+\s+years?",
    r"strong\s+(?:knowledge|experience|understanding|proficiency)",
    r"proficient\s+in",
    r"hands[\s\-]on\s+experience",
    r"working\s+knowledge",
]

_PREFERRED_RE = re.compile("|".join(_PREFERRED_SIGNALS), re.IGNORECASE)
_REQUIRED_RE = re.compile("|".join(_REQUIRED_SIGNALS), re.IGNORECASE)

# Window (in characters) to search for contextual signals around a skill match
_CONTEXT_WINDOW = 180


def _extract_experience_requirements(jd_text: str) -> List[str]:
    """
    Scans the JD for explicit experience / qualification requirements.
    Returns human-readable strings, e.g. '3+ years of experience required'.
    """
    patterns = [
        r"\d+[\+\-]?\s*(?:to\s*\d+)?\s*years?\s+(?:of\s+)?(?:relevant\s+)?experience[^.]*\.",
        r"B\.?(?:E|Tech|Sc)\.?\s+(?:or\s+M\.?(?:E|Tech|Sc)\.?\s+)?(?:in\s+[A-Za-z\s,]+)?(?:preferred|required)[^.]*\.",
        r"(?:bachelor|master|degree)\s+in\s+[A-Za-z\s,]+(?:required|preferred)[^.]*\.",
        r"fresher[s]?\s+(?:can\s+)?apply[^.]*\.",
        r"(?:0|zero)[\s\-]to[\s\-]\d+\s+years?[^.]*\.",
    ]
    results = []
    for p in patterns:
        for m in re.finditer(p, jd_text, re.IGNORECASE):
            snippet = m.group(0).strip()
            if snippet and snippet not in results:
                results.append(snippet)
    return results[:5]  # Cap at 5 distinct requirements


def _classify_skill(skill_name: str, pattern: str, jd_text: str) -> str:
    """
    For every occurrence of `skill_name` in `jd_text`, classify as 'required'
    or 'preferred' using a two-tier approach:

    1. SECTION HEADING (highest priority): find the nearest section header
       before the skill match. Headers like "nice to have:", "preferred:", etc.
       beat context-window signals when they are the most recent heading.
    2. CONTEXT WINDOW SIGNALS: check the surrounding ±_CONTEXT_WINDOW chars
       for preferred/required keywords — but only use the *nearest* signal to
       the match to avoid a "Required:" heading in one section polluting a
       "Preferred:" section later in the same JD.
    """
    # Section-heading patterns that indicate the section type
    _PREFERRED_SECTION_RE = re.compile(
        r"(?:nice[- ]to[- ]have|good[- ]to[- ]have|preferred|bonus|optional|"
        r"added advantage|plus points?|desirable|not mandatory)\s*[:\-]",
        re.IGNORECASE,
    )
    _REQUIRED_SECTION_RE = re.compile(
        r"(?:required|must[- ]have|mandatory|essential|qualifications?|"
        r"responsibilities|requirements?)\s*[:\-]",
        re.IGNORECASE,
    )

    for m in re.finditer(pattern, jd_text, re.IGNORECASE):
        skill_pos = m.start()

        # --- Tier 1: nearest preceding section heading ---
        text_before = jd_text[:skill_pos]
        last_pref_hdr = max(
            (mh.end() for mh in _PREFERRED_SECTION_RE.finditer(text_before)),
            default=-1,
        )
        last_req_hdr = max(
            (mh.end() for mh in _REQUIRED_SECTION_RE.finditer(text_before)),
            default=-1,
        )
        if last_pref_hdr > last_req_hdr and last_pref_hdr >= 0:
            # Skill sits under a preferred/nice-to-have heading
            return "preferred"
        if last_req_hdr > last_pref_hdr and last_req_hdr >= 0:
            # Skill sits under a required/mandatory heading
            return "required"

        # --- Tier 2: nearest inline signal in context window ---
        ctx_start = max(0, skill_pos - _CONTEXT_WINDOW)
        ctx_end = min(len(jd_text), m.end() + _CONTEXT_WINDOW)
        context = jd_text[ctx_start:ctx_end]

        # Find positions of nearest preferred / required inline signal
        pref_match = None
        for pm in _PREFERRED_RE.finditer(context):
            if pref_match is None or abs(pm.start() - (skill_pos - ctx_start)) < abs(pref_match.start() - (skill_pos - ctx_start)):
                pref_match = pm
        req_match = None
        for rm in _REQUIRED_RE.finditer(context):
            if req_match is None or abs(rm.start() - (skill_pos - ctx_start)) < abs(req_match.start() - (skill_pos - ctx_start)):
                req_match = rm

        if pref_match and not req_match:
            return "preferred"
        if pref_match and req_match:
            # Whichever signal is closer to the skill match wins
            skill_rel = skill_pos - ctx_start
            pref_dist = abs(pref_match.start() - skill_rel)
            req_dist = abs(req_match.start() - skill_rel)
            if pref_dist < req_dist:
                return "preferred"
        # Fallthrough: required (or only required signals, or no signals)

    return "required"


def parse_jd(jd_text: str) -> Dict[str, Any]:
    """
    Main entry point. Parses the job description text and returns a dict with:
      required_skills  — list of canonical skill names classified as mandatory
      preferred_skills — list of canonical skill names classified as optional/preferred
      all_jd_skills    — combined list (required + preferred, deduplicated)
      experience_requirements — list of experience/qualification sentences found
    """
    if not jd_text or not jd_text.strip():
        return {
            "required_skills": [],
            "preferred_skills": [],
            "all_jd_skills": [],
            "experience_requirements": [],
        }

    registry = load_custom_skills("skills.txt")
    required: List[str] = []
    preferred: List[str] = []
    seen: set = set()

    for canonical_name, pattern in registry.items():
        if re.search(pattern, jd_text, re.IGNORECASE):
            if canonical_name in seen:
                continue
            seen.add(canonical_name)
            classification = _classify_skill(canonical_name, pattern, jd_text)
            if classification == "preferred":
                preferred.append(canonical_name)
            else:
                required.append(canonical_name)

    # Spring Boot / Spring deduplication (same logic as skill_engine)
    if "Spring Boot" in required and "Spring" in required:
        text_without_boot = re.sub(r"\bspring\s*boot\b", "", jd_text, flags=re.IGNORECASE)
        if not re.search(r"\bspring\b", text_without_boot, re.IGNORECASE):
            required.remove("Spring")
    if "Spring Boot" in preferred and "Spring" in preferred:
        text_without_boot = re.sub(r"\bspring\s*boot\b", "", jd_text, flags=re.IGNORECASE)
        if not re.search(r"\bspring\b", text_without_boot, re.IGNORECASE):
            preferred.remove("Spring")

    required.sort()
    preferred.sort()
    all_jd_skills = sorted(list(set(required + preferred)))
    experience_requirements = _extract_experience_requirements(jd_text)

    return {
        "required_skills": required,
        "preferred_skills": preferred,
        "all_jd_skills": all_jd_skills,
        "experience_requirements": experience_requirements,
    }
