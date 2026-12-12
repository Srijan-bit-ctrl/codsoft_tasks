from datetime import timedelta

import pytest

from app import create_app
from app.models import Attempt, db, now

ADMIN_KEY = "test-admin-key"


@pytest.fixture
def app():
    return create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                       "ADMIN_KEY": ADMIN_KEY, "GRACE_SECONDS": 0})


@pytest.fixture
def c(app):
    return app.test_client()


def signup(c, name, admin=False):
    body = {"username": name, "email": f"{name}@x.com", "password": "password123"}
    if admin:
        body["admin_key"] = ADMIN_KEY
    assert c.post("/auth/register", json=body).status_code == 201
    token = c.post("/auth/login", json={"username": name, "password": "password123"}).json["token"]
    return {"Authorization": f"Bearer {token}"}


def q_body(text, correct=0, marks=1):
    return {"text": text, "marks": marks,
            "options": [{"text": f"{text}-opt{i}", "is_correct": i == correct} for i in range(3)]}


def make_quiz(c, admin, n=3, publish=True, **opts):
    quiz = c.post("/quizzes", json={"title": "Python", **opts}, headers=admin).json
    for i in range(n):
        assert c.post(f"/quizzes/{quiz['id']}/questions", json=q_body(f"Q{i}"), headers=admin).status_code == 201
    if publish:
        assert c.post(f"/quizzes/{quiz['id']}/publish", headers=admin).status_code == 200
    return quiz["id"]


def solve(c, admin, attempt, right, wrong):
    """Build answers: `right` questions correct, `wrong` questions wrong, rest blank."""
    ans = []
    for i, q in enumerate(attempt["questions"]):
        full = c.get(f"/questions/{q['id']}", headers=admin).json
        correct = next(o["id"] for o in full["options"] if o["is_correct"])
        wrong_id = next(o["id"] for o in full["options"] if not o["is_correct"])
        if i < right:
            ans.append({"question_id": q["id"], "option_id": correct})
        elif i < right + wrong:
            ans.append({"question_id": q["id"], "option_id": wrong_id})
    return {"answers": ans}


# ---------------- auth ----------------
def test_register_login_and_roles(c):
    assert c.post("/auth/register", json={"username": "a", "email": "bad", "password": "x"}).status_code == 422
    h = signup(c, "alice")
    assert c.get("/auth/me", headers=h).json["role"] == "participant"
    assert c.post("/auth/register", json={"username": "ALICE", "email": "n@x.com",
                                          "password": "password123"}).status_code == 409
    assert c.post("/auth/register", json={"username": "evil", "email": "e@x.com", "password": "password123",
                                          "admin_key": "wrong"}).status_code == 403
    assert c.post("/auth/login", json={"username": "alice", "password": "nope"}).status_code == 401
    assert c.get("/auth/me").status_code == 401
    assert c.get("/auth/me", headers={"Authorization": "Bearer junk"}).status_code == 401
    assert signup(c, "boss", admin=True) and c.get("/quizzes", headers=h).status_code == 200


def test_authorization(c):
    admin, user = signup(c, "boss", admin=True), signup(c, "alice")
    assert c.post("/quizzes", json={"title": "T"}, headers=user).status_code == 403
    assert c.post("/quizzes", json={"title": "T"}).status_code == 401
    qid = make_quiz(c, admin, publish=False)
    assert c.get(f"/quizzes/{qid}", headers=user).status_code == 404       # unpublished hidden
    assert c.post(f"/quizzes/{qid}/start", headers=user).status_code == 404
    assert c.get(f"/quizzes/{qid}/stats", headers=user).status_code == 403
    c.post(f"/quizzes/{qid}/publish", headers=admin)
    assert c.post(f"/quizzes/{qid}/start", headers=admin).status_code == 403  # admins can't take quizzes


# ---------------- quiz & question management ----------------
def test_quiz_and_question_crud(c):
    admin = signup(c, "boss", admin=True)
    r = c.post("/quizzes", json={"title": "", "duration_minutes": 0, "negative_marking": 5}, headers=admin)
    assert r.status_code == 422 and {"title", "duration_minutes", "negative_marking"} <= set(r.json["details"])
    qid = c.post("/quizzes", json={"title": "Quiz", "duration_minutes": 10}, headers=admin).json["id"]
    assert c.post(f"/quizzes/{qid}/publish", headers=admin).status_code == 409   # no questions yet
    bad = {"text": "Q", "options": [{"text": "a", "is_correct": True}, {"text": "b", "is_correct": True}]}
    assert c.post(f"/quizzes/{qid}/questions", json=bad, headers=admin).status_code == 422
    qs = c.post(f"/quizzes/{qid}/questions", json=q_body("Q1"), headers=admin).json
    r = c.patch(f"/questions/{qs['id']}", json={"text": "Edited", "options": q_body("N", 2)["options"]}, headers=admin)
    assert r.json["text"] == "Edited" and r.json["options"][2]["is_correct"] is True
    assert c.patch(f"/quizzes/{qid}", json={"duration_minutes": None}, headers=admin).json["duration_minutes"] is None
    assert c.delete(f"/questions/{qs['id']}", headers=admin).status_code == 204
    assert c.delete(f"/quizzes/{qid}", headers=admin).status_code == 204
    assert c.get(f"/quizzes/{qid}", headers=admin).status_code == 404


def test_quiz_list_search_pagination(c):
    admin, user = signup(c, "boss", admin=True), signup(c, "alice")
    for i in range(12):
        qid = c.post("/quizzes", json={"title": f"Topic {i:02d}"}, headers=admin).json["id"]
        c.post(f"/quizzes/{qid}/questions", json=q_body("Q"), headers=admin)
        if i % 2 == 0:
            c.post(f"/quizzes/{qid}/publish", headers=admin)
    assert c.get("/quizzes", headers=user).json["pagination"]["total"] == 6          # only published
    assert c.get("/quizzes", headers=admin).json["pagination"]["total"] == 12
    assert c.get("/quizzes?is_published=false", headers=admin).json["pagination"]["total"] == 6
    r = c.get("/quizzes?q=topic&per_page=5&page=3&sort=title&order=desc", headers=admin)
    assert len(r.json["items"]) == 2 and r.json["pagination"]["pages"] == 3
    assert c.get("/quizzes?sort=bogus", headers=admin).status_code == 400


# ---------------- taking a quiz ----------------
def test_start_hides_answers_and_scores_correctly(c):
    admin, user = signup(c, "boss", admin=True), signup(c, "alice")
    qid = make_quiz(c, admin, n=4, negative_marking=0.25, pass_percentage=50, certificate_threshold=70)
    att = c.post(f"/quizzes/{qid}/start", headers=user).json
    assert len(att["questions"]) == 4
    assert all("is_correct" not in o for q in att["questions"] for o in q["options"])
    assert c.post(f"/quizzes/{qid}/start", headers=user).status_code == 409       # already in progress
    assert "review" not in c.get(f"/attempts/{att['id']}", headers=user).json     # no answers mid-quiz

    # 3 right, 1 wrong -> 3 - 0.25 = 2.75 / 4 = 68.75%  (pass, but below certificate threshold)
    r = c.post(f"/attempts/{att['id']}/submit", json=solve(c, admin, att, 3, 1), headers=user).json
    assert (r["correct"], r["wrong"], r["unanswered"]) == (3, 1, 0)
    assert r["score"] == 2.75 and r["percentage"] == 68.75
    assert r["passed"] is True and r["certificate_eligible"] is False
    assert len(r["review"]) == 4 and any(o["is_correct"] for o in r["review"][0]["options"])
    assert c.post(f"/attempts/{att['id']}/submit", json={"answers": []}, headers=user).status_code == 409
    assert c.get(f"/attempts/{att['id']}/certificate", headers=user).status_code == 403


def test_score_never_negative_and_unanswered_ignored(c):
    admin, user = signup(c, "boss", admin=True), signup(c, "alice")
    qid = make_quiz(c, admin, n=3, negative_marking=1)
    att = c.post(f"/quizzes/{qid}/start", headers=user).json
    r = c.post(f"/attempts/{att['id']}/submit", json=solve(c, admin, att, 0, 2), headers=user).json
    assert r["score"] == 0 and r["wrong"] == 2 and r["unanswered"] == 1 and r["passed"] is False


def test_submission_validation(c):
    admin, user = signup(c, "boss", admin=True), signup(c, "alice")
    qid = make_quiz(c, admin, n=2)
    other = make_quiz(c, admin, n=1)
    att = c.post(f"/quizzes/{qid}/start", headers=user).json
    q1, q2 = att["questions"][0], att["questions"][1]
    sub = lambda body: c.post(f"/attempts/{att['id']}/submit", json=body, headers=user)
    assert sub({"answers": "nope"}).status_code == 422
    assert sub({"answers": [{"question_id": q1["id"], "option_id": "x"}]}).status_code == 422
    dup = [{"question_id": q1["id"], "option_id": q1["options"][0]["id"]}] * 2
    assert sub({"answers": dup}).status_code == 422
    foreign_q = c.get(f"/quizzes/{other}/questions", headers=admin).json[0]
    assert sub({"answers": [{"question_id": foreign_q["id"], "option_id": None}]}).status_code == 422
    wrong_opt = [{"question_id": q1["id"], "option_id": q2["options"][0]["id"]}]
    assert sub({"answers": wrong_opt}).status_code == 422
    assert sub({"answers": []}).status_code == 200                      # all unanswered is allowed


def test_perfect_score_certificate(c):
    admin, user = signup(c, "boss", admin=True), signup(c, "alice")
    qid = make_quiz(c, admin, n=2)
    att = c.post(f"/quizzes/{qid}/start", headers=user).json
    c.post(f"/attempts/{att['id']}/submit", json=solve(c, admin, att, 2, 0), headers=user)
    cert = c.get(f"/attempts/{att['id']}/certificate", headers=user).json
    assert cert["percentage"] == 100 and cert["awarded_to"] == "alice" and cert["certificate_id"].startswith("CERT-")


def test_timer_expiry(app, c):
    admin, user = signup(c, "boss", admin=True), signup(c, "alice")
    qid = make_quiz(c, admin, n=2, duration_minutes=5)
    att = c.post(f"/quizzes/{qid}/start", headers=user).json
    assert att["deadline"] is not None
    with app.app_context():
        a = db.session.get(Attempt, att["id"])
        a.deadline = now() - timedelta(minutes=1)
        db.session.commit()
    r = c.post(f"/attempts/{att['id']}/submit", json={"answers": []}, headers=user)
    assert r.status_code == 409 and "Time limit" in r.json["error"]
    assert c.get(f"/attempts/{att['id']}", headers=user).json["status"] == "expired"
    assert c.post(f"/quizzes/{qid}/start", headers=user).status_code == 201     # can retry after expiry


def test_random_question_generation(c):
    admin, user = signup(c, "boss", admin=True), signup(c, "alice")
    qid = make_quiz(c, admin, n=8, questions_per_attempt=3)
    seen = set()
    for _ in range(6):
        att = c.post(f"/quizzes/{qid}/start", headers=user).json
        ids = [q["id"] for q in att["questions"]]
        assert len(ids) == len(set(ids)) == 3
        seen.update(ids)
        c.post(f"/attempts/{att['id']}/submit", json={"answers": []}, headers=user)
    assert len(seen) > 3                                                # different subsets each time


def test_content_locked_after_attempts(c):
    admin, user = signup(c, "boss", admin=True), signup(c, "alice")
    qid = make_quiz(c, admin, n=2)
    c.post(f"/quizzes/{qid}/start", headers=user)
    assert c.post(f"/quizzes/{qid}/questions", json=q_body("late"), headers=admin).status_code == 409
    assert c.delete(f"/quizzes/{qid}", headers=admin).status_code == 409


# ---------------- history, leaderboard, stats ----------------
def test_history_privacy_and_pagination(c):
    admin, alice, bob = signup(c, "boss", admin=True), signup(c, "alice"), signup(c, "bob")
    qid = make_quiz(c, admin, n=2)
    ids = []
    for _ in range(3):
        att = c.post(f"/quizzes/{qid}/start", headers=alice).json
        c.post(f"/attempts/{att['id']}/submit", json={"answers": []}, headers=alice)
        ids.append(att["id"])
    r = c.get("/attempts?per_page=2", headers=alice).json
    assert r["pagination"]["total"] == 3 and len(r["items"]) == 2
    assert c.get("/attempts", headers=bob).json["pagination"]["total"] == 0
    assert c.get(f"/attempts/{ids[0]}", headers=bob).status_code == 404          # not bob's
    assert c.get(f"/attempts/{ids[0]}", headers=admin).status_code == 200
    assert c.get("/attempts", headers=admin).json["pagination"]["total"] == 3
    assert c.get("/attempts?status=bogus", headers=alice).status_code == 400
    assert c.get("/auth/me/stats", headers=alice).json["total_attempts"] == 3


def test_leaderboard_and_stats(c):
    admin = signup(c, "boss", admin=True)
    alice, bob = signup(c, "alice"), signup(c, "bob")
    qid = make_quiz(c, admin, n=4)
    # alice: first try 25%, second try 100% -> best counts once. bob: 50%.
    a1 = c.post(f"/quizzes/{qid}/start", headers=alice).json
    c.post(f"/attempts/{a1['id']}/submit", json=solve(c, admin, a1, 1, 3), headers=alice)
    a2 = c.post(f"/quizzes/{qid}/start", headers=alice).json
    c.post(f"/attempts/{a2['id']}/submit", json=solve(c, admin, a2, 4, 0), headers=alice)
    b1 = c.post(f"/quizzes/{qid}/start", headers=bob).json
    c.post(f"/attempts/{b1['id']}/submit", json=solve(c, admin, b1, 2, 2), headers=bob)

    board = c.get(f"/quizzes/{qid}/leaderboard", headers=bob).json["leaderboard"]
    assert [(r["rank"], r["username"], r["percentage"]) for r in board] == [(1, "alice", 100.0), (2, "bob", 50.0)]
    glob = c.get("/leaderboard", headers=bob).json["leaderboard"]
    assert glob[0]["username"] == "alice" and glob[0]["quizzes_taken"] == 1

    s = c.get(f"/quizzes/{qid}/stats", headers=admin).json
    assert s["submitted_attempts"] == 3 and s["unique_participants"] == 2
    assert s["highest_percentage"] == 100.0 and s["lowest_percentage"] == 25.0
    assert s["average_percentage"] == 58.33 and s["pass_rate"] == 66.67 and s["certificates_eligible"] == 1
    assert len(s["question_accuracy"]) == 4 and all(q["answered"] == 3 for q in s["question_accuracy"])
    me = c.get("/auth/me/stats", headers=alice).json
    assert me["best_percentage"] == 100.0 and me["certificates_earned"] == 1
