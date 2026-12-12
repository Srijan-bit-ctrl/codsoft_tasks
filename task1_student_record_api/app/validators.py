"""Input validation. Each validator returns cleaned data or raises APIError(422)."""
import re

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
VALID_GRADES = {"A", "B", "C", "D", "E", "F", "S", "X"}


def _fail(errors):
    from . import APIError
    raise APIError("Validation failed", 422, errors)


def _require_json(data):
    from . import APIError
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


def validate_student(data, partial=False):
    _require_json(data)
    e, req = {}, not partial
    out = {
        "name": _str(data, "name", e, 100, req),
        "email": _str(data, "email", e, 120, req),
        "age": _int(data, "age", e, 15, 100, req),
        "department": _str(data, "department", e, 80, req),
    }
    if out["email"] and not EMAIL_RE.match(out["email"]):
        e["email"] = "must be a valid email address"
    if out["email"]:
        out["email"] = out["email"].lower()
    if e:
        _fail(e)
    return {k: v for k, v in out.items() if v is not None}


def validate_course(data, partial=False):
    _require_json(data)
    e, req = {}, not partial
    out = {
        "code": _str(data, "code", e, 20, req),
        "title": _str(data, "title", e, 150, req),
        "credits": _int(data, "credits", e, 1, 10, req),
        "instructor": _str(data, "instructor", e, 100, req),
    }
    if out["code"]:
        out["code"] = out["code"].upper()
    if e:
        _fail(e)
    return {k: v for k, v in out.items() if v is not None}


def validate_enrollment(data, partial=False):
    _require_json(data)
    e = {}
    out = {}
    if not partial:
        out["student_id"] = _int(data, "student_id", e, 1, 10**9, True)
        out["course_id"] = _int(data, "course_id", e, 1, 10**9, True)
    g = data.get("grade")
    if g is not None:
        if not isinstance(g, str) or g.upper() not in VALID_GRADES:
            e["grade"] = f"must be one of {sorted(VALID_GRADES)}"
        else:
            out["grade"] = g.upper()
    if e:
        _fail(e)
    return {k: v for k, v in out.items() if v is not None}
