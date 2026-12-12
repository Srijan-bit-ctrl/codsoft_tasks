import pytest

from app import create_app


@pytest.fixture
def client():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    return app.test_client()


def mk_student(c, **kw):
    d = {"name": "Asha", "email": "asha@x.com", "age": 20, "department": "CSE"}
    d.update(kw)
    return c.post("/students", json=d)


def mk_course(c, **kw):
    d = {"code": "cs101", "title": "Intro", "credits": 4, "instructor": "Dr. Rao"}
    d.update(kw)
    return c.post("/courses", json=d)


def test_student_crud(client):
    r = mk_student(client)
    assert r.status_code == 201
    sid = r.json["id"]
    assert client.get(f"/students/{sid}").json["email"] == "asha@x.com"
    assert client.patch(f"/students/{sid}", json={"age": 21}).json["age"] == 21
    assert client.delete(f"/students/{sid}").status_code == 204
    assert client.get(f"/students/{sid}").status_code == 404


def test_validation_and_conflict(client):
    r = mk_student(client, email="bad", age=5)
    assert r.status_code == 422 and {"email", "age"} <= set(r.json["details"])
    mk_student(client)
    assert mk_student(client).status_code == 409
    assert client.post("/students", data="nope").status_code == 400


def test_course_code_uppercased(client):
    assert mk_course(client).json["code"] == "CS101"
    assert mk_course(client).status_code == 409


def test_enrollment_flow(client):
    sid = mk_student(client).json["id"]
    cid = mk_course(client).json["id"]
    r = client.post("/enrollments", json={"student_id": sid, "course_id": cid})
    assert r.status_code == 201
    assert client.post("/enrollments", json={"student_id": sid, "course_id": cid}).status_code == 409
    assert client.post("/enrollments", json={"student_id": 99, "course_id": cid}).status_code == 404
    eid = r.json["id"]
    assert client.patch(f"/enrollments/{eid}", json={"grade": "a"}).json["grade"] == "A"
    assert client.get(f"/students/{sid}/courses").json[0]["code"] == "CS101"
    assert client.get(f"/courses/{cid}/students").json[0]["name"] == "Asha"
    # deleting a student cascades to enrollments
    client.delete(f"/students/{sid}")
    assert client.get(f"/enrollments/{eid}").status_code == 404


def test_search_filter_sort_paginate(client):
    for i in range(15):
        mk_student(client, name=f"S{i:02d}", email=f"s{i}@x.com",
                   department="CSE" if i % 3 else "ECE")
    r = client.get("/students?per_page=5&page=2&sort=name&order=desc")
    assert [s["name"] for s in r.json["items"]] == ["S09", "S08", "S07", "S06", "S05"]
    assert r.json["pagination"]["total"] == 15 and r.json["pagination"]["pages"] == 3
    assert client.get("/students?department=ECE").json["pagination"]["total"] == 5
    assert client.get("/students?q=s1").json["pagination"]["total"] == 6
    assert client.get("/students?sort=password").status_code == 400
    assert client.get("/students?per_page=abc").status_code == 400
