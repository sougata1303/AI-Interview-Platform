from datetime import datetime, timezone
import os
from bson import ObjectId
from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from db import users_col, login_logs_col

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _record_login(user_id: str, email: str, provider: str) -> None:
    now = datetime.now(timezone.utc)
    users_col.update_one(
        {"_id": ObjectId(user_id)},
        {
            "$inc": {"login_count": 1},
            "$set": {"last_login_at": now},
        },
    )
    login_logs_col.insert_one({
        "user_id": user_id,
        "email": email,
        "provider": provider,
        "ip_address": request.headers.get("X-Forwarded-For", request.remote_addr),
        "user_agent": request.headers.get("User-Agent", ""),
        "logged_in_at": now,
    })


def _serialize_user(user: dict) -> dict:
    doc = dict(user)
    doc["id"] = str(doc.pop("_id"))
    doc.pop("password_hash", None)
    for dt_field in ("created_at", "last_login_at"):
        if isinstance(doc.get(dt_field), datetime):
            doc[dt_field] = doc[dt_field].isoformat()
    doc.setdefault("role", "Frontend Developer")
    doc.setdefault("company", "Google")
    return doc


@auth_bp.route("/signup", methods=["POST"])
def signup():
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not name or not email or not password:
        return jsonify({"error": "Name, email, and password are required"}), 400

    if users_col.find_one({"email": email}):
        return jsonify({"error": "An account with this email already exists"}), 409

    now = datetime.now(timezone.utc)
    user_doc = {
        "name": name,
        "email": email,
        "password_hash": generate_password_hash(password),
        "auth_provider": "local",
        "role": "Frontend Developer",
        "company": "Google",
        "login_count": 0,
        "created_at": now,
    }

    result = users_col.insert_one(user_doc)
    user_id = str(result.inserted_id)
    _record_login(user_id, email, "local")
    token = create_access_token(identity=user_id)

    return jsonify({
        "message": "Signup successful",
        "token": token,
        "user": {
            "id": user_id,
            "name": name,
            "email": email,
            "role": user_doc["role"],
            "company": user_doc["company"],
        },
    }), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    user = users_col.find_one({"email": email})
    if not user:
        return jsonify({"error": "Invalid email or password"}), 401

    if not user.get("password_hash"):
        return jsonify({"error": "This account uses Google Sign-In. Please continue with Google."}), 400

    if not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid email or password"}), 401

    user_id = str(user["_id"])
    _record_login(user_id, email, "local")
    token = create_access_token(identity=user_id)

    return jsonify({
        "message": "Login successful",
        "token": token,
        "user": {
            "id": user_id,
            "name": user["name"],
            "email": user["email"],
            "role": user.get("role", "Frontend Developer"),
            "company": user.get("company", "Google"),
        },
    }), 200


@auth_bp.route("/google", methods=["POST"])
def google_auth():
    data = request.get_json() or {}
    credential = data.get("credential")
    if not credential:
        return jsonify({"error": "Missing Google credential"}), 400

    client_id = os.getenv("GOOGLE_CLIENT_ID")
    if not client_id:
        return jsonify({"error": "Google Sign-In is not configured on the server"}), 500

    try:
        idinfo = id_token.verify_oauth2_token(
            credential, google_requests.Request(), client_id
        )
        if not idinfo.get("email_verified"):
            return jsonify({"error": "Google email is not verified"}), 401

        email = idinfo["email"].lower()
        name = idinfo.get("name", email.split("@")[0])
    except Exception as e:
        return jsonify({"error": f"Invalid Google token: {str(e)}"}), 401

    user = users_col.find_one({"email": email})
    if not user:
        user_doc = {
            "name": name,
            "email": email,
            "password_hash": None,
            "auth_provider": "google",
            "role": "Frontend Developer",
            "company": "Google",
            "login_count": 0,
            "created_at": datetime.now(timezone.utc),
        }
        result = users_col.insert_one(user_doc)
        user_id = str(result.inserted_id)
        role = user_doc["role"]
        company = user_doc["company"]
    else:
        user_id = str(user["_id"])
        name = user.get("name", name)
        role = user.get("role", "Frontend Developer")
        company = user.get("company", "Google")

    _record_login(user_id, email, "google")
    token = create_access_token(identity=user_id)

    return jsonify({
        "message": "Google login successful",
        "token": token,
        "user": {
            "id": user_id,
            "name": name,
            "email": email,
            "role": role,
            "company": company,
        },
    }), 200


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def get_me():
    user_id = get_jwt_identity()
    if not ObjectId.is_valid(user_id):
        return jsonify({"error": "Invalid user session"}), 401

    user = users_col.find_one({"_id": ObjectId(user_id)}, {"password_hash": 0})
    if not user:
        return jsonify({"error": "User not found"}), 404

    return jsonify({"user": _serialize_user(user)}), 200


@auth_bp.route("/me", methods=["PUT"])
@jwt_required()
def update_me():
    user_id = get_jwt_identity()
    if not ObjectId.is_valid(user_id):
        return jsonify({"error": "Invalid user session"}), 401

    data = request.get_json() or {}
    updates = {}
    for field in ("name", "email", "role", "company"):
        if field in data and str(data[field]).strip():
            val = str(data[field]).strip()
            updates[field] = val.lower() if field == "email" else val

    if not updates:
        return jsonify({"error": "No valid fields to update"}), 400

    if "email" in updates:
        existing = users_col.find_one({
            "email": updates["email"],
            "_id": {"$ne": ObjectId(user_id)},
        })
        if existing:
            return jsonify({"error": "That email is already in use by another account"}), 409

    users_col.update_one({"_id": ObjectId(user_id)}, {"$set": updates})
    user = users_col.find_one({"_id": ObjectId(user_id)}, {"password_hash": 0})
    if not user:
        return jsonify({"error": "User not found"}), 404

    return jsonify({"message": "Profile updated", "user": _serialize_user(user)}), 200


@auth_bp.route("/login-stats", methods=["GET"])
@jwt_required()
def get_login_stats():
    now = datetime.now(timezone.utc)
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)

    total_registered_users = users_col.count_documents({})
    total_logins = login_logs_col.count_documents({})
    active_users_today = len(
        login_logs_col.distinct("user_id", {"logged_in_at": {"$gte": start_of_day}})
    )

    recent_cursor = login_logs_col.find({}, {"_id": 0}).sort("logged_in_at", -1).limit(10)
    recent_logins = []
    for item in recent_cursor:
        if isinstance(item.get("logged_in_at"), datetime):
            item["logged_in_at"] = item["logged_in_at"].isoformat()
        recent_logins.append(item)

    return jsonify({
        "total_registered_users": total_registered_users,
        "total_logins": total_logins,
        "active_users_today": active_users_today,
        "recent_logins": recent_logins,
    }), 200