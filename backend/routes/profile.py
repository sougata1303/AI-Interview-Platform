from datetime import datetime, timezone
from bson import ObjectId
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from werkzeug.security import check_password_hash, generate_password_hash

from db import (
    coding_progress_col,
    exam_attempts_col,
    interview_sessions_col,
    resume_reports_col,
    users_col,
)

profile_bp = Blueprint("profile", __name__, url_prefix="/api/profile")


def _find_user(identity: str):
    if ObjectId.is_valid(identity):
        user = users_col.find_one({"_id": ObjectId(identity)})
        if user:
            return user
    return users_col.find_one({"email": identity})


def _compute_completion(profile: dict) -> tuple[int, list[str]]:
    checks = [
        ("name", "Full Name"),
        ("target_role", "Target Role"),
        ("target_company", "Target Company"),
        ("headline", "Bio / Headline"),
        ("college", "College / University"),
        ("github_url", "GitHub Link"),
        ("linkedin_url", "LinkedIn Link"),
        ("skills", "Technical Skills"),
    ]
    completed = 0
    missing = []
    for field, label in checks:
        val = profile.get(field)
        if isinstance(val, list) and len(val) > 0:
            completed += 1
        elif isinstance(val, str) and val.strip():
            completed += 1
        else:
            missing.append(label)

    pct = round((completed / len(checks)) * 100)
    return pct, missing


@profile_bp.route("", methods=["GET"])
@jwt_required()
def get_profile():
    identity = get_jwt_identity()
    user = _find_user(identity)
    if not user:
        return jsonify({"error": "User not found."}), 404

    user_id_str = str(user["_id"])
    id_candidates = list({identity, user_id_str, user.get("email", "")})

    # 1. Exam average accuracy
    exam_docs = list(exam_attempts_col.find({"user_id": {"$in": id_candidates}}))
    exam_avg = (
        round(sum(float(d.get("accuracy", 0)) for d in exam_docs) / len(exam_docs), 1)
        if exam_docs
        else 0.0
    )

    # 2. Coding problems solved / attempted
    coding_solved = coding_progress_col.count_documents({
        "user_id": {"$in": id_candidates},
        "status": {"$in": ["Solved", "solved", "Completed", "completed"]},
    })
    if coding_solved == 0:
        coding_solved = coding_progress_col.count_documents({"user_id": {"$in": id_candidates}})

    # 3. Mock interviews count
    interviews_count = interview_sessions_col.count_documents({"user_id": {"$in": id_candidates}})

    # 4. Latest ATS Resume Score
    latest_resume = resume_reports_col.find_one(
        {"user_id": {"$in": id_candidates}},
        sort=[("created_at", -1)],
    )
    latest_ats = round(float(latest_resume.get("ats_score", 0))) if latest_resume else None

    profile_data = {
        "name": user.get("name", ""),
        "email": user.get("email", ""),
        "plan": user.get("plan", "Pro Workspace"),
        "headline": user.get("headline", ""),
        "target_role": user.get("target_role") or user.get("role") or "Software Engineer",
        "target_company": user.get("target_company") or user.get("company") or "Product / MNC",
        "experience_level": user.get("experience_level", "Fresher / Final Year"),
        "college": user.get("college", ""),
        "grad_year": user.get("grad_year", ""),
        "location": user.get("location", ""),
        "github_url": user.get("github_url", ""),
        "linkedin_url": user.get("linkedin_url", ""),
        "leetcode_url": user.get("leetcode_url", ""),
        "portfolio_url": user.get("portfolio_url", ""),
        "skills": user.get("skills", []),
        "daily_goal_mins": int(user.get("daily_goal_mins", 90)),
        "has_password": bool(user.get("password") or user.get("password_hash")),
    }

    completion_pct, missing_fields = _compute_completion(profile_data)

    return jsonify({
        "profile": profile_data,
        "completion": {
            "percentage": completion_pct,
            "missing": missing_fields,
        },
        "stats": {
            "interviews": interviews_count,
            "exam_score": exam_avg,
            "coding_attempts": coding_solved,
            "latest_ats_score": latest_ats,
        },
    }), 200


@profile_bp.route("", methods=["PUT"])
@jwt_required()
def update_profile():
    identity = get_jwt_identity()
    user = _find_user(identity)
    if not user:
        return jsonify({"error": "User not found."}), 404

    data = request.get_json(silent=True) or {}

    raw_skills = data.get("skills", [])
    if isinstance(raw_skills, str):
        skills = [s.strip() for s in raw_skills.split(",") if s.strip()]
    elif isinstance(raw_skills, list):
        skills = [str(s).strip() for s in raw_skills if str(s).strip()]
    else:
        skills = user.get("skills", [])

    updates = {
        "name": (data.get("name") or user.get("name", "")).strip(),
        "headline": (data.get("headline") or "").strip()[:160],
        "target_role": (data.get("target_role") or "Software Engineer").strip(),
        "target_company": (data.get("target_company") or "Product / MNC").strip(),
        "experience_level": (data.get("experience_level") or "Fresher / Final Year").strip(),
        "college": (data.get("college") or "").strip(),
        "grad_year": (data.get("grad_year") or "").strip(),
        "location": (data.get("location") or "").strip(),
        "github_url": (data.get("github_url") or "").strip(),
        "linkedin_url": (data.get("linkedin_url") or "").strip(),
        "leetcode_url": (data.get("leetcode_url") or "").strip(),
        "portfolio_url": (data.get("portfolio_url") or "").strip(),
        "skills": skills[:25],
        "daily_goal_mins": max(15, min(600, int(data.get("daily_goal_mins") or 90))),
        "updated_at": datetime.now(timezone.utc),
    }

    if not updates["name"]:
        return jsonify({"error": "Name cannot be empty."}), 400

    users_col.update_one({"_id": user["_id"]}, {"$set": updates})
    completion_pct, missing_fields = _compute_completion(updates)

    return jsonify({
        "message": "Profile updated successfully.",
        "profile": {**updates, "email": user.get("email", ""), "updated_at": updates["updated_at"].isoformat()},
        "completion": {
            "percentage": completion_pct,
            "missing": missing_fields,
        },
    }), 200


@profile_bp.route("/password", methods=["PUT"])
@jwt_required()
def change_password():
    identity = get_jwt_identity()
    user = _find_user(identity)
    if not user:
        return jsonify({"error": "User not found."}), 404

    data = request.get_json(silent=True) or {}
    current_pw = data.get("current_password") or ""
    new_pw = data.get("new_password") or ""

    if len(new_pw) < 6:
        return jsonify({"error": "New password must be at least 6 characters."}), 400

    pw_field = "password_hash" if "password_hash" in user else "password"
    existing_hash = user.get(pw_field)

    if existing_hash and not check_password_hash(existing_hash, current_pw):
        return jsonify({"error": "Current password is incorrect."}), 400

    users_col.update_one(
        {"_id": user["_id"]},
        {"$set": {pw_field: generate_password_hash(new_pw)}},
    )
    return jsonify({"message": "Password updated successfully."}), 200