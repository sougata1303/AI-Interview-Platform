import dns.resolver
dns.resolver.default_resolver = dns.resolver.Resolver(configure=False)
dns.resolver.default_resolver.nameservers = ["8.8.8.8", "1.1.1.1"]

import certifi
from pymongo import MongoClient
from config import Config

client = MongoClient(
    Config.MONGO_URI,
    tls=True,
    tlsCAFile=certifi.where(),
    tlsAllowInvalidCertificates=True,
    serverSelectionTimeoutMS=20000,
)
db = client.get_default_database()

# Collections
users_col = db["users"]
login_logs_col = db["login_logs"]
sessions_col = db["sessions"]
tasks_col = db["tasks"]
exam_attempts_col = db["exam_attempts"]
coding_progress_col = db["coding_progress"]
resume_reports_col = db["resume_reports"]
interview_sessions_col = db["interview_sessions"]

try:
    users_col.create_index("email", unique=True)
    login_logs_col.create_index("logged_in_at")
    sessions_col.create_index("user_id")
    tasks_col.create_index("user_id")
    exam_attempts_col.create_index("user_id")
    coding_progress_col.create_index([("user_id", 1), ("problem_id", 1)], unique=True)
    resume_reports_col.create_index([("user_id", 1), ("created_at", -1)])
    interview_sessions_col.create_index("user_id")
except Exception as e:
    print("Index setup skipped on startup:", e)