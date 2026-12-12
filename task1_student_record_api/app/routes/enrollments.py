from flask import Blueprint, jsonify
from sqlalchemy.exc import IntegrityError

from .. import APIError
from ..models import Course, Enrollment, Student, db
from ..utils import get_json, query_list
from ..validators import validate_enrollment

bp = Blueprint("enrollments", __name__, url_prefix="/enrollments")


def _get_or_404(eid):
    e = db.session.get(Enrollment, eid)
    if not e:
        raise APIError(f"Enrollment {eid} not found", 404)
    return e


@bp.post("")
def create():
    data = validate_enrollment(get_json())
    if not db.session.get(Student, data["student_id"]):
        raise APIError(f"Student {data['student_id']} not found", 404)
    if not db.session.get(Course, data["course_id"]):
        raise APIError(f"Course {data['course_id']} not found", 404)
    e = Enrollment(**data)
    db.session.add(e)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise APIError("Student is already enrolled in this course", 409)
    return jsonify(e.to_dict()), 201


@bp.get("")
def list_():
    return jsonify(query_list(
        Enrollment, [], ["student_id", "course_id", "grade"],
        {"id", "student_id", "course_id", "grade", "enrolled_at"},
        Enrollment.to_dict))


@bp.get("/<int:eid>")
def get(eid):
    return jsonify(_get_or_404(eid).to_dict())


@bp.put("/<int:eid>")
@bp.patch("/<int:eid>")
def update(eid):
    """Only the grade is updatable; to move a student, delete and re-enroll."""
    e = _get_or_404(eid)
    for k, v in validate_enrollment(get_json(), partial=True).items():
        setattr(e, k, v)
    db.session.commit()
    return jsonify(e.to_dict())


@bp.delete("/<int:eid>")
def delete(eid):
    db.session.delete(_get_or_404(eid))
    db.session.commit()
    return "", 204
