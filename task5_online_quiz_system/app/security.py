"""Password hashing, signed bearer tokens and role-based access decorators."""
from functools import wraps

from flask import current_app, g, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from . import APIError
from .models import User, db


def hash_password(pw):
    return generate_password_hash(pw)


def verify_password(user, pw):
    return check_password_hash(user.password_hash, pw)


def _serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="quiz-auth")


def make_token(user):
    return _serializer().dumps({"uid": user.id})


def auth_required(role=None):
    """Require a valid Bearer token; optionally require a specific role."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            header = request.headers.get("Authorization", "")
            if not header.startswith("Bearer "):
                raise APIError("Missing or malformed Authorization header (use 'Bearer <token>')", 401)
            try:
                data = _serializer().loads(header[7:].strip(), max_age=current_app.config["TOKEN_MAX_AGE"])
            except SignatureExpired:
                raise APIError("Token expired, please log in again", 401)
            except BadSignature:
                raise APIError("Invalid token", 401)
            user = db.session.get(User, data.get("uid"))
            if not user:
                raise APIError("User no longer exists", 401)
            if role and user.role != role:
                raise APIError(f"{role.capitalize()} access required", 403)
            g.user = user
            return fn(*args, **kwargs)
        return wrapper
    return decorator
