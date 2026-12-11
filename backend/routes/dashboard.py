from datetime import datetime, timezone
from bson import ObjectId
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from db import tasks_col, sessions_col

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/api")


# ================= STUDY PLANNER TASKS =================

@dashboard_bp.route("/tasks", methods=["GET"])
@jwt_required()
def get_tasks():
    user_id = get_jwt_identity()
    tasks = list(tasks_col.find({"user_id": user_id}).sort("created_at", 1))
    result = [
        {
            "id": str(t["_id"]),
            "text": t["text"],
            "completed": t.get("completed", False),
        }
        for t in tasks
    ]
    return jsonify({"tasks": result}), 200


@dashboard_bp.route("/tasks", methods=["POST"])
@jwt_required()
def add_task():
    user_id = get_jwt_identity()
    data = request.get_json() or {}
    text = (data.get("text") or "").strip()

    if not text:
        return jsonify({"error": "Task text is required"}), 400

    doc = {
        "user_id": user_id,
        "text": text,
        "completed": False,
        "created_at": datetime.now(timezone.utc),
    }
    res = tasks_col.insert_one(doc)
    return jsonify({
        "task": {
            "id": str(res.inserted_id),
            "text": text,
            "completed": False,
        }
    }), 201


@dashboard_bp.route("/tasks/<task_id>", methods=["PUT"])
@jwt_required()
def toggle_task(task_id):
    if not ObjectId.is_valid(task_id):
        return jsonify({"error": "Invalid task ID"}), 400

    user_id = get_jwt_identity()
    data = request.get_json() or {}
    completed = bool(data.get("completed", False))

    res = tasks_col.update_one(
        {"_id": ObjectId(task_id), "user_id": user_id},
        {"$set": {"completed": completed}},
    )
    if res.matched_count == 0:
        return jsonify({"error": "Task not found"}), 404

    return jsonify({"message": "Task updated"}), 200


@dashboard_bp.route("/tasks/<task_id>", methods=["DELETE"])
@jwt_required()
def delete_task(task_id):
    if not ObjectId.is_valid(task_id):
        return jsonify({"error": "Invalid task ID"}), 400

    user_id = get_jwt_identity()
    res = tasks_col.delete_one({"_id": ObjectId(task_id), "user_id": user_id})
    if res.deleted_count == 0:
        return jsonify({"error": "Task not found"}), 404

    return jsonify({"message": "Task deleted"}), 200


# ================= POMODORO SESSIONS =================

@dashboard_bp.route("/sessions", methods=["POST"])
@jwt_required()
def log_session():
    user_id = get_jwt_identity()
    data = request.get_json() or {}
    subject = (data.get("subject") or "General Focus").strip() or "General Focus"

    try:
        duration = int(data.get("duration_minutes", 25))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid duration_minutes"}), 400

    duration = max(1, min(duration, 480))

    doc = {
        "user_id": user_id,
        "subject": subject,
        "duration_minutes": duration,
        "completed_at": datetime.now(timezone.utc),
    }
    res = sessions_col.insert_one(doc)
    return jsonify({"message": "Session logged", "id": str(res.inserted_id)}), 201


@dashboard_bp.route("/sessions", methods=["GET"])
@jwt_required()
def get_sessions():
    user_id = get_jwt_identity()
    sessions = list(sessions_col.find({"user_id": user_id}).sort("completed_at", -1).limit(50))
    result = [
        {
            "id": str(s["_id"]),
            "subject": s.get("subject", "General Focus"),
            "duration_minutes": s.get("duration_minutes", 25),
            "completed_at": s["completed_at"].isoformat() if s.get("completed_at") else None,
        }
        for s in sessions
    ]
    return jsonify({"sessions": result}), 200