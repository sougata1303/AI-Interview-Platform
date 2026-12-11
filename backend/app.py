from flask import Flask, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from config import Config
from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.exam import exam_bp
from routes.coding import coding_bp
from routes.analytics import analytics_bp
from routes.resume import resume_bp
from routes.profile import profile_bp

app = Flask(__name__)
app.config.from_object(Config)

CORS(
    app,
    resources={r"/api/*": {"origins": "*"}},
    methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)
jwt = JWTManager(app)


@jwt.expired_token_loader
def expired_token_callback(jwt_header, jwt_payload):
    return jsonify({"error": "Session expired. Please log in again."}), 401


@jwt.invalid_token_loader
def invalid_token_callback(reason):
    return jsonify({"error": "Invalid authentication token."}), 401


@jwt.unauthorized_loader
def missing_token_callback(reason):
    return jsonify({"error": "Authorization token is missing."}), 401


@app.errorhandler(Exception)
def handle_unexpected_error(err):
    app.logger.exception("Unhandled server error: %s", err)
    return jsonify({"error": f"Server error: {str(err)}"}), 500


app.register_blueprint(auth_bp)
app.register_blueprint(dashboard_bp)
app.register_blueprint(exam_bp)
app.register_blueprint(coding_bp)
app.register_blueprint(analytics_bp)
app.register_blueprint(resume_bp)
app.register_blueprint(profile_bp)


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200


if __name__ == "__main__":
    app.run(debug=True, port=5000, use_reloader=False)