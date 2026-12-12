"""Models: Author, Book, Member and Loan (an issued book)."""
from datetime import datetime, timedelta, timezone

from flask_sqlalchemy import SQLAlchemy

from . import config

db = SQLAlchemy()


def now():
    """Naive UTC timestamp (SQLite stores naive datetimes)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _iso(d):
    return d.isoformat() if d else None


class Author(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    bio = db.Column(db.String(500))
    books = db.relationship("Book", back_populates="author")

    def to_dict(self):
        return {"id": self.id, "name": self.name, "bio": self.bio}


class Book(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    isbn = db.Column(db.String(20), unique=True, nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey("author.id"), nullable=False)
    genre = db.Column(db.String(60))
    total_copies = db.Column(db.Integer, nullable=False, default=1)
    available_copies = db.Column(db.Integer, nullable=False, default=1)
    author = db.relationship("Author", back_populates="books")
    loans = db.relationship("Loan", back_populates="book", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id, "isbn": self.isbn, "title": self.title,
            "author_id": self.author_id, "author": self.author.name,
            "genre": self.genre, "total_copies": self.total_copies,
            "available_copies": self.available_copies,
            "is_available": self.available_copies > 0,
        }


class Member(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(20))
    active = db.Column(db.Boolean, nullable=False, default=True)
    joined_at = db.Column(db.DateTime, default=now)
    loans = db.relationship("Loan", back_populates="member", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id, "name": self.name, "email": self.email,
            "phone": self.phone, "active": self.active, "joined_at": _iso(self.joined_at),
        }


class Loan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey("book.id"), nullable=False, index=True)
    member_id = db.Column(db.Integer, db.ForeignKey("member.id"), nullable=False, index=True)
    issued_at = db.Column(db.DateTime, nullable=False, default=now)
    due_date = db.Column(db.DateTime, nullable=False)
    returned_at = db.Column(db.DateTime, nullable=True)
    book = db.relationship("Book", back_populates="loans")
    member = db.relationship("Member", back_populates="loans")

    @staticmethod
    def default_due(issued):
        return issued + timedelta(days=config.LOAN_PERIOD_DAYS)

    @property
    def is_active(self):
        return self.returned_at is None

    @property
    def days_overdue(self):
        """Whole days past the due date (measured to return time, or now if still out)."""
        end = self.returned_at or now()
        return max(0, (end - self.due_date).days)

    @property
    def late_fee(self):
        return round(self.days_overdue * config.LATE_FEE_PER_DAY, 2)

    @property
    def status(self):
        if not self.is_active:
            return "returned"
        return "overdue" if self.days_overdue > 0 else "active"

    def to_dict(self):
        return {
            "id": self.id, "book_id": self.book_id, "member_id": self.member_id,
            "book_title": self.book.title, "member_name": self.member.name,
            "issued_at": _iso(self.issued_at), "due_date": _iso(self.due_date),
            "returned_at": _iso(self.returned_at), "status": self.status,
            "days_overdue": self.days_overdue, "late_fee": self.late_fee,
        }
