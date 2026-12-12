"""Leaderboards and performance statistics."""
from collections import defaultdict

from flask import Blueprint, jsonify

from .. import APIError
from ..models import Attempt, AttemptAnswer, Question, Quiz, db
from ..security import auth_required
from ..utils import get_or_404, int_arg

bp = Blueprint("analytics", __name__)


def _best_per_user(attempts):
    """Keep each user's best attempt: highest percentage, then fastest."""
    best = {}
    for a in attempts:
        key = (-a.percentage, a.time_taken_seconds or 0)
        if a.user_id not in best or key < best[a.user_id][0]:
            best[a.user_id] = (key, a)
    return [a for _, a in sorted(best.values(), key=lambda t: t[0])]


@bp.get("/quizzes/<int:qid>/leaderboard")
@auth_required()
def quiz_leaderboard(qid):
    quiz = get_or_404(Quiz, qid, "Quiz")
    limit = int_arg("limit", 10, 1, 100)
    done = Attempt.query.filter_by(quiz_id=qid, status="submitted").all()
    board = [{"rank": i, "username": a.user.username, "score": a.score, "max_score": a.max_score,
              "percentage": a.percentage, "time_taken_seconds": a.time_taken_seconds,
              "attempt_id": a.id}
             for i, a in enumerate(_best_per_user(done)[:limit], start=1)]
    return jsonify({"quiz_id": qid, "quiz_title": quiz.title, "leaderboard": board})


@bp.get("/leaderboard")
@auth_required()
def global_leaderboard():
    """Overall ranking: average of each user's best percentage per quiz."""
    limit = int_arg("limit", 10, 1, 100)
    per_user = defaultdict(list)
    for quiz_id in {a.quiz_id for a in Attempt.query.filter_by(status="submitted").all()}:
        for a in _best_per_user(Attempt.query.filter_by(quiz_id=quiz_id, status="submitted").all()):
            per_user[a.user.username].append(a.percentage)
    rows = sorted(({"username": u, "quizzes_taken": len(p), "average_percentage": round(sum(p) / len(p), 2)}
                   for u, p in per_user.items()),
                  key=lambda r: (-r["average_percentage"], -r["quizzes_taken"]))[:limit]
    return jsonify({"leaderboard": [{"rank": i, **r} for i, r in enumerate(rows, start=1)]})


@bp.get("/quizzes/<int:qid>/stats")
@auth_required("admin")
def quiz_stats(qid):
    quiz = get_or_404(Quiz, qid, "Quiz")
    attempts = Attempt.query.filter_by(quiz_id=qid).all()
    done = [a for a in attempts if a.status == "submitted"]
    pcts = [a.percentage for a in done]

    totals = defaultdict(lambda: [0, 0])          # question_id -> [answered, correct]
    rows = (db.session.query(AttemptAnswer.question_id, AttemptAnswer.is_correct)
            .join(Attempt).filter(Attempt.quiz_id == qid, Attempt.status == "submitted").all())
    for question_id, is_correct in rows:
        if is_correct is not None:
            totals[question_id][0] += 1
            totals[question_id][1] += int(is_correct)
    accuracy = [{"question_id": q.id, "text": q.text, "answered": totals[q.id][0],
                 "correct": totals[q.id][1],
                 "accuracy_percentage": round(totals[q.id][1] / totals[q.id][0] * 100, 2)
                 if totals[q.id][0] else None}
                for q in quiz.questions]
    return jsonify({
        "quiz_id": qid, "title": quiz.title,
        "submitted_attempts": len(done),
        "expired_attempts": sum(a.status == "expired" for a in attempts),
        "unique_participants": len({a.user_id for a in done}),
        "average_percentage": round(sum(pcts) / len(pcts), 2) if pcts else 0.0,
        "highest_percentage": max(pcts, default=0.0),
        "lowest_percentage": min(pcts, default=0.0),
        "pass_rate": round(sum(a.passed for a in done) / len(done) * 100, 2) if done else 0.0,
        "certificates_eligible": sum(a.certificate_eligible for a in done),
        "question_accuracy": accuracy,
    })
