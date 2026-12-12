from flask import Blueprint, jsonify
from sqlalchemy.exc import IntegrityError

from .. import APIError
from ..models import Course, db
from ..utils import get_json, query_list
from ..validators import validate_course

bp = Blueprint("courses", __name__, url_prefix="/courses")


def _get_or_404(cid):
    c = db.session.get(Course, cid)
    if not c:
        raise APIError(f"Course {cid} not found", 404)
    return c


def _commit():
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise APIError("A course with this code already exists", 409)


@bp.post("")
def create():
    c = Course(**validate_course(get_json()))
    db.session.add(c)
    _commit()
    return jsonify(c.to_dict()), 201


@bp.get("")
def list_():
    return jsonify(query_list(
        Course, ["code", "title", "instructor"], ["credits", "instructor"],
        {"id", "code", "title", "credits", "instructor"}, Course.to_dict))


@bp.get("/<int:cid>")
def get(cid):
    return jsonify(_get_or_404(cid).to_dict())


@bp.put("/<int:cid>")
@bp.patch("/<int:cid>")
def update(cid):
    c = _get_or_404(cid)
    for k, v in validate_course(get_json(), partial=True).items():
        setattr(c, k, v)
    _commit()
    return jsonify(c.to_dict())


@bp.delete("/<int:cid>")
def delete(cid):
    db.session.delete(_get_or_404(cid))
    db.session.commit()
    return "", 204


@bp.get("/<int:cid>/students")
def course_students(cid):
    c = _get_or_404(cid)
    return jsonify([
        {**e.student.to_dict(), "grade": e.grade, "enrollment_id": e.id}
        for e in c.enrollments])
