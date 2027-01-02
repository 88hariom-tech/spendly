# Spec: Date Filter For Profile Page

## Overview

Let signed-in users choose a date range on `/profile` and see only the expenses from that period. The page still shows `SAMPLE_EXPENSES`, the same fixed list for every account, so this step first replaces it with the signed-in user's own rows from the `expenses` table. It then adds a From/To filter that applies to the whole page: the summary, the expense table and the category breakdown. This is the first feature to read expenses from the database, and it prepares the page for the add, edit and delete steps (7–9).

## Depends on

- Step 1: Database setup (`expenses` table, `get_db()`, demo expenses)
- Step 3: Login and logout (`g.user`)
- Step 4: Profile page design (`profile.html`, `summarise_expenses()`)

## Routes

No new routes. The existing `GET /profile` (logged-in) accepts two optional query parameters, `from` and `to`, both `YYYY-MM-DD` and both inclusive.

| Request | Response |
| --- | --- |
| Signed out, with or without parameters | 302 redirect to `/login` |
| No parameters, or both blank | 200, all the user's expenses |
| `from` only | 200, expenses on or after that date |
| `to` only | 200, expenses on or before that date |
| Both, `from` on or before `to` | 200, expenses in the range, including both end dates |
| Either value is not a real `YYYY-MM-DD` date | 400, the page with "Please enter valid dates." |
| `from` is after `to` | 400, the page with "The From date must be on or before the To date." |

### Behaviour

- Trim both values and treat a missing parameter as blank.
- After an error, apply no filter: show all the user's expenses below the message, and pass the submitted values back to the form.
- Future dates are allowed.
- The filter lives only in the URL, so a filtered page can be reloaded or bookmarked. Do not store it in the session.

## Database changes

No database changes. `expenses` already has `user_id` and a `date` column holding `YYYY-MM-DD` text, which sorts and compares correctly as a string.

One new helper is needed in `database/db.py`:

- `get_expenses(user_id, start=None, end=None)` — return the user's expenses as a list of dicts with `date` (`datetime.date`), `description` (string or `None`), `category` and `amount`, newest first, with the highest `id` first within a day. `start` and `end` are `datetime.date` or `None`, and are inclusive.

## Templates

- **Create:** none
- **Modify:** `templates/profile.html`
  - Add a filter form between the account header and the summary, using `method="get"` and `url_for('profile')`. It has a "From" and a "To" date input (`type="date"`) with visible labels, and an "Apply" button.
  - Show a "Clear" link to `url_for('profile')` only when either submitted value is not blank.
  - Show the error, if any, with the form, using `role="alert"`.
  - Refill both inputs with the submitted values.
  - When a filter is applied and nothing matches, show "No expenses in this date range." Keep "No expenses yet." for an unfiltered page with no expenses.
  - Rename the "Recent expenses" heading to "Expenses", since a filtered list may not be recent.

### Template data

`expenses`, `summary` and `categories` keep the shapes defined in Step 4. Add:

| Variable | Contents |
| --- | --- |
| `date_from`, `date_to` | the submitted values as strings, blank if missing |
| `filtered` | `True` if a valid filter is applied |
| `error` | the error message, or `None` |

## Files to change

- `database/db.py` — add `get_expenses()`
- `app.py` — read and validate the dates in `profile()`, load the expenses from the database, and remove `SAMPLE_EXPENSES`
- `templates/profile.html` — as above
- `static/css/profile.css` — filter form styles
- `CLAUDE.md` — update "Project state": the profile page shows the user's own expenses and can be filtered by date, `get_expenses()` exists, and `SAMPLE_EXPENSES` is gone

## Files to create

No new files.

## New dependencies

No new dependencies. Use the browser's own date inputs; no JavaScript or date picker library is needed.

## Rules for implementation

- No SQLAlchemy or ORMs
- Parameterised queries only. The `WHERE` clause may be assembled from fixed strings, but every value must be a `?` parameter.
- Passwords hashed with werkzeug
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Always take the user id from `g.user`, never from the request
- Filter in SQL, not in Python or JavaScript
- Calculate the summary and categories from the filtered list with the existing `summarise_expenses()`, so the figures always agree
- Validate on the server, even though the browser also checks date inputs. Accept only `YYYY-MM-DD`: `date.fromisoformat()` alone also accepts forms such as `20261205`.
- Close the database connection, as the other helpers do
- Rely on Jinja's autoescaping; do not use `|safe`
- Prefix new classes with `profile-`
- Leave the expense add, edit and delete placeholders alone, and do not add controls for them

## Definition of done

The figures below are for the demo account with only its eight seeded expenses. These fall on days 2–27 of the month in which the database was created, written here as `YYYY-MM`. To get this state, stop the app, move `expense_tracker.db` aside and restart.

- [ ] Opening `/profile?from=YYYY-MM-05` while signed out redirects to `/login`
- [ ] Signed in as `demo@spendly.com` / `demo123`, `/profile` shows 8 expenses, ₹6,848.50 and Shopping, with blank date inputs and no "Clear" link
- [ ] A newly registered account sees "No expenses yet.", ₹0.00 and no breakdown, not the demo user's expenses
- [ ] From day 5 to day 15 shows 4 expenses, ₹3,069.00 and Bills, including the expenses on both end dates
- [ ] That range lists 4 categories in the breakdown: Bills, Health, Entertainment, Transport
- [ ] From day 19 with no To date shows 3 expenses and ₹3,329.50
- [ ] To day 5 with no From date shows 2 expenses and ₹570.00
- [ ] From and To both set to day 15 shows only "Movie tickets"
- [ ] A range with no expenses shows "No expenses in this date range.", ₹0.00 and no breakdown, without an error
- [ ] After applying a filter, both inputs keep their values, the dates are in the URL, and reloading gives the same result
- [ ] "Clear" returns to `/profile` with all expenses
- [ ] A From date after the To date returns 400 with its message and shows all 8 expenses
- [ ] `/profile?from=abc`, `/profile?from=2026-02-30` and `/profile?from=20261205` each return 400 with "Please enter valid dates."
- [ ] `/profile?from="><script>alert(1)</script>` runs no script
- [ ] The form can be used with the keyboard alone, and at 375px wide it does not make the page scroll sideways
- [ ] `profile.css` contains no hex colours
