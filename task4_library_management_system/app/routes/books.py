from flask import Blueprint, jsonify

from .. import APIError
from ..models import Author, Book, Loan, db
from ..utils import commit_or_conflict, get_json, get_or_404, query_list
from ..validators import validate_book

bp = Blueprint("books", __name__, url_prefix="/books")
DUP = "A book with this ISBN already exists"


def _check_author(author_id):
    if not db.session.get(Author, author_id):
        raise APIError(f"Author {author_id} not found", 404)


@bp.post("")
def create():
    data = validate_book(get_json())
    _check_author(data["author_id"])
    data.setdefault("total_copies", 1)
    b = Book(**data, available_copies=data["total_copies"])
    db.session.add(b)
    commit_or_conflict(DUP)
    return jsonify(b.to_dict()), 201


@bp.get("")
def list_():
    from flask import request
    base = Book.query
    avail = request.args.get("available")
    if avail is not None:
        if avail.lower() not in ("true", "false"):
            raise APIError("'available' must be true or false", 400)
        base = base.filter(Book.available_copies > 0 if avail.lower() == "true"
                           else Book.available_copies == 0)
    return jsonify(query_list(
        Book, ["title", "isbn"], ["author_id", "genre"],
        {"id", "title", "isbn", "genre", "total_copies", "available_copies"},
        Book.to_dict, base_query=base))


@bp.get("/<int:bid>")
def get(bid):
    return jsonify(get_or_404(Book, bid, "Book").to_dict())


@bp.put("/<int:bid>")
@bp.patch("/<int:bid>")
def update(bid):
    b = get_or_404(Book, bid, "Book")
    data = validate_book(get_json(), partial=True)
    if "author_id" in data:
        _check_author(data["author_id"])
    if "total_copies" in data:
        issued = b.total_copies - b.available_copies
        if data["total_copies"] < issued:
            raise APIError(f"{issued} copies are currently issued; total_copies cannot be lower", 409)
        b.available_copies = data["total_copies"] - issued
    for k, v in data.items():
        setattr(b, k, v)
    commit_or_conflict(DUP)
    return jsonify(b.to_dict())


@bp.delete("/<int:bid>")
def delete(bid):
    b = get_or_404(Book, bid, "Book")
    if b.total_copies != b.available_copies:
        raise APIError("Cannot delete a book that is currently issued", 409)
    db.session.delete(b)
    db.session.commit()
    return "", 204


@bp.get("/<int:bid>/history")
def history(bid):
    get_or_404(Book, bid, "Book")
    loans = Loan.query.filter_by(book_id=bid).order_by(Loan.issued_at.desc()).all()
    return jsonify([l.to_dict() for l in loans])
