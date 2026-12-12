from datetime import timedelta

import pytest

from app import create_app
from app.models import Loan, db, now


@pytest.fixture
def app():
    return create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})


@pytest.fixture
def c(app):
    return app.test_client()


def setup_data(c, copies=1):
    aid = c.post("/authors", json={"name": "Orwell"}).json["id"]
    bid = c.post("/books", json={"isbn": "978-0451524935", "title": "1984",
                                 "author_id": aid, "total_copies": copies}).json["id"]
    mid = c.post("/members", json={"name": "Asha", "email": "asha@x.com"}).json["id"]
    return aid, bid, mid


def test_book_crud_and_validation(c):
    aid, bid, _ = setup_data(c)
    assert c.get(f"/books/{bid}").json["author"] == "Orwell"
    assert c.patch(f"/books/{bid}", json={"title": "Nineteen Eighty-Four"}).status_code == 200
    r = c.post("/books", json={"isbn": "x", "title": "", "author_id": aid})
    assert r.status_code == 422 and {"isbn", "title"} <= set(r.json["details"])
    assert c.post("/books", json={"isbn": "978-0451524935", "title": "Dup", "author_id": aid}).status_code == 409
    assert c.post("/books", json={"isbn": "978-0451524936", "title": "T", "author_id": 99}).status_code == 404
    assert c.delete(f"/authors/{aid}").status_code == 409   # author still has books
    assert c.delete(f"/books/{bid}").status_code == 204
    assert c.delete(f"/authors/{aid}").status_code == 204


def test_issue_return_and_availability(c):
    _, bid, mid = setup_data(c)
    r = c.post("/loans", json={"book_id": bid, "member_id": mid})
    assert r.status_code == 201 and r.json["status"] == "active"
    assert c.get(f"/books/{bid}").json["available_copies"] == 0
    lid = r.json["id"]
    assert c.delete(f"/books/{bid}").status_code == 409       # currently issued
    assert c.delete(f"/members/{mid}").status_code == 409     # has unreturned book
    r = c.post(f"/loans/{lid}/return")
    assert r.json["status"] == "returned" and r.json["late_fee"] == 0
    assert c.get(f"/books/{bid}").json["available_copies"] == 1
    assert c.post(f"/loans/{lid}/return").status_code == 409  # already returned
    assert len(c.get(f"/books/{bid}/history").json) == 1


def test_borrowing_rules(c):
    _, bid, mid = setup_data(c, copies=2)
    assert c.post("/loans", json={"book_id": bid, "member_id": mid}).status_code == 201
    r = c.post("/loans", json={"book_id": bid, "member_id": mid})   # same book again
    assert r.status_code == 409 and "duplicate" in r.json["error"]
    m2 = c.post("/members", json={"name": "B", "email": "b@x.com"}).json["id"]
    m3 = c.post("/members", json={"name": "C", "email": "c@x.com"}).json["id"]
    assert c.post("/loans", json={"book_id": bid, "member_id": m2}).status_code == 201
    assert c.post("/loans", json={"book_id": bid, "member_id": m3}).status_code == 409  # no copies
    c.patch(f"/members/{m3}", json={"active": False})
    assert c.post("/loans", json={"book_id": 1, "member_id": m3}).status_code == 403
    assert c.post("/loans", json={"book_id": 99, "member_id": mid}).status_code == 404


def test_max_active_loans(c):
    aid, _, mid = setup_data(c)
    ids = [c.post("/books", json={"isbn": f"978000000000{i}", "title": f"B{i}", "author_id": aid}).json["id"]
           for i in range(4)]
    codes = [c.post("/loans", json={"book_id": b, "member_id": mid}).status_code for b in ids]
    assert codes == [201, 201, 201, 409]


def test_overdue_and_late_fees(app, c):
    _, bid, mid = setup_data(c)
    lid = c.post("/loans", json={"book_id": bid, "member_id": mid}).json["id"]
    with app.app_context():                      # pretend it was due 6 days ago
        loan = db.session.get(Loan, lid)
        loan.due_date = now() - timedelta(days=6, hours=1)
        db.session.commit()
    loan = c.get(f"/loans/{lid}").json
    assert loan["status"] == "overdue" and loan["days_overdue"] == 6 and loan["late_fee"] == 30.0
    rep = c.get("/reports/overdue").json
    assert rep["count"] == 1 and rep["total_late_fees"] == 30.0
    assert c.get("/loans?status=overdue").json["pagination"]["total"] == 1
    s = c.get("/reports/summary").json
    assert s["loans"]["overdue"] == 1 and s["books"]["available_copies"] == 0
    c.post(f"/loans/{lid}/return")
    assert c.get(f"/members/{mid}/history").json["total_late_fees"] == 30.0
    assert c.get("/reports/summary").json["loans"]["collected_late_fees"] == 30.0
    assert c.get("/reports/popular-books").json[0]["times_borrowed"] == 1


def test_search_filter_pagination(c):
    aid, _, _ = setup_data(c)
    for i in range(12):
        c.post("/books", json={"isbn": f"978100000{i:04d}", "title": f"Python {i:02d}",
                               "author_id": aid, "genre": "tech" if i % 2 else "misc"})
        c.post("/members", json={"name": f"Mem{i:02d}", "email": f"m{i}@x.com"})
    r = c.get("/books?q=python&per_page=5&page=3&sort=title&order=desc")
    assert r.json["pagination"]["total"] == 12 and len(r.json["items"]) == 2
    assert c.get("/books?genre=tech").json["pagination"]["total"] == 6
    assert c.get("/books?available=true").json["pagination"]["total"] == 13
    assert c.get("/members?q=mem0").json["pagination"]["total"] == 10
    c.patch("/members/2", json={"active": False})
    assert c.get("/members?active=false").json["pagination"]["total"] == 1
    assert c.get("/books?sort=bogus").status_code == 400
    assert c.get("/books?available=maybe").status_code == 400
    assert c.get("/loans?status=nope").status_code == 400
