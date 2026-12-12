"""Models: User, Quiz, Question, Option, Attempt (quiz result) and AttemptAnswer."""
from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

from . import config

db = SQLAlchemy()


def now():
    """Naive UTC timestamp (SQLite stores naive datetimes)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _iso(d):
    return d.isoformat() if d else None


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(30), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(12), nullable=False, default="participant")  # admin|participant
    created_at = db.Column(db.DateTime, default=now)

    def to_dict(self):
        return {"id": self.id, "username": self.username, "email": self.email,
                "role": self.role, "created_at": _iso(self.created_at)}


class Quiz(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.String(1000))
    duration_minutes = db.Column(db.Integer)            # None = untimed
    negative_marking = db.Column(db.Float, nullable=False, default=0.0)   # fraction of marks lost per wrong answer
    pass_percentage = db.Column(db.Float, nullable=False, default=config.DEFAULT_PASS_PERCENTAGE)
    certificate_threshold = db.Column(db.Float, nullable=False, default=config.DEFAULT_CERTIFICATE_THRESHOLD)
    questions_per_attempt = db.Column(db.Integer)       # None = all questions; else random subset
    is_published = db.Column(db.Boolean, nullable=False, default=False)
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=now)
    questions = db.relationship("Question", back_populates="quiz", cascade="all, delete-orphan",
                                order_by="Question.id")
    attempts = db.relationship("Attempt", back_populates="quiz")

    def to_dict(self):
        return {
            "id": self.id, "title": self.title, "description": self.description,
            "duration_minutes": self.duration_minutes, "negative_marking": self.negative_marking,
            "pass_percentage": self.pass_percentage,
            "certificate_threshold": self.certificate_threshold,
            "questions_per_attempt": self.questions_per_attempt,
            "is_published": self.is_published, "question_count": len(self.questions),
            "created_at": _iso(self.created_at),
        }


class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey("quiz.id"), nullable=False, index=True)
    text = db.Column(db.String(500), nullable=False)
    marks = db.Column(db.Integer, nullable=False, default=1)
    quiz = db.relationship("Quiz", back_populates="questions")
    options = db.relationship("Option", back_populates="question", cascade="all, delete-orphan",
                              order_by="Option.id")

    def to_dict(self, include_answers=False):
        opts = [{"id": o.id, "text": o.text, **({"is_correct": o.is_correct} if include_answers else {})}
                for o in self.options]
        return {"id": self.id, "quiz_id": self.quiz_id, "text": self.text,
                "marks": self.marks, "options": opts}


class Option(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey("question.id"), nullable=False, index=True)
    text = db.Column(db.String(300), nullable=False)
    is_correct = db.Column(db.Boolean, nullable=False, default=False)
    question = db.relationship("Question", back_populates="options")


class Attempt(db.Model):
    """One participant's try at a quiz; doubles as the stored result."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey("quiz.id"), nullable=False, index=True)
    status = db.Column(db.String(12), nullable=False, default="in_progress")  # in_progress|submitted|expired
    started_at = db.Column(db.DateTime, nullable=False, default=now)
    deadline = db.Column(db.DateTime)
    submitted_at = db.Column(db.DateTime)
    question_ids = db.Column(db.JSON, nullable=False, default=list)
    score = db.Column(db.Float, nullable=False, default=0.0)
    max_score = db.Column(db.Float, nullable=False, default=0.0)
    percentage = db.Column(db.Float, nullable=False, default=0.0)
    correct_count = db.Column(db.Integer, nullable=False, default=0)
    wrong_count = db.Column(db.Integer, nullable=False, default=0)
    unanswered_count = db.Column(db.Integer, nullable=False, default=0)
    passed = db.Column(db.Boolean, nullable=False, default=False)
    certificate_eligible = db.Column(db.Boolean, nullable=False, default=False)
    user = db.relationship("User")
    quiz = db.relationship("Quiz", back_populates="attempts")
    answers = db.relationship("AttemptAnswer", back_populates="attempt", cascade="all, delete-orphan")

    @property
    def time_taken_seconds(self):
        if self.submitted_at:
            return int((self.submitted_at - self.started_at).total_seconds())

    def to_dict(self):
        return {
            "id": self.id, "user_id": self.user_id, "quiz_id": self.quiz_id,
            "quiz_title": self.quiz.title, "status": self.status,
            "started_at": _iso(self.started_at), "deadline": _iso(self.deadline),
            "submitted_at": _iso(self.submitted_at),
            "time_taken_seconds": self.time_taken_seconds,
            "score": self.score, "max_score": self.max_score, "percentage": self.percentage,
            "correct": self.correct_count, "wrong": self.wrong_count,
            "unanswered": self.unanswered_count, "passed": self.passed,
            "certificate_eligible": self.certificate_eligible,
        }


class AttemptAnswer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey("attempt.id"), nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("question.id"), nullable=False)
    option_id = db.Column(db.Integer, db.ForeignKey("option.id"))       # None = unanswered
    is_correct = db.Column(db.Boolean)                                  # None = unanswered
    attempt = db.relationship("Attempt", back_populates="answers")
