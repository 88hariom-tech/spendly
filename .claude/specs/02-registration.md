# Spec: Registration

## Overview

Make the existing "Create your account" form work. Today `/register` accepts only GET, so submitting the form returns 405. This step validates the submitted name, email and password, stores a new user with a hashed password, and sends them to the sign-in page with a confirmation message. It is the first feature to write user data to the database built in Step 1, and it provides the accounts that Step 3 (login and logout) will authenticate. Registering does not sign the user in: sessions belong to Step 3.

## Depends on

- Step 1: Database setup (`users` table, `get_db()`, `init_db()`)

## Routes

- `POST /register` — validate the form and create the account — public

`GET /register` already exists and keeps its current behaviour. Both methods are handled by the existing `register()` view.

| Outcome | Response |
| --- | --- |
| Account created | 302 redirect to `/login?registered=1` |
| Invalid input | 400, form re-rendered with `error` |
| Email already registered | 409, form re-rendered with `error` |

### Validation

Checked in this order; the first failure is the one shown.

| Rule | Error message |
| --- | --- |
| Name is not empty after trimming | Please enter your name. |
| Email, after trimming, has the form `name@domain.tld` with no spaces | Please enter a valid email address. |
| Password has at least 8 characters | Password must be at least 8 characters. |
| Email is not already in use | An account with this email already exists. |

- Trim the name and email. Lowercase the email before storing it, so `A@x.com` and `a@x.com` are the same account.
- Never trim or otherwise alter the password.
- Treat a missing form field as empty, so it produces a validation error rather than an unhandled exception.

## Database changes

No database changes. The `users` table in `database/db.py` already has `name`, `email` (`NOT NULL UNIQUE`), `password_hash` and `created_at`.

One new helper is needed in `database/db.py`: `create_user(name, email, password)`. It hashes the password, inserts the row, closes its connection and returns the new user's id. It lets `sqlite3.IntegrityError` propagate when the email is taken.

## Templates

- **Create:** none
- **Modify:**
  - `templates/register.html`
    - Refill the name and email fields after an error. Never refill the password.
    - Add `minlength="8"` to the password input.
    - Use `url_for('register')` for the form action.
  - `templates/login.html`
    - Show "Account created. Please sign in." in an `.auth-success` box when `request.args.get('registered')` is set.

## Files to change

- `app.py` — accept POST in `register()`, and import what it needs
- `database/db.py` — add `create_user()`
- `templates/register.html` — as above
- `templates/login.html` — as above
- `static/css/style.css` — add `.auth-success` beside `.auth-error`
- `CLAUDE.md` — update the "Project state" notes, which say `/register` accepts only GET

## Files to create

None.

## New dependencies

No new dependencies.

## Rules for implementation

- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug (`generate_password_hash`); never store, log or display the plain password
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Detect duplicate emails by catching `sqlite3.IntegrityError` from the insert, not with a separate SELECT first, which would leave a race between two simultaneous sign-ups
- Validate on the server even though the form has HTML attributes, which can be bypassed
- Rely on Jinja's autoescaping for refilled values; do not use `|safe`
- Close every connection, including when the insert fails
- Leave the login POST, sessions, `secret_key` and the placeholder routes alone; they belong to later steps

## Definition of done

Some checks need a request that bypasses the browser's own validation, for example with `curl` or by removing the HTML attributes in dev tools.

- [ ] `GET /register` still shows the form with no error
- [ ] Submitting valid details redirects to the sign-in page, which shows "Account created. Please sign in."
- [ ] Opening `/login` directly does not show that message
- [ ] The new row in `users` has the submitted name, a lowercase email and a `password_hash` that is not the plain password
- [ ] `check_password_hash()` returns true for that hash and the submitted password
- [ ] Registering `demo@spendly.com` shows "An account with this email already exists.", returns 409 and adds no row
- [ ] Registering `DEMO@Spendly.com` gives the same result
- [ ] A name containing only spaces is rejected with 400
- [ ] An email such as `abc` or `abc@xyz` is rejected with 400
- [ ] A 7-character password is rejected with 400, and an 8-character one is accepted
- [ ] A POST with no fields returns 400, not 500
- [ ] After an error, the name and email are still filled in and the password is empty
- [ ] A name such as `<script>alert(1)</script>` is shown as text and does not run when the form is re-rendered
- [ ] The landing, login, terms and privacy pages still load
