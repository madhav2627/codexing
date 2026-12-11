import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, g, jsonify, request

from app.auth.security import get_or_create_csrf_token, load_current_user, verify_csrf_token
from app.cli import register_cli_commands
from app.config import CONFIG_MAP
from app.extensions import db, limiter, migrate
from app.routes import ALL_BLUEPRINTS

load_dotenv()


def create_app(config_name: str | None = None) -> Flask:
    flask_app = Flask(__name__, instance_relative_config=True)

    env_name = config_name or os.getenv("FLASK_ENV", "development")
    cfg_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])
    flask_app.config.from_object(cfg_cls)

    Path(flask_app.instance_path).mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=logging.INFO if not flask_app.debug else logging.DEBUG,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    db.init_app(flask_app)
    migrate.init_app(flask_app, db)
    limiter.init_app(flask_app)

    # Import models so Alembic / Flask-Migrate detects all tables
    import app.models as _models  # noqa: F401

    for bp in ALL_BLUEPRINTS:
        flask_app.register_blueprint(bp)

    register_cli_commands(flask_app)

    @flask_app.get("/healthz")
    def _healthz():
        return jsonify({"status": "ok"}), 200

    @flask_app.before_request
    def _before_request():
        load_current_user()
        if request.path.startswith("/api/") and request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if not verify_csrf_token():
                return jsonify({"error": "Invalid or missing CSRF token."}), 403

    @flask_app.after_request
    def _security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if not request.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
            response.headers["Pragma"] = "no-cache"
        return response

    @flask_app.context_processor
    def _inject_template_globals():
        return {
            "current_user": getattr(g, "current_user", None),
            "csrf_token": get_or_create_csrf_token(),
        }

    @flask_app.errorhandler(404)
    def _not_found(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Endpoint not found."}), 404
        err_tpl = Path(flask_app.template_folder) / "errors" / "404.html"
        if err_tpl.exists():
            return flask_app.jinja_env.get_or_select_template("errors/404.html").render(), 404
        return "Not Found", 404

    @flask_app.errorhandler(429)
    def _rate_limited(err):
        return jsonify({"error": "Too many requests. Please slow down and try again shortly."}), 429

    @flask_app.errorhandler(500)
    def _server_error(err):
        flask_app.logger.exception("Unhandled server error: %s", err)
        if request.path.startswith("/api/"):
            return jsonify({"error": "An unexpected internal server error occurred."}), 500
        return "Internal Server Error", 500

    return flask_app
