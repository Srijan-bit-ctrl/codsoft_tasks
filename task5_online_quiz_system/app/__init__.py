"""Application factory for the Online Quiz System API."""
from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from . import config
from .models import db


class APIError(Exception):
    """Client-facing error, rendered as a JSON response."""

    def __init__(self, message, status=400, details=None):
        super().__init__(message)
        self.message, self.status, self.details = message, status, details


def create_app(overrides=None):
    app = Flask(__name__)
    app.config.update(
        SQLALCHEMY_DATABASE_URI="sqlite:///quiz.db",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SECRET_KEY=config.SECRET_KEY, ADMIN_KEY=config.ADMIN_KEY,
        TOKEN_MAX_AGE=config.TOKEN_MAX_AGE, GRACE_SECONDS=config.GRACE_SECONDS,
    )
    if overrides:
        app.config.update(overrides)
    db.init_app(app)

    from .routes.auth import bp as auth
    from .routes.quizzes import bp as quizzes
    from .routes.attempts import bp as attempts
    from .routes.analytics import bp as analytics
    for bp in (auth, quizzes, attempts, analytics):
        app.register_blueprint(bp)

    @app.get("/")
    def health():
        return jsonify(status="ok", service="online-quiz-api")

    @app.errorhandler(APIError)
    def api_error(e):
        body = {"error": e.message}
        if e.details:
            body["details"] = e.details
        return jsonify(body), e.status

    @app.errorhandler(HTTPException)
    def http_error(e):
        return jsonify(error=e.description), e.code

    @app.errorhandler(Exception)
    def unexpected(e):
        db.session.rollback()
        app.logger.exception(e)
        return jsonify(error="Internal server error"), 500

    with app.app_context():
        db.create_all()
    return app
