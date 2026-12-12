"""Input validation. Validators return cleaned data or raise APIError(422)."""
import re

from . import APIError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ISBN_RE = re.compile(r"^[0-9][0-9-]{8,18}[0-9Xx]$")
PHONE_RE = re.compile(r"^\+?[0-9 \-]{7,15}$")


def _obj(data):
    if not isinstance(data, dict):
        raise APIError("Request body must be a JSON object", 400)


def _str(data, key, errors, max_len, required):
    v = data.get(key)
    if v is None:
        if required:
            errors[key] = "is required"
        return None
    if not isinstance(v, str) or not v.strip():
        errors[key] = "must be a non-empty string"
    elif len(v.strip()) > max_len:
        errors[key] = f"must be at most {max_len} characters"
    else:
        return v.strip()


def _int(data, key, errors, lo, hi, required):
    v = data.get(key)
    if v is None:
        if required:
            errors[key] = "is required"
        return None
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        errors[key] = f"must be an integer between {lo} and {hi}"
    else:
        return v


def _finish(out, errors):
    if errors:
        raise APIError("Validation failed", 422, errors)
    return {k: v for k, v in out.items() if v is not None}


def validate_author(data, partial=False):
    _obj(data)
    e, req = {}, not partial
    return _finish({
        "name": _str(data, "name", e, 100, req),
        "bio": _str(data, "bio", e, 500, False),
    }, e)


def validate_book(data, partial=False):
    _obj(data)
    e, req = {}, not partial
    out = {
        "isbn": _str(data, "isbn", e, 20, req),
        "title": _str(data, "title", e, 200, req),
        "author_id": _int(data, "author_id", e, 1, 10**9, req),
        "genre": _str(data, "genre", e, 60, False),
        "total_copies": _int(data, "total_copies", e, 1, 1000, False),
    }
    if out["isbn"] and not ISBN_RE.match(out["isbn"]):
        e["isbn"] = "must look like an ISBN (digits/hyphens, 10-20 chars)"
    return _finish(out, e)


def validate_member(data, partial=False):
    _obj(data)
    e, req = {}, not partial
    out = {
        "name": _str(data, "name", e, 100, req),
        "email": _str(data, "email", e, 120, req),
        "phone": _str(data, "phone", e, 20, False),
    }
    if out["email"]:
        if EMAIL_RE.match(out["email"]):
            out["email"] = out["email"].lower()
        else:
            e["email"] = "must be a valid email address"
    if out["phone"] and not PHONE_RE.match(out["phone"]):
        e["phone"] = "must be a valid phone number"
    if "active" in data:
        if isinstance(data["active"], bool):
            out["active"] = data["active"]
        else:
            e["active"] = "must be true or false"
    return _finish(out, e)


def validate_issue(data):
    _obj(data)
    e = {}
    out = {
        "book_id": _int(data, "book_id", e, 1, 10**9, True),
        "member_id": _int(data, "member_id", e, 1, 10**9, True),
    }
    return _finish(out, e)
