"""Reusable helpers: JSON parsing, search/filter/sort and pagination."""
from flask import request
from sqlalchemy import or_

from . import APIError


def get_json():
    data = request.get_json(silent=True)
    if data is None:
        raise APIError("Request body must be valid JSON", 400)
    return data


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


def query_list(model, search_fields, filter_fields, sort_fields, serialize):
    """Apply ?q=, exact-match filters, ?sort=/?order= and ?page=/?per_page=."""
    query = model.query

    q = request.args.get("q", "").strip()
    if q:
        query = query.filter(or_(*[getattr(model, f).ilike(f"%{q}%") for f in search_fields]))

    for f in filter_fields:
        val = request.args.get(f)
        if val is not None:
            query = query.filter(getattr(model, f) == val)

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
            "page": p.page, "per_page": p.per_page,
            "total": p.total, "pages": p.pages,
            "has_next": p.has_next, "has_prev": p.has_prev,
        },
    }
