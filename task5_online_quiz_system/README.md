# Task 5 – Online Quiz System

REST backend built with **Flask + Flask-SQLAlchemy (SQLite)**. Administrators create quizzes;
participants take them through token-secured APIs.

## Run
```bash
pip install -r requirements.txt
python run.py                      # http://127.0.0.1:5000
pytest                             # 13 tests
```
Environment variables (defaults are for development only): `SECRET_KEY`, `ADMIN_KEY`.

## Authentication & roles
Stateless signed bearer tokens (24 h). Passwords are hashed (Werkzeug).
```bash
# participant
curl -X POST :5000/auth/register -H "Content-Type: application/json" \
  -d '{"username":"alice","email":"alice@x.com","password":"password123"}'
# admin: must send the server's ADMIN_KEY
curl -X POST :5000/auth/register -H "Content-Type: application/json" \
  -d '{"username":"boss","email":"boss@x.com","password":"password123","admin_key":"change-me-admin-key"}'
# login -> {"token": "..."}   then send:  Authorization: Bearer <token>
curl -X POST :5000/auth/login -H "Content-Type: application/json" -d '{"username":"alice","password":"password123"}'
```

## Models
**User** (role: admin/participant) · **Quiz** · **Question** · **Option** ·
**Attempt** (a quiz attempt = the stored result/history) · **AttemptAnswer** (each answer given)

## Endpoints
| Area | Endpoint | Access |
|---|---|---|
| Auth | `POST /auth/register`, `POST /auth/login`, `GET /auth/me` | public / any user |
| Quizzes | `POST /quizzes`, `PUT/PATCH/DELETE /quizzes/<id>`, `POST /quizzes/<id>/publish`, `/unpublish` | admin |
| | `GET /quizzes`, `GET /quizzes/<id>` (participants see published only) | any user |
| Questions | `POST/GET /quizzes/<id>/questions`, `GET/PUT/PATCH/DELETE /questions/<id>` | admin |
| Taking a quiz | `POST /quizzes/<id>/start` → questions (no answers) | participant |
| | `POST /attempts/<id>/submit` body `{"answers":[{"question_id":1,"option_id":3}]}` | participant |
| Results | `GET /attempts` (history), `GET /attempts/<id>` (with answer review), `GET /attempts/<id>/certificate` | owner / admin |
| Stats | `GET /auth/me/stats` | participant |
| | `GET /quizzes/<id>/stats` (averages, pass rate, per-question accuracy) | admin |
| Leaderboard | `GET /quizzes/<id>/leaderboard?limit=`, `GET /leaderboard?limit=` | any user |

Question body: `{"text":"...","marks":2,"options":[{"text":"A","is_correct":true},{"text":"B"}]}`
(2–6 options, exactly one correct).

## Scoring rules
- Correct answer: **+marks**. Wrong answer: **−marks × negative_marking** (0–1, default 0). Unanswered: 0.
- Final score never goes below 0. Percentage, pass/fail and certificate eligibility are calculated automatically.
- `passed` when percentage ≥ `pass_percentage` (default 40); **certificate** when ≥ `certificate_threshold` (default 80).

## Bonus features
- **Timer:** `duration_minutes` sets a deadline at start; late submissions (after a 5 s grace) are rejected
  with 409 and the attempt is marked `expired`. Set it to `null` to remove the timer.
- **Random questions:** `questions_per_attempt` picks a random subset (and order) per attempt.
- **Negative marking** and **certificates** as described above.

## Safeguards
- Correct answers are never sent while a quiz is running; review is only available after submission.
- Answers are validated: types, no duplicates, question belongs to the attempt, option belongs to the question.
- One in-progress attempt per quiz per user. Questions can't be edited/deleted once a quiz has attempts.
- Participants can't see unpublished quizzes or other users' attempts. Admins can't take quizzes.

## Status codes
200 · 201 · 204 · 400 bad JSON/query · 401 not authenticated · 403 wrong role / not eligible ·
404 not found · 409 conflict (duplicate, expired, locked) · 422 validation (per-field `details`) · 500.

## Structure
`app/models.py` · `app/security.py` (tokens, role decorators) · `app/validators.py` ·
`app/scoring.py` (question selection, timer, grading) · `app/utils.py` · `app/routes/` · `tests/`
