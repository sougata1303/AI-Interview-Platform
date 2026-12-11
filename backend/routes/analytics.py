from datetime import datetime, timezone, timedelta
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from db import (
    tasks_col,
    sessions_col,
    exam_attempts_col,
    coding_progress_col,
    login_logs_col,
)
from routes.coding import DSA_SHEET

analytics_bp = Blueprint("analytics", __name__, url_prefix="/api/analytics")

IST = timezone(timedelta(hours=5, minutes=30))


def _to_ist_date(val):
    if isinstance(val, datetime):
        dt = val if val.tzinfo else val.replace(tzinfo=timezone.utc)
        return dt.astimezone(IST).date()
    if isinstance(val, str) and val.strip():
        try:
            dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
            if not dt.tzinfo:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(IST).date()
        except ValueError:
            return None
    return None


def _calculate_user_streak(user_id: str) -> int:
    active_dates = set()

    for log in login_logs_col.find({"user_id": user_id}, {"logged_in_at": 1}):
        d = _to_ist_date(log.get("logged_in_at"))
        if d:
            active_dates.add(d)

    for session in sessions_col.find(
        {"user_id": user_id}, {"created_at": 1, "completed_at": 1}
    ):
        d = _to_ist_date(session.get("created_at") or session.get("completed_at"))
        if d:
            active_dates.add(d)

    for attempt in exam_attempts_col.find({"user_id": user_id}, {"created_at": 1}):
        d = _to_ist_date(attempt.get("created_at"))
        if d:
            active_dates.add(d)

    for prog in coding_progress_col.find(
        {"user_id": user_id, "solved": True}, {"updated_at": 1, "created_at": 1}
    ):
        d = _to_ist_date(prog.get("updated_at") or prog.get("created_at"))
        if d:
            active_dates.add(d)

    today = datetime.now(IST).date()
    if today in active_dates:
        cursor = today
    elif (today - timedelta(days=1)) in active_dates:
        cursor = today - timedelta(days=1)
    else:
        return 0

    streak = 0
    while cursor in active_dates:
        streak += 1
        cursor -= timedelta(days=1)

    return streak


@analytics_bp.route("/summary", methods=["GET"])
@jwt_required()
def get_summary():
    user_id = get_jwt_identity()

    # 1. Study Planner Tasks
    total_tasks = tasks_col.count_documents({"user_id": user_id})
    completed_tasks = tasks_col.count_documents({"user_id": user_id, "completed": True})

    # 2. Pomodoro Focus Minutes
    sessions = list(sessions_col.find({"user_id": user_id}))
    total_focus_minutes = sum(int(float(s.get("duration_minutes") or 0)) for s in sessions)
    total_sessions = len(sessions)

    # 3. Coding Progress
    valid_ids = {p["id"] for p in DSA_SHEET}
    solved_docs = coding_progress_col.find({"user_id": user_id, "solved": True})
    solved_ids = {
        d["problem_id"]
        for d in solved_docs
        if d.get("problem_id") in valid_ids
    }
    total_problems = len(DSA_SHEET)
    solved_problems = len(solved_ids)

    # Topic-wise coding breakdown
    topic_stats = {}
    for p in DSA_SHEET:
        topic = p["topic"]
        if topic not in topic_stats:
            topic_stats[topic] = {"solved": 0, "total": 0}
        topic_stats[topic]["total"] += 1
        if p["id"] in solved_ids:
            topic_stats[topic]["solved"] += 1

    # 4. Exam Prep Attempts & Subject-wise Average Accuracy
    attempts = list(exam_attempts_col.find({"user_id": user_id}))
    total_exams = len(attempts)
    avg_accuracy = (
        round(sum(float(a.get("accuracy") or 0) for a in attempts) / total_exams, 1)
        if total_exams > 0
        else 0
    )

    subject_scores = {}
    for a in attempts:
        subj = (a.get("subject") or "ALL").strip() or "ALL"
        subject_scores.setdefault(subj, []).append(float(a.get("accuracy") or 0))

    subject_accuracy = {
        subj: round(sum(vals) / len(vals), 1)
        for subj, vals in subject_scores.items()
    }

    return jsonify({
        "kpis": {
            "total_focus_minutes": total_focus_minutes,
            "total_sessions": total_sessions,
            "completed_tasks": completed_tasks,
            "total_tasks": total_tasks,
            "solved_problems": solved_problems,
            "total_problems": total_problems,
            "total_exams": total_exams,
            "avg_accuracy": avg_accuracy,
            "streak_days": _calculate_user_streak(user_id),
        },
        "subject_accuracy": subject_accuracy,
        "topic_stats": topic_stats,
    }), 200