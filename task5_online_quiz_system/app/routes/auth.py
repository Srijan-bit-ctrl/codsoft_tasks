from flask import Blueprint, current_app, g, jsonify
from sqlalchemy import func

from .. import APIError
from ..models import Attempt, User, db
from ..security import auth_required, hash_password, make_token, verify_password
from ..utils import commit_or_conflict, get_json
from ..validators import validate_login, validate_register

bp = Blueprint("auth", __name__, url_prefix="/auth")


@bp.post("/register")
def register():
    data = validate_register(get_json())
    role = "participant"
    if data["admin_key"] is not None:           # admins must present the server's admin key
        if data["admin_key"] != current_app.config["ADMIN_KEY"]:
            raise APIError("Invalid admin key", 403)
        role = "admin"
    if User.query.filter(func.lower(User.username) == data["username"].lower()).first():
        raise APIError("Username already taken", 409)
    user = User(username=data["username"], email=data["email"],
                password_hash=hash_password(data["password"]), role=role)
    db.session.add(user)
    commit_or_conflict("Username or email already registered")
    return jsonify(user.to_dict()), 201


@bp.post("/login")
def login():
    data = validate_login(get_json())
    user = User.query.filter(func.lower(User.username) == data["username"].lower()).first()
    if not user or not verify_password(user, data["password"]):
        raise APIError("Invalid username or password", 401)
    return jsonify({"token": make_token(user), "token_type": "Bearer", "user": user.to_dict()})


@bp.get("/me")
@auth_required()
def me():
    return jsonify(g.user.to_dict())


@bp.get("/me/stats")
@auth_required("participant")
def my_stats():
    done = Attempt.query.filter_by(user_id=g.user.id, status="submitted").all()
    pcts = [a.percentage for a in done]
    return jsonify({
        "total_attempts": len(done),
        "quizzes_taken": len({a.quiz_id for a in done}),
        "average_percentage": round(sum(pcts) / len(pcts), 2) if pcts else 0.0,
        "best_percentage": max(pcts, default=0.0),
        "attempts_passed": sum(a.passed for a in done),
        "certificates_earned": sum(a.certificate_eligible for a in done),
    })
