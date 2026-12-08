import hmac
import logging
import os
import threading
from urllib.parse import urlparse

from flask import Flask, Response, abort, jsonify, render_template, request
from werkzeug.middleware.proxy_fix import ProxyFix

import config  # keep first: it sets server-safe defaults before ultralytics loads
from agents.common import VIOLATION_NAMES
from database import db
from routes.api_routes import api
from routes.main_routes import main
from routes.report_routes import reports
from services.incident_service import fail_interrupted_jobs

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger("startup")


def create_app():
    db.init_db()
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_MB * 1024 * 1024
    # Render terminates HTTPS at its proxy; trust one proxy hop for scheme/client IP
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
    app.register_blueprint(main)
    app.register_blueprint(api, url_prefix="/api")
    app.register_blueprint(reports, url_prefix="/reports")

    @app.context_processor
    def shared_values():
        unread = db.query_one("SELECT COUNT(*) AS n FROM notifications WHERE is_read = 0")["n"]
        return {"project_title": config.PROJECT_TITLE, "unread_count": unread,
                "violation_names": VIOLATION_NAMES}

    @app.before_request
    def optional_password():
        """Off unless BASIC_AUTH_PASSWORD is set. The health check stays open."""
        password = os.getenv("BASIC_AUTH_PASSWORD", "")
        if not password or request.path == "/api/health":
            return None
        user = os.getenv("BASIC_AUTH_USER", "admin")
        given = request.authorization
        if (given and hmac.compare_digest(given.username or "", user)
                and hmac.compare_digest(given.password or "", password)):
            return None
        return Response("Login required", 401,
                        {"WWW-Authenticate": 'Basic realm="Safety Monitoring"'})

    @app.before_request
    def block_other_sites():
        # another website open in the same browser must not change our data
        origin = request.headers.get("Origin")
        if request.method not in ("GET", "HEAD", "OPTIONS") and origin:
            if urlparse(origin).netloc != request.host:
                abort(403)

    def error_page(code, message):
        if request.path.startswith("/api/"):
            return jsonify(error=message), code
        return render_template("error.html", code=code, message=message), code

    @app.errorhandler(403)
    def forbidden(_):
        return error_page(403, "Request blocked")

    @app.errorhandler(404)
    def not_found(_):
        return error_page(404, "Not found")

    @app.errorhandler(413)
    def too_large(_):
        return error_page(413, f"File is larger than {config.MAX_UPLOAD_MB} MB")

    @app.errorhandler(500)
    def server_error(_):
        return error_page(500, "Something went wrong. Please try again.")

    return app


def _preload_models():
    """Load the AI models once at startup so the first user is not kept waiting,
    and so a broken model shows up in the logs immediately."""
    try:
        from detection.detector import get_detector
        from risk_engine.risk_model import load_model
        settings = config.load_settings()
        detector = get_detector(settings)
        logger.info("YOLO model ready: %s (%d classes, device=%s)", settings["model_file"],
                    len(detector.supported_labels()), detector.device)
        logger.info("Risk model: %s", "Random Forest loaded" if load_model()
                    else "NOT loaded, using rule-based scoring")
    except Exception:
        logger.exception("Model preload failed (analysis will retry when used)")


def startup_tasks():
    # Jobs that were running when the previous process stopped can never finish.
    # This relies on running a single Gunicorn worker (see gunicorn.conf.py).
    fail_interrupted_jobs()
    if os.getenv("PRELOAD_MODELS", "1") == "1":
        threading.Thread(target=_preload_models, name="preload", daemon=True).start()


# Module-level application object: this is what `gunicorn app:app` imports.
app = create_app()
if os.getenv("SAFETY_SKIP_STARTUP") != "1":
    startup_tasks()


if __name__ == "__main__":
    app.run(host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "5000")), debug=False)
