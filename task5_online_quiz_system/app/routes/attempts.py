"""Taking quizzes: start, submit answers, view results and certificates."""
from flask import Blueprint, g, jsonify, request

from .. import APIError
from ..models import Attempt, Question, Quiz, db, now
from ..scoring import deadline_for, grade, is_timed_out, pick_questions, refresh_status, review
from ..security import auth_required
from ..utils import get_json, get_or_404, query_list
from ..validators import validate_submission

bp = Blueprint("attempts", __name__)


def _own_or_admin(attempt_id):
    attempt = get_or_404(Attempt, attempt_id, "Attempt")
    if g.user.role != "admin" and attempt.user_id != g.user.id:
        raise APIError(f"Attempt {attempt_id} not found", 404)
    return refresh_status(attempt)


@bp.post("/quizzes/<int:qid>/start")
@auth_required("participant")
def start(qid):
    quiz = get_or_404(Quiz, qid, "Quiz")
    if not quiz.is_published:
        raise APIError(f"Quiz {qid} not found", 404)
    for a in Attempt.query.filter_by(user_id=g.user.id, quiz_id=qid, status="in_progress").all():
        refresh_status(a)
        if a.status == "in_progress":
            raise APIError("You already have an attempt in progress for this quiz", 409,
                           {"attempt_id": a.id})
    started = now()
    attempt = Attempt(user=g.user, quiz=quiz, started_at=started,
                      deadline=deadline_for(quiz, started), question_ids=pick_questions(quiz))
    db.session.add(attempt)
    db.session.commit()
    questions = [db.session.get(Question, i).to_dict() for i in attempt.question_ids]  # no answers
    return jsonify({**attempt.to_dict(), "questions": questions}), 201


@bp.post("/attempts/<int:aid>/submit")
@auth_required("participant")
def submit(aid):
    attempt = _own_or_admin(aid)
    if attempt.status == "expired":
        raise APIError("Time limit exceeded; this attempt has expired", 409, attempt.to_dict())
    if attempt.status == "submitted":
        raise APIError("This attempt was already submitted", 409)

    answers = validate_submission(get_json())
    valid_q = set(attempt.question_ids)
    errors = {}
    for qid, oid in answers.items():
        if qid not in valid_q:
            errors[f"question {qid}"] = "is not part of this attempt"
        elif oid is not None:
            q = db.session.get(Question, qid)
            if oid not in {o.id for o in q.options}:
                errors[f"question {qid}"] = f"option {oid} does not belong to this question"
    if errors:
        raise APIError("Validation failed", 422, errors)

    grade(attempt, answers)
    db.session.commit()
    return jsonify({**attempt.to_dict(), "review": review(attempt)})


@bp.get("/attempts/<int:aid>")
@auth_required()
def get_attempt(aid):
    attempt = _own_or_admin(aid)
    body = attempt.to_dict()
    if attempt.status != "in_progress":     # never reveal answers while the quiz is running
        body["review"] = review(attempt)
    return jsonify(body)


@bp.get("/attempts")
@auth_required()
def list_attempts():
    """Result history. Participants see their own; admins see all (filter with user_id)."""
    base = Attempt.query
    if g.user.role != "admin":
        base = base.filter_by(user_id=g.user.id)
    for a in base.filter_by(status="in_progress").all():
        refresh_status(a)
    status = request.args.get("status")
    if status and status not in ("in_progress", "submitted", "expired"):
        raise APIError("'status' must be in_progress, submitted or expired", 400)
    filters = ["quiz_id", "status"] + (["user_id"] if g.user.role == "admin" else [])
    return jsonify(query_list(
        Attempt, [], filters,
        {"id", "started_at", "submitted_at", "score", "percentage"}, Attempt.to_dict, base_query=base))


@bp.get("/attempts/<int:aid>/certificate")
@auth_required()
def certificate(aid):
    attempt = _own_or_admin(aid)
    if attempt.status != "submitted" or not attempt.certificate_eligible:
        raise APIError(
            f"Not eligible: a score of at least {attempt.quiz.certificate_threshold}% "
            "on a submitted attempt is required", 403)
    return jsonify({
        "certificate_id": f"CERT-{attempt.quiz_id}-{attempt.id}-{attempt.user_id}",
        "awarded_to": attempt.user.username, "quiz": attempt.quiz.title,
        "score": attempt.score, "max_score": attempt.max_score,
        "percentage": attempt.percentage, "issued_at": attempt.submitted_at.isoformat(),
    })
