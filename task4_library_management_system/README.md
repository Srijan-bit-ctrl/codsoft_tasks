# Task 4 – Library Management System

REST backend built with **Flask + Flask-SQLAlchemy (SQLite)**.

## Run
```bash
pip install -r requirements.txt
python run.py            # http://127.0.0.1:5000
pytest                   # run tests
```

## Models
**Author** · **Book** (ISBN, author, genre, total/available copies) · **Member** (active flag) ·
**Loan** (an issued book: issued_at, due_date, returned_at → full borrowing history)

## Endpoints
| Resource | Endpoints |
|---|---|
| Authors | `POST/GET /authors`, `GET/PUT/PATCH/DELETE /authors/<id>`, `GET /authors/<id>/books` |
| Books | `POST/GET /books`, `GET/PUT/PATCH/DELETE /books/<id>`, `GET /books/<id>/history` |
| Members | `POST/GET /members`, `GET/PUT/PATCH/DELETE /members/<id>`, `GET /members/<id>/history` |
| Loans | `POST /loans` (issue), `POST /loans/<id>/return`, `GET /loans`, `GET /loans/<id>` |
| Reports (bonus) | `GET /reports/summary`, `/reports/overdue`, `/reports/popular-books` |

Issue body: `{"book_id": 1, "member_id": 1}`

## Borrowing rules (`app/config.py`)
- A member cannot issue a book they already hold (**duplicate issue → 409**).
- A book needs an available copy; availability is tracked on every issue/return.
- Inactive members cannot borrow (403); max 3 active loans per member (409).
- Loan period 14 days. After the due date, **overdue days** are counted and a
  **late fee of 5.0/day** accrues (computed live while out, frozen at return).
- Books with issued copies, and members with unreturned books, cannot be deleted.

## List query params
`q` (search), filters (`author_id`, `genre`, `available=true|false`, `active`, `member_id`,
`book_id`, `status=active|returned|overdue`), `sort` + `order`, `page`, `per_page` (max 100).

## Status codes
200 · 201 · 204 · 400 bad JSON/query · 403 inactive member · 404 not found ·
409 rule/duplicate conflict · 422 validation (per-field `details`) · 500.

## Structure
`app/models.py` · `app/validators.py` · `app/utils.py` (search/paginate/commit helpers) ·
`app/config.py` (rules) · `app/routes/` (authors, books, members, loans, reports) · `tests/`
