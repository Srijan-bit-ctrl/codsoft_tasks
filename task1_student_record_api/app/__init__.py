"""Application factory for the Student Record Management API."""
from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from .models import db


class APIError(Exception):
    """Raised for any client-facing error; converted to a JSON response."""

    def __init__(self, message, status=400, details=None):
        super().__init__(message)
        self.message, self.status, self.details = message, status, details


def create_app(config=None):
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///students.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    if config:
        app.config.update(config)

    db.init_app(app)

    from .routes.students import bp as students_bp
    from .routes.courses import bp as courses_bp
    from .routes.enrollments import bp as enrollments_bp

    for bp in (students_bp, courses_bp, enrollments_bp):
        app.register_blueprint(bp)

    @app.get("/")
    def health():
        return jsonify(status="ok", service="student-record-api")

    @app.errorhandler(APIError)
    def handle_api_error(e):
        body = {"error": e.message}
        if e.details:
            body["details"] = e.details
        return jsonify(body), e.status

    @app.errorhandler(HTTPException)
    def handle_http(e):
        return jsonify(error=e.description), e.code

    @app.errorhandler(Exception)
    def handle_unexpected(e):
        db.session.rollback()
        app.logger.exception(e)
        return jsonify(error="Internal server error"), 500

    with app.app_context():
        db.create_all()
    return app
