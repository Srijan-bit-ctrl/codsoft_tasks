"""Relational models: Student, Course, Enrollment (many-to-many via Enrollment)."""
from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def _now():
    return datetime.now(timezone.utc)


class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    age = db.Column(db.Integer, nullable=False)
    department = db.Column(db.String(80), nullable=False)
    created_at = db.Column(db.DateTime, default=_now)
    enrollments = db.relationship(
        "Enrollment", back_populates="student", cascade="all, delete-orphan"
    )

    def to_dict(self):
        return {
            "id": self.id, "name": self.name, "email": self.email,
            "age": self.age, "department": self.department,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    title = db.Column(db.String(150), nullable=False)
    credits = db.Column(db.Integer, nullable=False)
    instructor = db.Column(db.String(100), nullable=False)
    enrollments = db.relationship(
        "Enrollment", back_populates="course", cascade="all, delete-orphan"
    )

    def to_dict(self):
        return {
            "id": self.id, "code": self.code, "title": self.title,
            "credits": self.credits, "instructor": self.instructor,
        }


class Enrollment(db.Model):
    __table_args__ = (
        db.UniqueConstraint("student_id", "course_id", name="uq_student_course"),
    )
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("student.id"), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    grade = db.Column(db.String(2), nullable=True)
    enrolled_at = db.Column(db.DateTime, default=_now)
    student = db.relationship("Student", back_populates="enrollments")
    course = db.relationship("Course", back_populates="enrollments")

    def to_dict(self):
        return {
            "id": self.id, "student_id": self.student_id,
            "course_id": self.course_id, "grade": self.grade,
            "enrolled_at": self.enrolled_at.isoformat() if self.enrolled_at else None,
        }
