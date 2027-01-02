# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Spendly is an expense tracker built with Flask, Jinja templates, and plain CSS/JS. There is no build step or linter. Amounts are in rupees (₹).

## Commands

Dependencies live in `venv/`; the system Python does not have them. From the repo root on Windows:

```
venv\Scripts\python.exe -m pip install -r requirements.txt
venv\Scripts\python.exe app.py                                  # debug server on http://localhost:5001
venv\Scripts\python.exe -m pytest                               # all tests
venv\Scripts\python.exe -m pytest tests/test_x.py::test_name    # single test
```

Tests live in `tests/`, one file per spec. `tests/conftest.py` points `DB_PATH` at a temporary file before importing `app`, and its `app` fixture gives each test a new empty database; `pytest-flask` provides `client`. There is no app factory: import `app` from `app.py`.

## Project state

This is a step-by-step teaching project in which students implement most of the backend. Several parts are deliberate stubs, not bugs. Don't fill them in unless asked:

- `database/db.py` (Step 1) is implemented: `get_db()` returns a SQLite connection with `row_factory` and foreign keys enabled, which the caller must close; `init_db()` creates the `users` and `expenses` tables; `get_user_by_email()` and `get_user_by_id()` return a row or `None`; `get_expenses()` returns a user's expenses as dicts, newest first, optionally limited to a date range; `create_user()` inserts a user with a hashed password and raises `sqlite3.IntegrityError` if the email is taken; `seed_db()` adds a demo user and sample expenses if there are no users. `app.py` runs `init_db()` and `seed_db()` on import, so importing `app` in tests touches the real, git-ignored `expense_tracker.db`.
- The placeholder routes in `app.py` (expense add/edit/delete) return strings naming the step that implements them.
- Registration (Step 2) is implemented: `POST /register` validates the form, creates the user and redirects to `/login?registered=1`, which shows a confirmation message. It does not sign the user in.
- Login and logout (Step 3) are implemented with Flask's `session`, which holds only `user_id`. `load_user()` in `app.py` sets `g.user` (id, name, email, or `None`) before each request; use it in routes and templates. `/logout` accepts only POST. The placeholder routes are not protected yet.
- The profile page (Step 4) is implemented and requires sign-in: `/profile` redirects signed-out visitors to `/login`. Signing in, or opening `/login` or `/register` while signed in, redirects to `/profile`. `summarise_expenses()` in `app.py` calculates the summary and category figures from the listed expenses.
- The profile date filter (Step 5) is implemented: `/profile` shows the signed-in user's own expenses, and the optional `from` and `to` query parameters (`YYYY-MM-DD`, inclusive) filter the whole page. Invalid dates return 400 with an error and the unfiltered expenses.
- Set the `SECRET_KEY` environment variable to keep users signed in across restarts. Without it, `app.py` generates a random key at startup, so every restart or debug reload signs everyone out.

## Front end

- Every page extends `templates/base.html`, which holds the navbar and footer and provides the blocks `title`, `head`, `content`, and `scripts`.
- `static/css/style.css` is loaded on every page. It holds the design tokens (CSS variables in `:root`) and shared styles, grouped by section. Use the variables rather than hard-coded colours and fonts.
- Page-specific CSS goes in its own file, loaded through the `head` block, as `landing.html` does with `landing.css`. Page-specific JS goes in the `scripts` block; `static/js/main.js` is global and currently empty.
- The landing hero is styled by the `.landing-*` classes in `landing.css`. The `.hero*` and `.mock-*` rules in `style.css` are left over from the old hero and unused.
- Placeholders awaiting real content: the YouTube ID in `data-video-url` in `landing.html`, and the contact email in `privacy.html`.
