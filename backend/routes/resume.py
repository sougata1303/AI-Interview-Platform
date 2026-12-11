import html
import io
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import docx
import pdfplumber
from bson import ObjectId
from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from pypdf import PdfReader
from rapidfuzz import fuzz

from db import resume_reports_col

resume_bp = Blueprint("resume", __name__, url_prefix="/api/resume")
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

MAX_FILE_SIZE_MB = 5
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}

ZIP_CODE_PATTERN = r"\b\d{5}(?:-\d{4})?\b|\b[1-9]\d{5}\b"
STREET_ADDRESS_PATTERN = (
    r"\b\d+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\s+"
    r"(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Court|Ct|Circle|Cir|Way|Place|Pl|Nagar|Colony|Sector)\b"
)


# ── Pydantic Schemas for Gemini Structured Extraction ──

class ExperienceItem(BaseModel):
    job_title: str = ""
    company: str = ""
    start_date: str = ""
    end_date: str = ""
    duration_months: int = 0
    description: str = ""


class EducationItem(BaseModel):
    degree: str = ""
    institution: str = ""
    year: str = ""


class ProjectItem(BaseModel):
    title: str = ""
    description: str = ""
    technologies: List[str] = Field(default_factory=list)


class BulletUpgrade(BaseModel):
    section: str = Field(description="Experience or Projects")
    original: str = Field(description="Weak or passive bullet point from the resume")
    improved: str = Field(description="XYZ-formula rewrite: Accomplished [X] as measured by [Y], by doing [Z]")
    reason: str = Field(description="Why ATS and recruiters score the rewrite higher")


class ParsedResumePayload(BaseModel):
    name: str = ""
    email: Optional[str] = None
    phone: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    professional_summary: str = ""
    skills: List[str] = Field(default_factory=list)
    experience: List[ExperienceItem] = Field(default_factory=list)
    education: List[EducationItem] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    projects: List[ProjectItem] = Field(default_factory=list)
    action_verbs: List[str] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
    bullet_upgrades: List[BulletUpgrade] = Field(default_factory=list)
    interview_probe_questions: List[str] = Field(default_factory=list)


class ParsedJDPayload(BaseModel):
    job_title: str = ""
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
    semantic_similarity: float = Field(description="0.0 to 1.0 holistic alignment between resume and JD")


# ── File Validation & Parsing (pdfplumber + pypdf + hyperlink extraction) ──

def _validate_and_detect(file_bytes: bytes, filename: str) -> str:
    if not file_bytes:
        raise ValueError("Uploaded file is empty. Please choose a valid resume.")
    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        size_mb = len(file_bytes) / (1024 * 1024)
        raise ValueError(f"File size ({size_mb:.2f} MB) exceeds the {MAX_FILE_SIZE_MB} MB limit.")

    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported format. Please upload PDF, DOCX, or TXT.")

    if ext == "pdf" and not file_bytes.startswith(b"%PDF"):
        raise ValueError("Invalid PDF file header.")
    if ext == "docx" and not file_bytes.startswith(b"PK"):
        raise ValueError("Invalid DOCX archive header.")
    return ext


def _extract_pdf_hyperlinks(file_bytes: bytes) -> str:
    urls: List[str] = []
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        for page in reader.pages:
            annots = page.get("/Annots")
            if not annots:
                continue
            for annot_ref in annots:
                try:
                    annot = annot_ref.get_object()
                    if annot.get("/Subtype") != "/Link":
                        continue
                    uri = annot.get("/A", {}).get("/URI", "")
                    if isinstance(uri, bytes):
                        uri = uri.decode("utf-8", errors="ignore")
                    uri = str(uri).strip()
                    if uri.startswith("http") and uri not in urls:
                        urls.append(uri)
                except Exception:
                    continue
    except Exception:
        pass
    return "\n".join(urls)


def _extract_resume_text(file_bytes: bytes, file_type: str) -> str:
    if file_type == "pdf":
        text = ""
        try:
            with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
                for page in pdf.pages[:10]:
                    page_txt = page.extract_text()
                    if page_txt:
                        text += page_txt + "\n"
        except Exception:
            text = ""

        if not text.strip():
            reader = PdfReader(io.BytesIO(file_bytes))
            for page in reader.pages[:10]:
                page_txt = page.extract_text()
                if page_txt:
                    text += page_txt + "\n"

        links = _extract_pdf_hyperlinks(file_bytes)
        if links:
            text = text.strip() + "\n" + links
        return text.strip()

    if file_type == "docx":
        document = docx.Document(io.BytesIO(file_bytes))
        parts: List[str] = [p.text.strip() for p in document.paragraphs if p.text.strip()]
        for table in document.tables:
            for row in table.rows:
                row_txt = " | ".join(c.text.strip() for c in row.cells if c.text.strip())
                if row_txt:
                    parts.append(row_txt)
        try:
            for rel in document.part.rels.values():
                if "hyperlink" in rel.reltype.lower():
                    url = str(rel._target)
                    if url.startswith("http") and url not in parts:
                        parts.append(url)
        except Exception:
            pass
        return "\n".join(parts).strip()

    return file_bytes.decode("utf-8", errors="ignore").strip()


# ── Fuzzy Matching & Skill Validation ──

def _normalize_skill(skill: str) -> str:
    s = skill.lower().strip()
    s = re.sub(r"\.js$", "", s)
    s = re.sub(r"[^a-z0-9+#]", " ", s)
    return " ".join(s.split())


def _fuzzy_match_keywords(
    resume_terms: List[str], target_terms: List[str], threshold: int = 80
) -> Dict[str, List[str]]:
    norm_resume = [_normalize_skill(t) for t in resume_terms if t.strip()]
    matched: List[str] = []
    missing: List[str] = []

    for target in target_terms:
        clean_target = target.strip()
        if not clean_target:
            continue
        norm_t = _normalize_skill(clean_target)
        if not norm_t:
            continue

        is_match = any(
            norm_t == nr or norm_t in nr or nr in norm_t or fuzz.token_sort_ratio(norm_t, nr) >= threshold
            for nr in norm_resume
        )
        if is_match:
            if clean_target not in matched:
                matched.append(clean_target)
        else:
            if clean_target not in missing:
                missing.append(clean_target)

    return {"matched": matched, "missing": missing}


def _skill_matches_context(skill: str, text: str) -> bool:
    if not skill or not text:
        return False
    s_low = skill.lower().strip()
    t_low = text.lower()
    if s_low in t_low:
        return True
    norm_s = _normalize_skill(skill)
    if len(norm_s) >= 3 and norm_s in _normalize_skill(text):
        return True
    return fuzz.partial_ratio(norm_s, _normalize_skill(text)) >= 88


def _validate_skills_with_projects(
    skills: List[str], projects: List[Dict[str, Any]], experience_entries: List[Dict[str, Any]]
) -> Dict[str, Any]:
    if not skills:
        return {
            "validated": [],
            "unvalidated": [],
            "total": 0,
            "validated_count": 0,
            "validation_pct": 0.0,
            "validation_score": 0.0,
        }

    exp_text = " ".join(
        f"{e.get('job_title', '')} {e.get('company', '')} {e.get('description', '')}"
        for e in experience_entries
    ).strip()

    validated: List[Dict[str, Any]] = []
    unvalidated: List[str] = []

    for skill in skills:
        evidence_sources: List[str] = []
        for proj in projects:
            proj_blob = f"{proj.get('title', '')} {proj.get('description', '')} {' '.join(proj.get('technologies', []))}"
            if _skill_matches_context(skill, proj_blob):
                title = proj.get("title") or "Project"
                if title not in evidence_sources:
                    evidence_sources.append(title)

        if exp_text and _skill_matches_context(skill, exp_text):
            evidence_sources.append("Experience Section")

        if evidence_sources:
            validated.append({"skill": skill, "projects": evidence_sources})
        else:
            unvalidated.append(skill)

    total = len(skills)
    val_ratio = len(validated) / total
    return {
        "validated": validated,
        "unvalidated": unvalidated,
        "total": total,
        "validated_count": len(validated),
        "validation_pct": round(val_ratio * 100, 1),
        "validation_score": val_ratio * 15.0,
    }


# ── Exact 5-Component ATS Scorer (Formatting 20, Keywords 25, Content 25, Validation 15, ATS 15) ──

def _tier_score(n: float, tiers: List[Tuple[float, float]]) -> float:
    for threshold, pts in tiers:
        if n >= threshold:
            return pts
    return 0.0


def _detect_location_privacy(text: str) -> Dict[str, Any]:
    locations: List[Dict[str, str]] = []
    for m in re.finditer(STREET_ADDRESS_PATTERN, text, re.IGNORECASE):
        locations.append({"text": m.group(), "type": "address"})
    for m in re.finditer(ZIP_CODE_PATTERN, text):
        locations.append({"text": m.group(), "type": "zip"})

    has_addr = any(l["type"] == "address" for l in locations)
    has_zip = any(l["type"] == "zip" for l in locations)

    if has_addr and has_zip:
        risk, penalty = "high", 5.0
    elif has_addr or has_zip:
        risk, penalty = "high", 4.0
    elif len(locations) > 2:
        risk, penalty = "medium", 2.0
    else:
        risk, penalty = "none", 0.0

    return {"detected_locations": locations, "privacy_risk": risk, "penalty_applied": penalty}


def _calculate_scores(
    text: str,
    parsed: Dict[str, Any],
    skill_val: Dict[str, Any],
    location_res: Dict[str, Any],
    jd_keywords: Optional[List[str]] = None,
) -> Dict[str, Any]:
    exp_entries = parsed.get("experience", [])
    edu_entries = parsed.get("education", [])
    skills = parsed.get("skills", [])
    keywords = parsed.get("keywords", [])
    action_verbs = parsed.get("action_verbs", [])
    summary = (parsed.get("professional_summary") or "").strip()
    proj_entries = parsed.get("projects", [])

    # 1. Formatting (max 20)
    fmt_score = 0.0
    if exp_entries and any(e.get("job_title") or e.get("description") for e in exp_entries):
        fmt_score += 3.0
    if edu_entries:
        fmt_score += 2.0
    if len(skills) >= 3:
        fmt_score += 2.0
    if len(summary) > 30:
        fmt_score += 1.5
    if proj_entries:
        fmt_score += 1.5

    bullet_count = sum(
        1 for line in text.split("\n")
        if re.match(r"^\s*[•\-\*\◦▪]", line) or re.match(r"^\s*\d+\.", line)
    )
    fmt_score += _tier_score(bullet_count, [(15, 5.0), (10, 4.0), (5, 3.0), (3, 2.0), (1, 1.0)])
    filled_sections = sum(
        1 for flag in [bool(exp_entries), bool(edu_entries), bool(skills), bool(summary), bool(proj_entries)] if flag
    )
    fmt_score += _tier_score(filled_sections, [(4, 5.0), (3, 4.0), (2, 3.0), (1, 2.0)])
    formatting_score = min(20.0, max(0.0, fmt_score))

    # 2. Keywords (max 25)
    kw_score = 0.0
    kw_score += _tier_score(len(keywords), [(20, 10.0), (15, 8.0), (10, 6.0), (5, 4.0), (3, 2.0)])
    kw_score += _tier_score(len(skills), [(15, 10.0), (10, 8.0), (7, 6.0), (5, 4.0), (3, 2.0)])
    if jd_keywords:
        all_terms = list(set(keywords + skills))
        f_res = _fuzzy_match_keywords(all_terms, jd_keywords, threshold=80)
        match_ratio = len(f_res["matched"]) / len(jd_keywords)
        kw_score += _tier_score(match_ratio, [(0.7, 5.0), (0.5, 4.0), (0.3, 3.0), (0.2, 2.0), (0.1, 1.0)])
    elif len(keywords) >= 10:
        kw_score += 3.0
    keywords_score = min(25.0, max(0.0, kw_score))

    # 3. Content Quality (max 25)
    cnt_score = _tier_score(len(action_verbs), [(15, 10.0), (10, 8.0), (7, 6.0), (5, 4.0), (3, 2.0)])
    number_patterns = [
        r"\d+%",
        r"\$\d+|₹\d+",
        r"\d+[kKmMbB]\+?",
        r"\d+\s*(?:users|customers|clients|projects|hours|days|months|years|requests|ms)",
        r"(?:increased|decreased|improved|reduced|grew|saved|boosted|cut)\s+(?:by\s+)?\d+",
    ]
    achievement_count = sum(len(re.findall(p, text, re.IGNORECASE)) for p in number_patterns)
    cnt_score += _tier_score(achievement_count, [(10, 5.0), (7, 4.0), (5, 3.0), (3, 2.0), (1, 1.0)])
    cnt_score += 10.0  # Baseline grammar quality
    content_score = min(25.0, max(0.0, cnt_score))

    # 4. Skill Validation (max 15)
    skill_validation_score = min(15.0, max(0.0, skill_val.get("validation_score", 0.0)))

    # 5. ATS Compatibility (max 15)
    ats_comp = 15.0 - location_res.get("penalty_applied", 0.0)
    special_chars = len(re.findall(r"[│┤├┼┴┬╔╗╚╝═║╠╣╦╩╬]", text))
    if special_chars > 20:
        ats_comp -= 2.0
    elif special_chars > 10:
        ats_comp -= 1.0

    exp_desc_len = sum(len(e.get("description", "")) for e in exp_entries)
    edu_desc_len = sum(len((e.get("degree") or "") + (e.get("institution") or "")) for e in edu_entries)
    short_sections = sum([
        bool(exp_entries) and exp_desc_len < 20,
        bool(edu_entries) and edu_desc_len < 20,
        bool(skills) and len(skills) < 2,
    ])
    if short_sections >= 2:
        ats_comp -= 2.0
    elif short_sections >= 1:
        ats_comp -= 1.0
    if exp_entries and len(skills) > 5:
        ats_comp += 1.0
    ats_compatibility_score = min(15.0, max(0.0, ats_comp))

    # Weighted Overall Score
    formatting_pct = (formatting_score / 20.0) * 100.0
    keywords_pct = (keywords_score / 25.0) * 100.0
    content_pct = (content_score / 25.0) * 100.0
    skill_val_pct = (skill_validation_score / 15.0) * 100.0
    ats_comp_pct = (ats_compatibility_score / 15.0) * 100.0

    skills_keywords_pct = (keywords_pct * 0.6) + (skill_val_pct * 0.4)
    score = (
        skills_keywords_pct * 0.40
        + content_pct * 0.30
        + formatting_pct * 0.15
        + ats_comp_pct * 0.15
    )

    val_ratio = skill_val.get("validation_pct", 0.0) / 100.0
    if val_ratio >= 0.9:
        score += 2.0
    elif val_ratio >= 0.8:
        score += 1.0
    score += 1.0  # Clean grammar bonus

    if jd_keywords:
        all_terms = list(set(keywords + skills))
        f_res = _fuzzy_match_keywords(all_terms, jd_keywords, threshold=80)
        missing_ratio = len(f_res["missing"]) / len(jd_keywords)
        if missing_ratio > 0.7:
            score -= 15.0
        elif missing_ratio > 0.5:
            score -= 10.0
        elif missing_ratio > 0.3:
            score -= 5.0

    overall = round(min(100.0, max(0.0, score)), 1)

    if overall >= 90:
        interp = "Excellent! Your resume is highly optimized for enterprise ATS systems."
    elif overall >= 80:
        interp = "Great! Your resume should shortlist well across corporate ATS filters."
    elif overall >= 70:
        interp = "Good! Your resume is ATS-friendly with room for targeted improvements."
    elif overall >= 60:
        interp = "Fair. Address the flagged gaps below to pass recruiter shortlisting."
    elif overall >= 50:
        interp = "Below Average. Significant keyword and impact revisions are needed."
    else:
        interp = "Needs Major Revision. Core sections or role keywords are missing."

    return {
        "overall_score": overall,
        "component_scores": {
            "formatting": round(formatting_score, 1),
            "keywords": round(keywords_score, 1),
            "content": round(content_score, 1),
            "skill_validation": round(skill_validation_score, 1),
            "ats_compatibility": round(ats_compatibility_score, 1),
        },
        "interpretation": interp,
    }


# ── Diagnostic Issue & Recommendation Generator (feedback_engine + recommendation_engine) ──

def _build_detailed_feedback(
    resume_text: str,
    parsed: Dict[str, Any],
    skill_val: Dict[str, Any],
    scores: Dict[str, Any],
    location_res: Dict[str, Any],
) -> Tuple[List[Dict[str, Any]], List[str], float]:
    issues: List[Dict[str, Any]] = []
    resume_lower = resume_text.lower()

    exp_entries = parsed.get("experience", [])
    edu_entries = parsed.get("education", [])
    proj_entries = parsed.get("projects", [])
    skills = parsed.get("skills", [])
    action_verbs = parsed.get("action_verbs", [])
    summary = (parsed.get("professional_summary") or "").strip()
    experience_text = "\n".join(e.get("description", "") for e in exp_entries).strip()

    # 1. Missing Projects
    has_proj_signal = any(k in resume_lower for k in ["project", "github.com", "deployed", "built a", "developed a"])
    if not proj_entries and not has_proj_signal:
        issues.append({
            "issue_title": "Missing Projects Section",
            "severity_level": "High",
            "ats_impact": "High (+7 pts)",
            "impact_points": 7.0,
            "explanation": "No dedicated Projects section was detected. Corporate ATS and technical recruiters rely on projects to verify applied skills.",
            "where_it_appears": "Document structure — no 'Projects' section header found",
            "how_to_fix": "Add a 'PROJECTS' section with 2–3 end-to-end projects, tech stacks, and measurable results.",
            "action_items": [
                "Add a 'PROJECTS' heading after Experience (or Education for freshers)",
                "Include 2–3 projects with tech stack, architecture role, and quantified impact",
                "Attach GitHub repository or live deployment links",
            ],
            "example_improvement": "PROJECTS\n• Full-Stack Placement Hub — Built with Flask, MongoDB, and JWT; cut study-plan tracking overhead by 45%.",
        })

    # 2. Missing Experience
    has_exp_signal = any(k in resume_lower for k in ["intern", "internship", "experience", "worked at", "engineer", "developer"])
    if not exp_entries and not has_exp_signal:
        issues.append({
            "issue_title": "Missing Work Experience / Internship Section",
            "severity_level": "High",
            "ats_impact": "High (+7 pts)",
            "impact_points": 7.0,
            "explanation": "No work history or internship entries were detected.",
            "where_it_appears": "Document structure — no 'Experience' header detected",
            "how_to_fix": "Add an 'EXPERIENCE' or 'INTERNSHIPS' section covering internships, freelance work, or open-source contributions.",
            "action_items": [
                "List Job Title — Company (Month Year – Month Year)",
                "Write 2–4 action-verb bullets with concrete outcomes per role",
            ],
            "example_improvement": "EXPERIENCE\nSoftware Engineering Intern — TechCorp (May 2025 – Jul 2025)\n• Built REST APIs handling 10K+ daily requests with 99.9% uptime.",
        })

    # 3. Missing Contact Info
    missing_contacts = [
        label for key, label in [("email", "Email"), ("phone", "Phone Number"), ("linkedin", "LinkedIn URL")]
        if not parsed.get(key)
    ]
    if len(missing_contacts) >= 1:
        issues.append({
            "issue_title": "Incomplete Contact & Profile Header",
            "severity_level": "High" if len(missing_contacts) >= 2 else "Moderate",
            "ats_impact": "High (+5 pts)",
            "impact_points": 5.0,
            "explanation": f"Missing: {', '.join(missing_contacts)}. Recruiters expect direct contact and profile links at the top.",
            "where_it_appears": "Top Contact Header",
            "how_to_fix": "Include Email | Phone | LinkedIn | GitHub in a clean single-line header.",
            "action_items": [f"Add your {item} to the resume header" for item in missing_contacts],
            "example_improvement": "name@email.com | +91-9876543210 | linkedin.com/in/username | github.com/username",
        })

    # 4. Unvalidated Skills
    unvalidated = skill_val.get("unvalidated", [])
    validated = skill_val.get("validated", [])
    if unvalidated and len(unvalidated) > len(validated):
        issues.append({
            "issue_title": "Listed Skills Lack Project or Work Evidence",
            "severity_level": "Moderate",
            "ats_impact": "High (+6 pts)",
            "impact_points": 6.0,
            "explanation": f"{len(unvalidated)} of {len(unvalidated) + len(validated)} skills appear only in your Skills block without supporting context in Projects or Experience.",
            "where_it_appears": f"Unproven skills: {', '.join(unvalidated[:8])}",
            "how_to_fix": "Weave each claimed skill into at least one Experience or Project bullet showing how you used it.",
            "action_items": [f"Demonstrate '{s}' inside a project or internship bullet" for s in unvalidated[:5]],
            "example_improvement": f"• Engineered a backend service using {unvalidated[0]} that reduced query latency by 35%.",
        })

    # 5. No Quantified Metrics
    has_metrics = bool(re.findall(r"\d+[%+]?|\$\d+|₹\d+", experience_text or resume_text))
    if not has_metrics:
        issues.append({
            "issue_title": "No Quantifiable Achievements Detected",
            "severity_level": "Moderate",
            "ats_impact": "Medium (+5 pts)",
            "impact_points": 5.0,
            "explanation": "Bullets lack numbers, percentages, latency gains, or user scale.",
            "where_it_appears": "Experience & Projects bullet points",
            "how_to_fix": "Add measurable outcomes (%, latency ms, users, records processed) to at least half your bullets.",
            "action_items": [
                "Measure speedups, accuracy, user counts, or API throughput",
                "Use Google's XYZ formula: Accomplished [X] as measured by [Y], by doing [Z]",
            ],
            "example_improvement": "• Optimized MongoDB aggregation pipelines, reducing API response time by 42% across 5,000+ daily queries.",
        })

    # 6. Weak Action Verbs
    if len(action_verbs) < 4:
        issues.append({
            "issue_title": "Bullet Points Need Stronger Action Verbs",
            "severity_level": "Moderate",
            "ats_impact": "Medium (+4 pts)",
            "impact_points": 4.0,
            "explanation": f"Only {len(action_verbs)} strong action verb(s) detected. Avoid passive openings like 'Responsible for' or 'Worked on'.",
            "where_it_appears": "Experience & Project descriptions",
            "how_to_fix": "Start every bullet with past-tense ownership verbs (Architected, Engineered, Automated, Reduced).",
            "action_items": [
                "Replace 'Worked on' / 'Helped with' with 'Engineered', 'Implemented', 'Optimized', or 'Automated'",
            ],
            "example_improvement": "• Architected JWT role-based authentication across 6 REST blueprints.",
        })

    # 7. Location Privacy Risk
    if location_res.get("privacy_risk") in ("high", "medium"):
        issues.append({
            "issue_title": "Remove Full Street Address / PIN Code",
            "severity_level": "Moderate",
            "ats_impact": "Low (+3 pts)",
            "impact_points": 3.0,
            "explanation": "Full street addresses or PIN/ZIP codes create privacy risks without helping ATS matching.",
            "where_it_appears": "Contact header",
            "how_to_fix": "Keep only 'City, State' (e.g., Kolkata, West Bengal).",
            "action_items": ["Remove street numbers and PIN/ZIP codes from the header"],
            "example_improvement": "Kolkata, West Bengal | email@domain.com | +91-9876543210",
        })

    # 8. Missing Summary
    if not summary:
        issues.append({
            "issue_title": "Missing Professional Summary",
            "severity_level": "Low",
            "ats_impact": "Low (+2 pts)",
            "impact_points": 2.0,
            "explanation": "A concise 2-line summary at the top anchors role keywords for recruiters.",
            "where_it_appears": "Top of resume below contact details",
            "how_to_fix": "Add a 2–3 sentence summary naming your target role, core stack, and key project strength.",
            "action_items": ["Write a 40–60 word summary tailored to your target job role"],
            "example_improvement": "PROFESSIONAL SUMMARY\nBackend Software Engineer experienced in Python, Flask, and MongoDB with proven success building scalable APIs.",
        })

    # Strengths list (from report_analyzer.py)
    strengths: List[str] = []
    if exp_entries:
        strengths.append("Includes a structured Experience section")
    if proj_entries:
        strengths.append("Showcases applied engineering through a Projects section")
    if edu_entries:
        strengths.append("Education credentials are clearly listed")
    if len(skills) >= 8:
        strengths.append(f"Strong technical breadth ({len(skills)} skills detected)")
    if len(action_verbs) >= 5:
        strengths.append(f"Uses {len(action_verbs)} strong ownership action verbs")
    if len(validated) >= 3:
        strengths.append(f"{len(validated)} skills backed by direct project or internship evidence")
    if scores["component_scores"]["formatting"] >= 16:
        strengths.append("Clean, ATS-parseable document structure")
    if not strengths:
        strengths.append("Solid starting baseline — follow the prioritized fixes below to boost your score")

    est_gain = min(30.0, sum(i.get("impact_points", 0.0) for i in issues))
    return issues, strengths, round(est_gain, 0)


# ── API Endpoints ──

@resume_bp.route("/analyze", methods=["POST"])
@jwt_required()
def analyze_resume():
    user_id = get_jwt_identity()

    if "resume" not in request.files:
        return jsonify({"error": "Please select a PDF, DOCX, or TXT resume file."}), 400

    resume_file = request.files["resume"]
    filename = (resume_file.filename or "resume").strip()
    file_bytes = resume_file.read()

    try:
        file_type = _validate_and_detect(file_bytes, filename)
        resume_text = _extract_resume_text(file_bytes, file_type)
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 422
    except Exception as exc:
        return jsonify({"error": f"Could not parse resume file: {str(exc)}"}), 422

    if len(resume_text) < 80:
        return jsonify({
            "error": "No selectable text found. Scanned image PDFs fail ATS parsers—upload a text-based PDF or DOCX."
        }), 422

    target_role = (request.form.get("target_role") or "Software Engineer").strip()
    target_company = (request.form.get("target_company") or "Product / MNC").strip()
    job_description = (request.form.get("job_description") or "").strip()

    # 1. Structured Resume Extraction via Gemini
    resume_prompt = f"""
    Extract structured information from this resume for a candidate targeting "{target_role}" at "{target_company}".
    Rules:
    - Extract all skills, experience entries (estimate duration_months), education, projects, strong action_verbs, and ATS keywords.
    - Rewrite 3 weak or generic bullet points from the resume into high-impact XYZ bullets ("Accomplished [X] as measured by [Y], by doing [Z]").
    - Generate 3 specific technical or behavioral interview probe questions based on claims or gaps in this resume.

    Resume Text:
    {resume_text[:15000]}
    """

    try:
        res_ai = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=resume_prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ParsedResumePayload,
                temperature=0.1,
            ),
        )
        parsed_obj: ParsedResumePayload = res_ai.parsed
        if not parsed_obj:
            return jsonify({"error": "AI parser returned an empty response. Please try again."}), 502
        parsed_resume = parsed_obj.model_dump()
    except Exception as exc:
        return jsonify({"error": f"Resume extraction failed: {str(exc)}"}), 502

    # 2. Optional Job Description Comparison
    jd_comparison = None
    jd_keywords: Optional[List[str]] = None
    if job_description:
        jd_prompt = f"""
        Extract required_skills, preferred_skills, and ATS keywords from this Job Description,
        and estimate semantic_similarity (0.0 to 1.0) against the candidate resume below.

        Job Description:
        {job_description[:6000]}

        Candidate Resume Summary & Skills:
        {resume_text[:6000]}
        """
        try:
            jd_ai = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=jd_prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ParsedJDPayload,
                    temperature=0.1,
                ),
            )
            if jd_ai.parsed:
                jd_data = jd_ai.parsed.model_dump()
                jd_keywords = list(set(
                    jd_data.get("keywords", [])
                    + jd_data.get("required_skills", [])
                    + jd_data.get("preferred_skills", [])
                ))
                resume_terms = list(set(parsed_resume.get("keywords", []) + parsed_resume.get("skills", [])))
                kw_match = _fuzzy_match_keywords(resume_terms, jd_keywords, threshold=80)
                skill_gap_res = _fuzzy_match_keywords(
                    parsed_resume.get("skills", []),
                    jd_data.get("required_skills", []) + jd_data.get("preferred_skills", []),
                    threshold=78,
                )
                sem_sim = max(0.0, min(1.0, float(jd_data.get("semantic_similarity", 0.5))))
                kw_overlap = (len(kw_match["matched"]) / len(jd_keywords)) if jd_keywords else 0.0
                match_pct = round((kw_overlap * 0.6 + sem_sim * 0.4) * 100.0, 1)

                jd_comparison = {
                    "match_percentage": match_pct,
                    "semantic_similarity": round(sem_sim, 3),
                    "matched_keywords": kw_match["matched"][:20],
                    "missing_keywords": kw_match["missing"][:15],
                    "skills_gap": skill_gap_res["missing"][:12],
                }
        except Exception:
            jd_comparison = None

    # 3. Skill Validation, Privacy Check & Exact 5-Component Score
    skill_validation = _validate_skills_with_projects(
        skills=parsed_resume.get("skills", []),
        projects=parsed_resume.get("projects", []),
        experience_entries=parsed_resume.get("experience", []),
    )
    location_res = _detect_location_privacy(resume_text)
    scores = _calculate_scores(resume_text, parsed_resume, skill_validation, location_res, jd_keywords)
    detailed_feedback, strengths, estimated_improvement = _build_detailed_feedback(
        resume_text, parsed_resume, skill_validation, scores, location_res
    )

    now = datetime.now(timezone.utc)
    response_payload: Dict[str, Any] = {
        "filename": filename,
        "target_role": target_role,
        "target_company": target_company,
        "ATS_score": scores["overall_score"],
        "ats_score": scores["overall_score"],
        "interpretation": scores["interpretation"],
        "estimated_improvement": estimated_improvement,
        "component_scores": scores["component_scores"],
        "skill_validation_details": {
            "validated": skill_validation["validated"],
            "unvalidated": skill_validation["unvalidated"],
            "total": skill_validation["total"],
            "validated_count": skill_validation["validated_count"],
            "validation_pct": skill_validation["validation_pct"],
        },
        "jd_comparison": jd_comparison,
        "jd_match_analysis": jd_comparison,
        "keyword_match": jd_comparison["match_percentage"] if jd_comparison else 0.0,
        "matched_keywords": (
            jd_comparison["matched_keywords"] if jd_comparison else parsed_resume.get("keywords", [])[:20]
        ),
        "missing_keywords": jd_comparison["missing_keywords"] if jd_comparison else [],
        "skills": parsed_resume.get("skills", [])[:25],
        "strengths": strengths,
        "issues_summary": [i["issue_title"] for i in detailed_feedback],
        "detailed_feedback": detailed_feedback,
        "bullet_upgrades": parsed_resume.get("bullet_upgrades", []),
        "interview_probe_questions": parsed_resume.get("interview_probe_questions", []),
        "created_at": now.isoformat(),
    }

    db_doc = {
        "user_id": user_id,
        "filename": filename,
        "target_role": target_role,
        "target_company": target_company,
        "ats_score": scores["overall_score"],
        "keyword_match": response_payload["keyword_match"],
        "missing_keywords": response_payload["missing_keywords"],
        "analysis_result": response_payload,
        "created_at": now,
    }
    inserted = resume_reports_col.insert_one(db_doc)
    response_payload["id"] = str(inserted.inserted_id)

    return jsonify(response_payload), 200


@resume_bp.route("/history", methods=["GET"])
@jwt_required()
def get_history():
    user_id = get_jwt_identity()
    docs = list(resume_reports_col.find({"user_id": user_id}).sort("created_at", -1).limit(15))
    items = []
    for d in docs:
        created = d.get("created_at")
        items.append({
            "id": str(d["_id"]),
            "filename": d.get("filename", "Resume"),
            "target_role": d.get("target_role", "Software Engineer"),
            "target_company": d.get("target_company", ""),
            "ats_score": d.get("ats_score", 0),
            "keyword_match": d.get("keyword_match", 0),
            "created_at": created.isoformat() if isinstance(created, datetime) else str(created or ""),
            "analysis_result": d.get("analysis_result", {}),
        })
    return jsonify({"history": items}), 200


@resume_bp.route("/history/<report_id>", methods=["DELETE"])
@jwt_required()
def delete_history(report_id: str):
    user_id = get_jwt_identity()
    if not ObjectId.is_valid(report_id):
        return jsonify({"error": "Invalid report ID."}), 400
    res = resume_reports_col.delete_one({"_id": ObjectId(report_id), "user_id": user_id})
    if res.deleted_count == 0:
        return jsonify({"error": "Report not found."}), 404
    return jsonify({"status": "deleted", "id": report_id}), 200


@resume_bp.route("/report/<report_id>", methods=["GET"])
@jwt_required()
def printable_four_part_report(report_id: str):
    user_id = get_jwt_identity()
    if not ObjectId.is_valid(report_id):
        return jsonify({"error": "Invalid report ID."}), 400
    doc = resume_reports_col.find_one({"_id": ObjectId(report_id), "user_id": user_id})
    if not doc:
        return jsonify({"error": "Report not found."}), 404

    data = doc.get("analysis_result", {})
    score = float(data.get("ats_score", 0))
    score_color = "#16a34a" if score >= 80 else ("#d97706" if score >= 60 else "#dc2626")
    cs = data.get("component_scores", {})
    svd = data.get("skill_validation_details", {})
    jd = data.get("jd_comparison")
    feedback = data.get("detailed_feedback", [])
    strengths = data.get("strengths", [])
    e = html.escape

    rows_meta = [
        ("Formatting", cs.get("formatting", 0), 20, "Structure, section headers, bullet points"),
        ("Keywords & Skills", cs.get("keywords", 0), 25, "Keyword density and relevance"),
        ("Content Quality", cs.get("content", 0), 25, "Action verbs, metrics, achievements"),
        ("Skill Validation", cs.get("skill_validation", 0), 15, "Skills backed by project evidence"),
        ("ATS Compatibility", cs.get("ats_compatibility", 0), 15, "Clean formatting, no parsing blockers"),
    ]
    bars_html = "".join(
        f"""<div class="row"><div class="lbl"><strong>{e(lbl)}</strong><span>{e(sub)}</span></div>
        <div class="bar"><div style="width:{min(100, round(val/mx*100))}%;background:#419577;height:100%"></div></div>
        <div class="val">{val:.0f}/{mx}</div></div>"""
        for lbl, val, mx, sub in rows_meta
    )

    validated_html = "".join(
        f"<div class='ok-card'><strong>{e(v.get('skill',''))}</strong> — Demonstrated in: {e(', '.join(v.get('projects',[])))}</div>"
        for v in svd.get("validated", [])
    ) or "<p>No validated skills detected.</p>"

    unvalidated_html = "".join(
        f"<span class='pill-red'>{e(u)}</span>" for u in svd.get("unvalidated", [])
    ) or "<p>All listed skills have supporting evidence.</p>"

    jd_html = (
        f"<p><strong>Keyword Match:</strong> {jd.get('match_percentage',0)}% | <strong>Semantic Similarity:</strong> {round(float(jd.get('semantic_similarity',0))*100)}%</p>"
        f"<p><strong>Matched:</strong> {e(', '.join(jd.get('matched_keywords',[])) or 'None')}</p>"
        f"<p><strong>Missing:</strong> {e(', '.join(jd.get('missing_keywords',[])) or 'None')}</p>"
        if jd else "<p>No Job Description was provided for this scan.</p>"
    )

    issues_html = "".join(
        f"""<div class="issue"><h4>[{e(i.get('severity_level',''))}] {e(i.get('issue_title',''))}</h4>
        <p>{e(i.get('explanation',''))}</p>
        <p><strong>How to Fix:</strong> {e(i.get('how_to_fix',''))}</p>
        <ul>{''.join(f'<li>☐ {e(step)}</li>' for step in i.get('action_items',[]))}</ul></div>"""
        for i in feedback
    ) or "<p>No issues detected.</p>"

    report_html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><title>ATS 4-Part Resume Report</title>
<style>
  body{{font-family:Inter,-apple-system,sans-serif;color:#1e293b;max-width:860px;margin:0 auto;padding:32px;line-height:1.55}}
  .print-bar{{display:flex;justify-content:space-between;align-items:center;background:#FDF5EC;border:1px solid #EDE2D4;padding:12px 18px;border-radius:10px;margin-bottom:24px}}
  .print-btn{{background:#419577;color:#fff;border:none;padding:9px 16px;border-radius:8px;font-weight:600;cursor:pointer}}
  @media print{{.print-bar{{display:none}} .page-break{{page-break-before:always}}}}
  h1{{margin:0 0 6px;font-size:26px}} h2{{border-bottom:2px solid #e2e8f0;padding-bottom:6px;margin-top:28px;font-size:15px;text-transform:uppercase;letter-spacing:1px;color:#334155}}
  .score{{font-size:64px;font-weight:800;color:{score_color};line-height:1}}
  .row{{display:flex;align-items:center;gap:14px;margin:10px 0}} .lbl{{width:220px;font-size:13px}} .lbl span{{display:block;color:#64748b;font-size:11px}}
  .bar{{flex:1;height:10px;background:#f1f5f9;border-radius:6px;overflow:hidden}} .val{{width:55px;text-align:right;font-weight:700;font-size:13px}}
  .ok-card{{background:#f0fdf4;border-left:4px solid #16a34a;padding:8px 12px;margin:6px 0;font-size:13px}}
  .pill-red{{display:inline-block;background:#fee2e2;color:#991b1b;padding:3px 10px;border-radius:999px;font-size:12px;margin:3px}}
  .issue{{border:1px solid #e2e8f0;border-left:4px solid #d97706;border-radius:8px;padding:12px 16px;margin:12px 0}}
  .issue h4{{margin:0 0 6px}} .issue ul{{list-style:none;padding-left:0;font-size:13px}}
</style></head><body>
  <div class="print-bar"><span><strong>ATS Resume Analyzer</strong> — Full 4-Part Diagnostic Report</span>
  <button class="print-btn" onclick="window.print()">Save / Print as PDF</button></div>

  <h1>Report 1: Overall ATS Score Summary</h1>
  <p><strong>File:</strong> {e(data.get('filename',''))} | <strong>Target:</strong> {e(data.get('target_role',''))} ({e(data.get('target_company',''))})</p>
  <div class="score">{score:.0f}<span style="font-size:28px;color:#94a3b8">/100</span></div>
  <p><em>{e(data.get('interpretation',''))}</em></p>
  <h2>5-Component Score Breakdown</h2>{bars_html}
  <h2>Strengths</h2><ul>{''.join(f'<li>{e(s)}</li>' for s in strengths)}</ul>

  <div class="page-break"></div>
  <h1>Report 2: Skill Validation Analysis</h1>
  <p><strong>Total Skills:</strong> {svd.get('total',0)} | <strong>Validated:</strong> {svd.get('validated_count',0)} ({svd.get('validation_pct',0)}%) | <strong>Need Evidence:</strong> {len(svd.get('unvalidated',[]))}</p>
  <h2>Validated Skills (Proven in Projects / Experience)</h2>{validated_html}
  <h2>Unvalidated Skills (Skills List Only)</h2>{unvalidated_html}

  <div class="page-break"></div>
  <h1>Report 3: Job Description Match Analysis</h1>{jd_html}

  <div class="page-break"></div>
  <h1>Report 4: Prioritized Recommendations &amp; Action Checklist</h1>{issues_html}
</body></html>"""

    return Response(report_html, mimetype="text/html")