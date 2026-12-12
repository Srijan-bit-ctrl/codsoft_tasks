from flask import Blueprint, jsonify

from .. import APIError
from ..models import Author, db
from ..utils import commit_or_conflict, get_json, get_or_404, query_list
from ..validators import validate_author

bp = Blueprint("authors", __name__, url_prefix="/authors")


@bp.post("")
def create():
    a = Author(**validate_author(get_json()))
    db.session.add(a)
    commit_or_conflict("An author with this name already exists")
    return jsonify(a.to_dict()), 201


@bp.get("")
def list_():
    return jsonify(query_list(Author, ["name"], [], {"id", "name"}, Author.to_dict))


@bp.get("/<int:aid>")
def get(aid):
    return jsonify(get_or_404(Author, aid, "Author").to_dict())


@bp.put("/<int:aid>")
@bp.patch("/<int:aid>")
def update(aid):
    a = get_or_404(Author, aid, "Author")
    for k, v in validate_author(get_json(), partial=True).items():
        setattr(a, k, v)
    commit_or_conflict("An author with this name already exists")
    return jsonify(a.to_dict())


@bp.delete("/<int:aid>")
def delete(aid):
    a = get_or_404(Author, aid, "Author")
    if a.books:
        raise APIError("Cannot delete an author who still has books", 409)
    db.session.delete(a)
    db.session.commit()
    return "", 204


@bp.get("/<int:aid>/books")
def author_books(aid):
    a = get_or_404(Author, aid, "Author")
    return jsonify([b.to_dict() for b in a.books])
