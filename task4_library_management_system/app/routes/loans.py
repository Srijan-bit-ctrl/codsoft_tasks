"""Issue and return books, with borrowing-rule validation."""
from flask import Blueprint, jsonify, request

from .. import APIError, config
from ..models import Book, Loan, Member, db, now
from ..utils import get_json, get_or_404, query_list
from ..validators import validate_issue

bp = Blueprint("loans", __name__, url_prefix="/loans")


@bp.post("")
def issue():
    data = validate_issue(get_json())
    book = get_or_404(Book, data["book_id"], "Book")
    member = get_or_404(Member, data["member_id"], "Member")

    if not member.active:
        raise APIError("Member account is inactive", 403)

    active = [l for l in member.loans if l.is_active]
    if any(l.book_id == book.id for l in active):
        raise APIError("Member already has this book issued (duplicate issue)", 409)
    if len(active) >= config.MAX_ACTIVE_LOANS:
        raise APIError(f"Member has reached the limit of {config.MAX_ACTIVE_LOANS} active loans", 409)
    if book.available_copies < 1:
        raise APIError("No copies of this book are currently available", 409)

    issued = now()
    loan = Loan(book=book, member=member, issued_at=issued, due_date=Loan.default_due(issued))
    book.available_copies -= 1
    db.session.add(loan)
    db.session.commit()
    return jsonify(loan.to_dict()), 201


@bp.post("/<int:lid>/return")
def return_book(lid):
    loan = get_or_404(Loan, lid, "Loan")
    if not loan.is_active:
        raise APIError("This book has already been returned", 409)
    loan.returned_at = now()
    loan.book.available_copies += 1
    db.session.commit()
    return jsonify(loan.to_dict())


@bp.get("/<int:lid>")
def get(lid):
    return jsonify(get_or_404(Loan, lid, "Loan").to_dict())


@bp.get("")
def list_():
    base = Loan.query
    status = request.args.get("status")
    if status:
        if status == "active":      # still out (includes overdue)
            base = base.filter(Loan.returned_at.is_(None))
        elif status == "returned":
            base = base.filter(Loan.returned_at.isnot(None))
        elif status == "overdue":
            base = base.filter(Loan.returned_at.is_(None), Loan.due_date < now())
        else:
            raise APIError("'status' must be active, returned or overdue", 400)
    return jsonify(query_list(
        Loan, [], ["book_id", "member_id"],
        {"id", "issued_at", "due_date", "returned_at"}, Loan.to_dict, base_query=base))
