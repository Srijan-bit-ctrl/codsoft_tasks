"""Quiz business logic: question selection, timer handling and automatic scoring."""
import random
from datetime import timedelta

from flask import current_app

from .models import Attempt, AttemptAnswer, Question, db, now


def pick_questions(quiz):
    """Random question generation: shuffle, and take a random subset if configured."""
    ids = [q.id for q in quiz.questions]
    random.shuffle(ids)
    if quiz.questions_per_attempt:
        ids = ids[:quiz.questions_per_attempt]
    return ids


def deadline_for(quiz, started):
    return started + timedelta(minutes=quiz.duration_minutes) if quiz.duration_minutes else None


def is_timed_out(attempt):
    if not attempt.deadline:
        return False
    return now() > attempt.deadline + timedelta(seconds=current_app.config["GRACE_SECONDS"])


def refresh_status(attempt):
    """Lazily mark an unfinished attempt as expired once its timer has run out."""
    if attempt.status == "in_progress" and is_timed_out(attempt):
        attempt.status = "expired"
        attempt.submitted_at = attempt.deadline
        attempt.max_score = _max_score(attempt)
        db.session.commit()
    return attempt


def _max_score(attempt):
    return float(sum(q.marks for q in Question.query.filter(Question.id.in_(attempt.question_ids))))


def grade(attempt, answers):
    """Score an attempt. `answers` maps question_id -> option_id (or None).

    +marks for a correct answer, -(marks * negative_marking) for a wrong one,
    0 for unanswered. The final score never drops below zero.
    """
    quiz = attempt.quiz
    questions = Question.query.filter(Question.id.in_(attempt.question_ids)).all()
    correct = wrong = unanswered = 0
    score = max_score = 0.0
    for q in questions:
        max_score += q.marks
        chosen = next((o for o in q.options if o.id == answers.get(q.id)), None)
        if chosen is None:
            unanswered += 1
            result = None
        elif chosen.is_correct:
            correct += 1
            score += q.marks
            result = True
        else:
            wrong += 1
            score -= q.marks * quiz.negative_marking
            result = False
        db.session.add(AttemptAnswer(attempt=attempt, question_id=q.id,
                                     option_id=chosen.id if chosen else None, is_correct=result))
    score = round(max(0.0, score), 2)
    pct = round(score / max_score * 100, 2) if max_score else 0.0
    attempt.score, attempt.max_score, attempt.percentage = score, max_score, pct
    attempt.correct_count, attempt.wrong_count, attempt.unanswered_count = correct, wrong, unanswered
    attempt.passed = pct >= quiz.pass_percentage
    attempt.certificate_eligible = pct >= quiz.certificate_threshold
    attempt.status = "submitted"
    attempt.submitted_at = now()
    return attempt


def review(attempt):
    """Per-question breakdown with the correct answers (only for finished attempts)."""
    by_q = {a.question_id: a for a in attempt.answers}
    out = []
    for qid in attempt.question_ids:
        q = db.session.get(Question, qid)
        a = by_q.get(qid)
        out.append({
            **q.to_dict(include_answers=True),
            "selected_option_id": a.option_id if a else None,
            "is_correct": a.is_correct if a else None,
        })
    return out
