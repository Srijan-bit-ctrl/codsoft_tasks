"""Application factory for the Library Management System API."""
from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from .models import db


class APIError(Exception):
    """Client-facing error, rendered as a JSON response."""

    def __init__(self, message, status=400, details=None):
        super().__init__(message)
        self.message, self.status, self.details = message, status, details


def create_app(config=None):
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///library.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    if config:
        app.config.update(config)
    db.init_app(app)

    from .routes.authors import bp as authors
    from .routes.books import bp as books
    from .routes.members import bp as members
    from .routes.loans import bp as loans
    from .routes.reports import bp as reports
    for bp in (authors, books, members, loans, reports):
        app.register_blueprint(bp)

    @app.get("/")
    def health():
        return jsonify(status="ok", service="library-management-api")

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
