# Spec: Profile Page Design

## Overview

Replace the plain-text `/profile` placeholder with a designed page for signed-in users: an account header, spending summary, recent expenses and a category breakdown. This step is about layout and styling. The account details are real, taken from `g.user`, but the expense figures are fixed sample data built in `app.py` and labelled as such on the page. A later step can replace the sample data with database queries without touching the template. This is also the first page that requires sign-in, building on the sessions from Step 3.

## Depends on

- Step 1: Database setup (the expense fields and fixed category list that the sample data mirrors)
- Step 2: Registration (accounts)
- Step 3: Login and logout (`g.user`, session handling, signed-in navbar)

## Routes

No new routes. The existing placeholder `GET /profile` is implemented:

- `GET /profile` — show the profile page — logged-in

| Visitor | Response |
| --- | --- |
| Signed in | 200, the profile page |
| Signed out | 302 redirect to `/login` |

Signing in redirects to `/profile`, as does opening `/login` or `/register` while signed in. The landing page stays open to signed-in users, and signing out still goes to `/`.

## Database changes

No database changes. `database/db.py` is not modified, and this step adds no queries. `g.user` already provides `name` and `email`.

## Templates

- **Create:** `templates/profile.html`, with these sections in order:
  1. **Account header** — an initial in a circle (the first letter of the name, uppercase), the name as the page's only `<h1>`, and the email.
  2. **Sample data note** — "Sample data: your own expenses will appear here soon."
  3. **Summary** — three cards: total spent, number of expenses, and top category.
  4. **Recent expenses** — a table with date, description, category and amount, newest first. Show "—" when the description is missing. If there are no expenses, show "No expenses yet." instead of the table.
  5. **Spending by category** — one row per category with its name, amount and a bar proportional to its share of the total, largest first. If there are no expenses, omit this section.
- **Modify:** `templates/base.html` — turn the signed-in user's name in the navbar into a link to `url_for('profile')`.

### Template data

| Variable | Contents |
| --- | --- |
| `expenses` | list of dicts with `date` (`datetime.date`), `description` (string or `None`), `category`, `amount` (number) |
| `summary` | dict with `total`, `count` and `top_category` (`None` if there are no expenses) |
| `categories` | list of dicts with `name`, `amount` and `percent` (0–100) |

Define only the sample expenses by hand, reusing the eight amounts, categories and descriptions in `seed_db()`. Calculate `summary` and `categories` from that list so the figures always agree. The expected results are a total of ₹6,848.50, 8 expenses, and Shopping as the top category.

### Design

- Follow the site's existing look: `--paper` background, white `--paper-card` cards with a `--border` border, `--font-display` for headings and `--accent` for bars.
- Show amounts as `₹1,234.50`, right-aligned in the table, with `font-variant-numeric: tabular-nums`.
- Show dates as `27 Dec 2026`.
- On wide screens, put recent expenses and the category breakdown side by side. Below 900px, stack them. Below 600px, stack the summary cards too.
- Do not show controls that do nothing, such as "Edit profile" or "Add expense".

## Files to change

- `app.py` — implement `profile()`, add the sample data, and move the route out of the placeholder section
- `templates/base.html` — as above
- `static/css/style.css` — link styles for `.nav-user`, including below 600px
- `CLAUDE.md` — update "Project state": the profile page is implemented with sample data and requires sign-in

## Files to create

- `templates/profile.html`
- `static/css/profile.css` — page-specific styles, loaded through the `head` block

## New dependencies

No new dependencies. No icon library, chart library or JavaScript is needed.

## Rules for implementation

- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Prefix the page's classes with `profile-` so they do not affect other pages
- Do calculations in Python; the template only loops, branches and formats
- Avoid division by zero when the total is 0
- Rely on Jinja's autoescaping; do not use `|safe`
- Use a real `<table>` with `<th scope="col">` headers, and show category amounts as text so the bars are not the only source of information
- Long names, emails and descriptions must wrap or truncate without widening the page
- `style.css` hides navbar links other than `.nav-cta` below 600px. The profile link must stay visible there.
- Leave the expense add, edit and delete placeholders alone

## Definition of done

- [ ] Opening `/profile` while signed out redirects to `/login`
- [ ] After signing in as `demo@spendly.com` / `demo123`, `/profile` shows "Demo User", the email and the initial "D"
- [ ] A different account sees its own name, email and initial
- [ ] The sample data note is visible
- [ ] The summary shows ₹6,848.50, 8 expenses and Shopping
- [ ] The table lists 8 expenses, newest first, with formatted dates and right-aligned ₹ amounts
- [ ] The breakdown lists 7 categories, largest first, with Food at ₹1,230.50 and bars in proportion
- [ ] Temporarily emptying the sample list shows "No expenses yet.", ₹0.00 and no breakdown, without an error
- [ ] The name in the navbar links to `/profile` on every page, including at a 375px-wide window
- [ ] At 375px the sections are stacked and the page does not scroll sideways
- [ ] A name containing HTML is shown as text, and a very long name does not break the layout
- [ ] `profile.css` contains no hex colours
- [ ] Signing out from `/profile` works, and the landing, login, register, terms and privacy pages look unchanged when signed out
