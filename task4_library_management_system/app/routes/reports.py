"""Bonus: overdue days, late fees and library reports."""
from flask import Blueprint, jsonify
from sqlalchemy import func

from .. import config
from ..models import Book, Loan, Member, db, now

bp = Blueprint("reports", __name__, url_prefix="/reports")


@bp.get("/overdue")
def overdue():
    loans = Loan.query.filter(Loan.returned_at.is_(None), Loan.due_date < now()).all()
    loans.sort(key=lambda l: l.days_overdue, reverse=True)
    return jsonify({
        "count": len(loans),
        "total_late_fees": round(sum(l.late_fee for l in loans), 2),
        "loans": [l.to_dict() for l in loans],
    })


@bp.get("/popular-books")
def popular():
    rows = (db.session.query(Book, func.count(Loan.id).label("n"))
            .join(Loan).group_by(Book.id).order_by(func.count(Loan.id).desc()).limit(10).all())
    return jsonify([{**b.to_dict(), "times_borrowed": n} for b, n in rows])


@bp.get("/summary")
def summary():
    all_loans = Loan.query.all()
    active = [l for l in all_loans if l.is_active]
    overdue_ = [l for l in active if l.days_overdue > 0]
    return jsonify({
        "generated_at": now().isoformat(),
        "rules": {
            "loan_period_days": config.LOAN_PERIOD_DAYS,
            "late_fee_per_day": config.LATE_FEE_PER_DAY,
            "max_active_loans": config.MAX_ACTIVE_LOANS,
        },
        "books": {
            "titles": Book.query.count(),
            "total_copies": db.session.query(func.coalesce(func.sum(Book.total_copies), 0)).scalar(),
            "available_copies": db.session.query(func.coalesce(func.sum(Book.available_copies), 0)).scalar(),
        },
        "members": {
            "total": Member.query.count(),
            "active": Member.query.filter_by(active=True).count(),
        },
        "loans": {
            "total_issued": len(all_loans),
            "currently_issued": len(active),
            "overdue": len(overdue_),
            "pending_late_fees": round(sum(l.late_fee for l in overdue_), 2),
            "collected_late_fees": round(sum(l.late_fee for l in all_loans if not l.is_active), 2),
        },
    })
