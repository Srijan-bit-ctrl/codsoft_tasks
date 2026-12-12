"""Reusable helpers shared by all route modules."""
from flask import request
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from . import APIError
from .models import db


def get_json():
    data = request.get_json(silent=True)
    if data is None:
        raise APIError("Request body must be valid JSON", 400)
    return data


def get_or_404(model, pk, label):
    obj = db.session.get(model, pk)
    if not obj:
        raise APIError(f"{label} {pk} not found", 404)
    return obj


def commit_or_conflict(message):
    """Commit; turn a uniqueness violation into a 409 with a friendly message."""
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise APIError(message, 409)


def _int_arg(name, default, lo, hi):
    raw = request.args.get(name)
    if raw is None:
        return default
    try:
        v = int(raw)
    except ValueError:
        raise APIError(f"'{name}' must be an integer", 400)
    if not lo <= v <= hi:
        raise APIError(f"'{name}' must be between {lo} and {hi}", 400)
    return v


def _bool_arg(raw):
    if raw.lower() in ("true", "1", "yes"):
        return True
    if raw.lower() in ("false", "0", "no"):
        return False
    raise APIError("Boolean filters must be true or false", 400)


def query_list(model, search_fields, filter_fields, sort_fields, serialize,
               base_query=None, bool_fields=()):
    """Apply ?q= search, exact filters, ?sort=/?order= and ?page=/?per_page=."""
    query = base_query if base_query is not None else model.query

    q = request.args.get("q", "").strip()
    if q and search_fields:
        query = query.filter(or_(*[getattr(model, f).ilike(f"%{q}%") for f in search_fields]))

    for f in filter_fields:
        val = request.args.get(f)
        if val is not None:
            query = query.filter(getattr(model, f) == (_bool_arg(val) if f in bool_fields else val))

    sort = request.args.get("sort", "id")
    if sort not in sort_fields:
        raise APIError(f"Cannot sort by '{sort}'. Allowed: {sorted(sort_fields)}", 400)
    order = request.args.get("order", "asc").lower()
    if order not in ("asc", "desc"):
        raise APIError("'order' must be 'asc' or 'desc'", 400)
    col = getattr(model, sort)
    query = query.order_by(col.desc() if order == "desc" else col.asc())

    page = _int_arg("page", 1, 1, 10**6)
    per_page = _int_arg("per_page", 10, 1, 100)
    p = query.paginate(page=page, per_page=per_page, error_out=False)
    return {
        "items": [serialize(i) for i in p.items],
        "pagination": {
            "page": p.page, "per_page": p.per_page, "total": p.total,
            "pages": p.pages, "has_next": p.has_next, "has_prev": p.has_prev,
        },
    }
