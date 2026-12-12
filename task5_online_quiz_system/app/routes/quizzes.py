"""Quiz and question management (admin) plus quiz browsing (everyone)."""
from flask import Blueprint, g, jsonify

from .. import APIError
from ..models import Attempt, Option, Question, Quiz, db
from ..security import auth_required
from ..utils import get_json, get_or_404, query_list
from ..validators import validate_question, validate_quiz

bp = Blueprint("quizzes", __name__)


def _visible_quiz(qid):
    """Participants only see published quizzes; unpublished ones look like 404."""
    quiz = get_or_404(Quiz, qid, "Quiz")
    if g.user.role != "admin" and not quiz.is_published:
        raise APIError(f"Quiz {qid} not found", 404)
    return quiz


def _guard_no_attempts(quiz):
    if Attempt.query.filter_by(quiz_id=quiz.id).count():
        raise APIError("This quiz already has attempts; its questions can no longer be changed", 409)


# ---------- quizzes ----------
@bp.post("/quizzes")
@auth_required("admin")
def create_quiz():
    quiz = Quiz(**validate_quiz(get_json()), created_by=g.user.id)
    db.session.add(quiz)
    db.session.commit()
    return jsonify(quiz.to_dict()), 201


@bp.get("/quizzes")
@auth_required()
def list_quizzes():
    base = Quiz.query if g.user.role == "admin" else Quiz.query.filter_by(is_published=True)
    return jsonify(query_list(
        Quiz, ["title", "description"], ["is_published"] if g.user.role == "admin" else [],
        {"id", "title", "created_at", "duration_minutes"}, Quiz.to_dict,
        base_query=base, bool_fields=("is_published",)))


@bp.get("/quizzes/<int:qid>")
@auth_required()
def get_quiz(qid):
    return jsonify(_visible_quiz(qid).to_dict())


@bp.route("/quizzes/<int:qid>", methods=["PUT", "PATCH"])
@auth_required("admin")
def update_quiz(qid):
    quiz = get_or_404(Quiz, qid, "Quiz")
    for k, v in validate_quiz(get_json(), partial=True).items():
        setattr(quiz, k, v)
    db.session.commit()
    return jsonify(quiz.to_dict())


@bp.delete("/quizzes/<int:qid>")
@auth_required("admin")
def delete_quiz(qid):
    quiz = get_or_404(Quiz, qid, "Quiz")
    _guard_no_attempts(quiz)
    db.session.delete(quiz)
    db.session.commit()
    return "", 204


@bp.post("/quizzes/<int:qid>/publish")
@auth_required("admin")
def publish(qid):
    quiz = get_or_404(Quiz, qid, "Quiz")
    if not quiz.questions:
        raise APIError("Add at least one question before publishing", 409)
    quiz.is_published = True
    db.session.commit()
    return jsonify(quiz.to_dict())


@bp.post("/quizzes/<int:qid>/unpublish")
@auth_required("admin")
def unpublish(qid):
    quiz = get_or_404(Quiz, qid, "Quiz")
    quiz.is_published = False
    db.session.commit()
    return jsonify(quiz.to_dict())


# ---------- questions ----------
def _set_options(question, options):
    question.options = [Option(text=o["text"], is_correct=o["is_correct"]) for o in options]


@bp.post("/quizzes/<int:qid>/questions")
@auth_required("admin")
def add_question(qid):
    quiz = get_or_404(Quiz, qid, "Quiz")
    _guard_no_attempts(quiz)
    data = validate_question(get_json())
    q = Question(quiz=quiz, text=data["text"], marks=data.get("marks", 1))
    _set_options(q, data["options"])
    db.session.add(q)
    db.session.commit()
    return jsonify(q.to_dict(include_answers=True)), 201


@bp.get("/quizzes/<int:qid>/questions")
@auth_required("admin")
def list_questions(qid):
    quiz = get_or_404(Quiz, qid, "Quiz")
    return jsonify([q.to_dict(include_answers=True) for q in quiz.questions])


@bp.get("/questions/<int:question_id>")
@auth_required("admin")
def get_question(question_id):
    return jsonify(get_or_404(Question, question_id, "Question").to_dict(include_answers=True))


@bp.route("/questions/<int:question_id>", methods=["PUT", "PATCH"])
@auth_required("admin")
def update_question(question_id):
    q = get_or_404(Question, question_id, "Question")
    _guard_no_attempts(q.quiz)
    data = validate_question(get_json(), partial=True)
    if "text" in data:
        q.text = data["text"]
    if "marks" in data:
        q.marks = data["marks"]
    if "options" in data:
        _set_options(q, data["options"])
    db.session.commit()
    return jsonify(q.to_dict(include_answers=True))


@bp.delete("/questions/<int:question_id>")
@auth_required("admin")
def delete_question(question_id):
    q = get_or_404(Question, question_id, "Question")
    _guard_no_attempts(q.quiz)
    if q.quiz.is_published and len(q.quiz.questions) == 1:
        raise APIError("Unpublish the quiz before deleting its last question", 409)
    db.session.delete(q)
    db.session.commit()
    return "", 204
