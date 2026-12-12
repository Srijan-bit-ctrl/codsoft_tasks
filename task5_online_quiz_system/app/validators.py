"""Input validation. Validators return cleaned data or raise APIError(422)."""
import re

from . import APIError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,30}$")
NULLABLE = ("duration_minutes", "questions_per_attempt")


def _obj(data):
    if not isinstance(data, dict):
        raise APIError("Request body must be a JSON object", 400)


def _str(data, key, errors, max_len, required, min_len=1):
    v = data.get(key)
    if v is None:
        if required:
            errors[key] = "is required"
        return None
    if not isinstance(v, str) or len(v.strip()) < min_len:
        errors[key] = "must be a non-empty string" if min_len == 1 else f"must be at least {min_len} characters"
    elif len(v.strip()) > max_len:
        errors[key] = f"must be at most {max_len} characters"
    else:
        return v if key == "password" else v.strip()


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


def _num(data, key, errors, lo, hi):
    v = data.get(key)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
        errors[key] = f"must be a number between {lo} and {hi}"
    else:
        return float(v)


def _finish(out, errors):
    if errors:
        raise APIError("Validation failed", 422, errors)
    return {k: v for k, v in out.items() if v is not None}


def validate_register(data):
    _obj(data)
    e = {}
    out = {
        "username": _str(data, "username", e, 30, True),
        "email": _str(data, "email", e, 120, True),
        "password": _str(data, "password", e, 128, True, min_len=8),
    }
    if out["username"] and not USERNAME_RE.match(out["username"]):
        e["username"] = "must be 3-30 letters, digits or underscores"
    if out["email"]:
        if EMAIL_RE.match(out["email"]):
            out["email"] = out["email"].lower()
        else:
            e["email"] = "must be a valid email address"
    out = _finish(out, e)
    out["admin_key"] = data.get("admin_key")
    return out


def validate_login(data):
    _obj(data)
    e = {}
    out = {"username": _str(data, "username", e, 120, True),
           "password": _str(data, "password", e, 128, True)}
    return _finish(out, e)


def validate_quiz(data, partial=False):
    _obj(data)
    e, req = {}, not partial
    out = {
        "title": _str(data, "title", e, 150, req),
        "description": _str(data, "description", e, 1000, False),
        "duration_minutes": _int(data, "duration_minutes", e, 1, 600, False),
        "questions_per_attempt": _int(data, "questions_per_attempt", e, 1, 1000, False),
        "negative_marking": _num(data, "negative_marking", e, 0, 1),
        "pass_percentage": _num(data, "pass_percentage", e, 0, 100),
        "certificate_threshold": _num(data, "certificate_threshold", e, 0, 100),
    }
    clean = _finish(out, e)
    for k in NULLABLE:                       # explicit null clears the setting (e.g. remove the timer)
        if k in data and data[k] is None:
            clean[k] = None
    return clean


def validate_question(data, partial=False):
    _obj(data)
    e, req = {}, not partial
    out = {
        "text": _str(data, "text", e, 500, req),
        "marks": _int(data, "marks", e, 1, 100, False),
    }
    opts = data.get("options")
    if opts is None:
        if req:
            e["options"] = "is required"
    elif not isinstance(opts, list) or not 2 <= len(opts) <= 6:
        e["options"] = "must be a list of 2 to 6 options"
    else:
        clean, bad = [], False
        for o in opts:
            if (not isinstance(o, dict) or not isinstance(o.get("text"), str) or not o["text"].strip()
                    or len(o["text"].strip()) > 300 or not isinstance(o.get("is_correct", False), bool)):
                bad = True
                break
            clean.append({"text": o["text"].strip(), "is_correct": o.get("is_correct", False)})
        if bad:
            e["options"] = "each option needs non-empty 'text' (max 300) and boolean 'is_correct'"
        elif sum(o["is_correct"] for o in clean) != 1:
            e["options"] = "exactly one option must have is_correct=true"
        elif len({o["text"].lower() for o in clean}) != len(clean):
            e["options"] = "option texts must be unique"
        else:
            out["options"] = clean
    return _finish(out, e)


def validate_submission(data):
    """Check the shape of {'answers': [{'question_id': int, 'option_id': int|null}]}."""
    _obj(data)
    answers = data.get("answers")
    if not isinstance(answers, list):
        raise APIError("Validation failed", 422, {"answers": "must be a list"})
    errors, result = {}, {}
    for i, a in enumerate(answers):
        key = f"answers[{i}]"
        if not isinstance(a, dict):
            errors[key] = "must be an object"
            continue
        qid, oid = a.get("question_id"), a.get("option_id")
        if isinstance(qid, bool) or not isinstance(qid, int):
            errors[key] = "question_id must be an integer"
        elif oid is not None and (isinstance(oid, bool) or not isinstance(oid, int)):
            errors[key] = "option_id must be an integer or null"
        elif qid in result:
            errors[key] = f"question {qid} answered more than once"
        else:
            result[qid] = oid
    if errors:
        raise APIError("Validation failed", 422, errors)
    return result
