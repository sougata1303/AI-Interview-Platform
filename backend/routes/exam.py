import re
from collections import defaultdict
from datetime import datetime, timezone
from bson import ObjectId
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from db import db, exam_attempts_col

exam_bp = Blueprint("exam", __name__, url_prefix="/api/exam")
questions_col = db["questions"]

APTITUDE_VISUAL_RE = re.compile(
    r"(given figures?|transparent sheet|mirror image|water image|"
    r"unfolded form|positions?\s+[x-z]|consider the given graph|different from the rest)",
    re.IGNORECASE,
)


def _is_unsolvable_visual(doc: dict) -> bool:
    """Return True if a question depends on a diagram/figure that has no image_url attached."""
    if doc.get("image_url"):
        return False

    opts = doc.get("options") or []
    if any(re.search(r"figure\s*\(", str(opt), re.IGNORECASE) for opt in opts):
        return True

    if str(doc.get("subject", "")).strip().lower() == "aptitude":
        q_text = str(doc.get("question_text") or "")
        # Allow table-based Aptitude questions (which use Markdown pipes), block missing-chart questions
        if "|" not in q_text and APTITUDE_VISUAL_RE.search(q_text):
            return True

    return False


@exam_bp.route("/meta", methods=["GET"])
@jwt_required()
def get_exam_meta():
    user_id = get_jwt_identity()
    subject = (request.args.get("subject") or "DBMS").strip()

    base_filter = {"is_active": {"$ne": False}}
    if subject.upper() != "ALL":
        base_filter["subject"] = {"$regex": f"^{re.escape(subject)}$", "$options": "i"}

    docs = list(
        questions_col.find(
            base_filter,
            {"subject": 1, "topic_tag": 1, "question_text": 1, "options": 1, "image_url": 1},
        )
    )

    topic_counts = defaultdict(int)
    for d in docs:
        if _is_unsolvable_visual(d):
            continue
        t_name = d.get("topic_tag")
        if t_name:
            topic_counts[t_name] += 1

    topics = [
        {"topic": t_name, "count": topic_counts[t_name]}
        for t_name in sorted(topic_counts.keys())
    ]
    total_available = sum(t["count"] for t in topics)

    recent_query = {"user_id": user_id}
    if subject.upper() != "ALL":
        recent_query["subject"] = {"$regex": f"^{re.escape(subject)}$", "$options": "i"}

    recent_attempts = list(
        exam_attempts_col.find(recent_query).sort("created_at", -1).limit(5)
    )
    available_topic_names = {t["topic"] for t in topics}
    weak_set = []
    for att in recent_attempts:
        for wt in att.get("weak_topics", []):
            if wt in available_topic_names and wt not in weak_set:
                weak_set.append(wt)

    return jsonify({
        "subject": subject,
        "total_available": total_available,
        "topics": topics,
        "weak_topics": weak_set,
    }), 200


@exam_bp.route("/questions", methods=["GET"])
@jwt_required()
def get_exam_questions():
    user_id = get_jwt_identity()
    subject = (request.args.get("subject") or "DBMS").strip()
    topic = (request.args.get("topic") or "ALL").strip()
    difficulty = (request.args.get("difficulty") or "ALL").strip()
    limit = min(30, max(1, int(request.args.get("limit", 10))))

    match_query = {"is_active": {"$ne": False}}

    if subject and subject.upper() != "ALL":
        match_query["subject"] = {"$regex": f"^{re.escape(subject)}$", "$options": "i"}

    if topic.upper() == "WEAK":
        weak_lookup = {"user_id": user_id, "weak_topics.0": {"$exists": True}}
        if subject and subject.upper() != "ALL":
            weak_lookup["subject"] = {"$regex": f"^{re.escape(subject)}$", "$options": "i"}
        latest = exam_attempts_col.find_one(weak_lookup, sort=[("created_at", -1)])
        weak_topics = latest.get("weak_topics", []) if latest else []
        if weak_topics:
            match_query["topic_tag"] = {"$in": weak_topics}
    elif topic and topic.upper() != "ALL":
        match_query["topic_tag"] = topic

    if difficulty and difficulty.upper() != "ALL":
        match_query["difficulty"] = {"$regex": f"^{re.escape(difficulty)}$", "$options": "i"}

    pipeline = [
        {"$match": match_query},
        {"$sample": {"size": limit * 3}},
    ]
    docs = list(questions_col.aggregate(pipeline))

    questions = []
    for d in docs:
        if _is_unsolvable_visual(d):
            continue

        questions.append({
            "id": str(d["_id"]),
            "subject": d.get("subject", "DBMS"),
            "topic_tag": d.get("topic_tag", "General"),
            "difficulty": d.get("difficulty", "Medium"),
            "question_text": d["question_text"],
            "image_url": d.get("image_url"),
            "options": d["options"],
        })
        if len(questions) >= limit:
            break

    return jsonify({
        "questions": questions,
        "count": len(questions),
    }), 200


@exam_bp.route("/submit", methods=["POST"])
@jwt_required()
def submit_exam():
    user_id = get_jwt_identity()
    data = request.get_json(silent=True) or {}
    answers = data.get("answers") or []
    subject = (data.get("subject") or "DBMS").strip()
    selected_topic = (data.get("topic") or "Mixed Topics").strip()
    time_taken_seconds = int(data.get("time_taken_seconds") or 0)

    if not answers:
        return jsonify({"error": "No answers submitted."}), 400

    score = 0
    total = 0
    topic_stats = defaultdict(lambda: {"correct": 0, "total": 0})
    results = []

    for item in answers:
        qid = item.get("question_id")
        if not qid or not ObjectId.is_valid(qid):
            continue

        q_doc = questions_col.find_one({"_id": ObjectId(qid)})
        if not q_doc:
            continue

        total += 1
        selected = item.get("selected_option")
        correct_idx = int(q_doc["correct_answer"])
        is_correct = selected is not None and int(selected) == correct_idx

        topic_tag = q_doc.get("topic_tag", "General")
        topic_stats[topic_tag]["total"] += 1
        if is_correct:
            score += 1
            topic_stats[topic_tag]["correct"] += 1

        results.append({
            "question_id": qid,
            "subject": q_doc.get("subject", subject),
            "topic_tag": topic_tag,
            "difficulty": q_doc.get("difficulty", "Medium"),
            "question_text": q_doc["question_text"],
            "image_url": q_doc.get("image_url"),
            "options": q_doc["options"],
            "selected_option": int(selected) if selected is not None else None,
            "correct_answer": correct_idx,
            "is_correct": is_correct,
            "explanation": q_doc.get("explanation", ""),
        })

    if total == 0:
        return jsonify({"error": "No valid questions found in submission."}), 400

    accuracy = round((score / total) * 100, 1)
    topic_breakdown = []
    weak_topics = []

    for t_name, st in topic_stats.items():
        t_acc = round((st["correct"] / st["total"]) * 100, 1)
        topic_breakdown.append({
            "topic": t_name,
            "correct": st["correct"],
            "total": st["total"],
            "accuracy": t_acc,
        })
        if t_acc < 60.0:
            weak_topics.append(t_name)

    if weak_topics:
        ai_advice = (
            f"Priority revision needed in: {', '.join(weak_topics)} (below 60% accuracy). "
            "Review the step-by-step solutions below and run a Weak Topics Drill next."
        )
    elif accuracy >= 80.0:
        ai_advice = (
            f"Strong {accuracy}% accuracy! Try filtering by Hard difficulty or increasing the test length to 20 questions."
        )
    else:
        ai_advice = (
            f"Solid {accuracy}% score with no single chapter below 60%. Review the missed explanations below to push past 85%."
        )

    now = datetime.now(timezone.utc)
    attempt_doc = {
        "user_id": user_id,
        "subject": subject,
        "topic": selected_topic,
        "score": score,
        "total": total,
        "accuracy": accuracy,
        "weak_topics": weak_topics,
        "topic_breakdown": topic_breakdown,
        "time_taken_seconds": time_taken_seconds,
        "created_at": now,
    }
    inserted = exam_attempts_col.insert_one(attempt_doc)

    return jsonify({
        "attempt_id": str(inserted.inserted_id),
        "subject": subject,
        "score": score,
        "total": total,
        "accuracy": accuracy,
        "weak_topics": weak_topics,
        "topic_breakdown": topic_breakdown,
        "ai_advice": ai_advice,
        "results": results,
    }), 200


@exam_bp.route("/history", methods=["GET"])
@jwt_required()
def get_exam_history():
    user_id = get_jwt_identity()
    docs = list(
        exam_attempts_col.find({"user_id": user_id})
        .sort("created_at", -1)
        .limit(10)
    )

    history = []
    for d in docs:
        created = d.get("created_at")
        history.append({
            "id": str(d["_id"]),
            "subject": d.get("subject", "DBMS"),
            "topic": d.get("topic", "Mixed Topics"),
            "score": d.get("score", 0),
            "total": d.get("total", 0),
            "accuracy": d.get("accuracy", 0),
            "weak_topics": d.get("weak_topics", []),
            "created_at": created.isoformat() if isinstance(created, datetime) else str(created or ""),
        })

    return jsonify({"history": history}), 200