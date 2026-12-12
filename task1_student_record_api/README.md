# Task 1 – Student Record Management API

REST backend built with **Flask + Flask-SQLAlchemy (SQLite)**.

## Run
```bash
pip install -r requirements.txt
python run.py            # http://127.0.0.1:5000
pytest                   # run tests
```

## Models
- **Student**: name, email (unique), age, department
- **Course**: code (unique), title, credits, instructor
- **Enrollment**: student_id, course_id, grade (unique per student+course)

## Endpoints
| Method | Path | Description |
|---|---|---|
| POST/GET | `/students` | Create / list students |
| GET/PUT/PATCH/DELETE | `/students/<id>` | Retrieve / update / delete |
| GET | `/students/<id>/courses` | Courses a student is enrolled in |
| POST/GET | `/courses` | Create / list courses |
| GET/PUT/PATCH/DELETE | `/courses/<id>` | Retrieve / update / delete |
| GET | `/courses/<id>/students` | Students in a course |
| POST/GET | `/enrollments` | Enroll / list enrollments |
| GET/PUT/PATCH/DELETE | `/enrollments/<id>` | Retrieve / set grade / unenroll |

## List query params
`q` (search), exact filters (`department`, `age`, `credits`, `student_id`, ...),
`sort` + `order=asc|desc`, `page`, `per_page` (max 100).
Example: `GET /students?q=asha&department=CSE&sort=name&order=desc&page=1&per_page=5`

## Status codes
200 OK · 201 Created · 204 Deleted · 400 bad JSON/query · 404 not found ·
409 duplicate · 422 validation failed (field-wise `details`) · 500 server error.

## Structure
`app/models.py` models · `app/validators.py` input validation ·
`app/utils.py` search/filter/sort/pagination · `app/routes/` blueprints · `tests/`
