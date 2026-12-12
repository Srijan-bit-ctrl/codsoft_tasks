from flask import Blueprint, jsonify
from sqlalchemy.exc import IntegrityError

from .. import APIError
from ..models import Student, db
from ..utils import get_json, query_list
from ..validators import validate_student

bp = Blueprint("students", __name__, url_prefix="/students")


def _get_or_404(sid):
    s = db.session.get(Student, sid)
    if not s:
        raise APIError(f"Student {sid} not found", 404)
    return s


def _commit():
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise APIError("A student with this email already exists", 409)


@bp.post("")
def create():
    s = Student(**validate_student(get_json()))
    db.session.add(s)
    _commit()
    return jsonify(s.to_dict()), 201


@bp.get("")
def list_():
    return jsonify(query_list(
        Student, ["name", "email"], ["department", "age"],
        {"id", "name", "email", "age", "department", "created_at"},
        Student.to_dict))


@bp.get("/<int:sid>")
def get(sid):
    return jsonify(_get_or_404(sid).to_dict())


@bp.put("/<int:sid>")
@bp.patch("/<int:sid>")
def update(sid):
    s = _get_or_404(sid)
    for k, v in validate_student(get_json(), partial=True).items():
        setattr(s, k, v)
    _commit()
    return jsonify(s.to_dict())


@bp.delete("/<int:sid>")
def delete(sid):
    db.session.delete(_get_or_404(sid))
    db.session.commit()
    return "", 204


@bp.get("/<int:sid>/courses")
def student_courses(sid):
    s = _get_or_404(sid)
    return jsonify([
        {**e.course.to_dict(), "grade": e.grade, "enrollment_id": e.id}
        for e in s.enrollments])
