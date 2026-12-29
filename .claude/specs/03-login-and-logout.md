# Spec: Login and Logout

## Overview

Let registered users sign in and out. Today the sign-in form returns 405 because `/login` accepts only GET, and `/logout` is a placeholder that returns text. This step checks the submitted email and password against the `users` table, remembers the signed-in user in Flask's signed session cookie, shows the right navbar links for signed-in and signed-out visitors, and ends the session on sign-out. It builds on the accounts created in Step 2 and gives the later steps (profile and expenses) a reliable way to know who the current user is.

## Depends on

- Step 1: Database setup (`users` table, `get_db()`, demo user)
- Step 2: Registration (`create_user()`, lowercase emails, hashed passwords, the "Account created" message)

## Routes

- `POST /login` — check the credentials and start a session — public
- `POST /logout` — end the session — logged-in (harmless if signed out)

`GET /login` and `GET /register` already exist. The placeholder `GET /logout` is replaced by the POST route, so that another site cannot sign a user out with a plain link or image. `GET /logout` then returns 405.

| Request | Response |
| --- | --- |
| `POST /login`, correct details | 302 redirect to `/` |
| `POST /login`, empty email or password | 400, form with "Please enter your email and password." |
| `POST /login`, unknown email or wrong password | 401, form with "Incorrect email or password." |
| `POST /logout` | 302 redirect to `/` |
| `/login` or `/register`, GET or POST, when already signed in | 302 redirect to `/` |

Sign-in goes to the landing page because `/profile` is still a plain-text placeholder. Step 4 can change the destination.

### Behaviour

- Trim and lowercase the email, as registration does. Never trim or alter the password.
- Treat a missing form field as empty.
- Use the same message and status for an unknown email and a wrong password.
- Do not apply the 8-character rule when signing in: the demo user's password, `demo123`, has 7.
- Store only `user_id` in the session. Clear the session before setting it on sign-in, and clear it on sign-out.
- Before each request, load the user for `session["user_id"]` into `g.user`, or set `g.user` to `None`. If the id no longer exists, clear the session and treat the visitor as signed out. Skip the lookup for static files.

## Database changes

No database changes. The `users` table in `database/db.py` already has everything needed.

Two new helpers are needed in `database/db.py`. Each closes its connection and returns a row or `None`:

- `get_user_by_email(email)` — includes `password_hash`, for checking the password
- `get_user_by_id(user_id)` — returns only `id`, `name` and `email`, for `g.user`

## Templates

- **Create:** none
- **Modify:**
  - `templates/base.html`
    - Signed out: keep "Sign in" and "Get started".
    - Signed in: show the user's name and a "Sign out" button inside a POST form to `url_for('logout')`.
  - `templates/login.html`
    - Refill the email after an error. Never refill the password.
    - Use `url_for('login')` for the form action.
    - Hide the "Account created" message when an error is shown.
  - `templates/landing.html`
    - Hide the two "Create free account" links when signed in, since `/register` would only redirect back.

## Files to change

- `app.py` — secret key, session cookie setting, user loading, login POST, logout, and redirects for signed-in visitors
- `database/db.py` — add the two helpers
- `templates/base.html`, `templates/login.html`, `templates/landing.html` — as above
- `static/css/style.css` — styles for the user name and "Sign out" button
- `CLAUDE.md` — update "Project state", and document `SECRET_KEY`

## Files to create

None.

## New dependencies

No new dependencies. Use Flask's built-in `session`, not Flask-Login.

## Rules for implementation

- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug; compare with `check_password_hash`, never with `==`
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Read the secret key from the `SECRET_KEY` environment variable. If it is not set, generate a random one at startup. Never commit a key. With a random key, everyone is signed out whenever the server restarts, including on a debug reload.
- Set `SESSION_COOKIE_SAMESITE = "Lax"` and leave `HttpOnly` on, which is Flask's default
- Never store the password or its hash in the session, `g.user`, logs or templates
- Do not add a "next" redirect parameter; it is not needed yet and is easy to turn into an open redirect
- `style.css` hides navbar links other than `.nav-cta` below 600px. The "Sign out" button must stay visible there, and a long name must not break the navbar.
- Leave the profile and expense placeholder routes alone. Protecting them belongs to the steps that build them.

## Definition of done

- [ ] Signing in as `demo@spendly.com` / `demo123` redirects to the landing page
- [ ] An account created through `/register` can sign in
- [ ] `DEMO@Spendly.com` with the correct password also signs in
- [ ] A wrong password and an unknown email both return 401 with "Incorrect email or password."
- [ ] An empty email or password, or a POST with no fields, returns 400, not 500
- [ ] After an error, the email is still filled in and the password is empty
- [ ] After an error on `/login?registered=1`, only the error is shown
- [ ] When signed in, every page shows the user's name and "Sign out", and not "Sign in" or "Get started"
- [ ] When signed in, the landing page shows no "Create free account" link
- [ ] Opening `/login` or `/register` while signed in redirects to the landing page
- [ ] "Sign out" returns to the landing page with "Sign in" and "Get started" showing again
- [ ] `GET /logout` returns 405 and does not sign the user out
- [ ] If a signed-in user's row is deleted, the next page loads normally as signed out
- [ ] A name containing HTML is shown as text in the navbar
- [ ] At a 375px-wide window, "Sign out" is visible and the navbar does not overflow
- [ ] With `SECRET_KEY` set, a user stays signed in after the server restarts
- [ ] Registration and the landing, terms and privacy pages still work
