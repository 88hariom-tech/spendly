"""Tests for .claude/specs/05-date-filter-for-profile-page.md."""

import re
import sqlite3
from contextlib import closing
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

import pytest
from flask import template_rendered

from database import db

INVALID_DATES = "Please enter valid dates."
WRONG_ORDER = "The From date must be on or before the To date."
NO_MATCHES = "No expenses in this date range."
NO_EXPENSES = "No expenses yet."
BREAKDOWN = "Spending by category"

# (date, amount, category, description), oldest first. These are the seeded
# expenses moved to a fixed month, so the spec's figures apply to them.
MARCH = [
    ("2026-03-02", 450.00, "Food", "Groceries"),
    ("2026-03-05", 120.00, "Transport", "Auto rickshaw"),
    ("2026-03-08", 1850.00, "Bills", "Electricity bill"),
    ("2026-03-11", 600.00, "Health", "Pharmacy"),
    ("2026-03-15", 499.00, "Entertainment", "Movie tickets"),
    ("2026-03-19", 2299.00, "Shopping", "New shoes"),
    ("2026-03-23", 250.00, "Other", "Birthday card and gift wrap"),
    ("2026-03-27", 780.50, "Food", "Dinner with friends"),
]
NEWEST_FIRST = [row[3] for row in reversed(MARCH)]


# ---------------------------------------------------------------- #
# Helpers                                                          #
# ---------------------------------------------------------------- #

class Element:
    def __init__(self, tag, attrs, parent):
        self.tag, self.attrs, self.parent = tag, dict(attrs), parent
        self.children = []

    @property
    def text(self):
        parts = [c if isinstance(c, str) else c.text for c in self.children]
        return " ".join(" ".join(parts).split())

    def walk(self):
        """Yield every element below this one, in document order."""
        for child in self.children:
            if isinstance(child, Element):
                yield child
                yield from child.walk()

    def find_all(self, *tags):
        return [element for element in self.walk() if element.tag in tags]


class TreeBuilder(HTMLParser):
    VOID = {"br", "hr", "img", "input", "link", "meta"}

    def __init__(self, html):
        super().__init__()
        self.root = self.current = Element("root", [], None)
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        element = Element(tag, attrs, self.current)
        self.current.children.append(element)
        if tag not in self.VOID:
            self.current = element

    def handle_endtag(self, tag):
        element = self.current
        while element is not None and element.tag != tag:
            element = element.parent
        if element is not None and element.parent is not None:
            self.current = element.parent

    def handle_data(self, data):
        self.current.children.append(data)


class Page:
    """A /profile response, with the template data that produced it."""

    def __init__(self, response, context):
        self.status = response.status_code
        self.location = response.headers.get("Location")
        self.html = response.get_data(as_text=True)
        self.context = context
        self.root = TreeBuilder(self.html).root
        self.text = self.root.text

    @property
    def rows(self):
        """The expense table: [date, description, category, amount] per row."""
        rows = [
            [cell.text for cell in row.find_all("td")]
            for row in self.root.find_all("tr")
        ]
        return [row for row in rows if row]

    @property
    def descriptions(self):
        return [row[1] for row in self.rows]

    @property
    def alerts(self):
        return [e.text for e in self.root.walk() if e.attrs.get("role") == "alert"]

    @property
    def clear_links(self):
        return [a.attrs["href"] for a in self.root.find_all("a") if a.text == "Clear"]

    @property
    def filter_form(self):
        """The form holding the "from" input."""
        forms = [
            form
            for form in self.root.find_all("form")
            if any(i.attrs.get("name") == "from" for i in form.find_all("input"))
        ]
        assert len(forms) == 1
        return forms[0]

    def input(self, name):
        inputs = [
            i for i in self.filter_form.find_all("input") if i.attrs.get("name") == name
        ]
        assert len(inputs) == 1
        return inputs[0]

    def value(self, name):
        return self.input(name).attrs.get("value") or ""


def visit(client, date_from=None, date_to=None, **extra):
    """GET /profile, leaving out any parameter that is None."""
    params = {"from": date_from, "to": date_to, **extra}
    params = {key: value for key, value in params.items() if value is not None}
    contexts = []

    def record(sender, template, context, **kwargs):
        if template.name == "profile.html":
            contexts.append(context)

    with template_rendered.connected_to(record, client.application):
        response = client.get("/profile", query_string=params)
    return Page(response, contexts[-1] if contexts else None)


def add_expenses(user_id, rows):
    with closing(db.get_db()) as conn, conn:
        conn.executemany(
            "INSERT INTO expenses (user_id, date, amount, category, description) "
            "VALUES (?, ?, ?, ?, ?)",
            [(user_id, *row) for row in rows],
        )


def sign_in(client, user_id):
    with client.session_transaction() as session:
        session["user_id"] = user_id


def database_rows():
    with closing(db.get_db()) as conn:
        return {
            table: [
                tuple(row)
                for row in conn.execute(f"SELECT * FROM {table} ORDER BY id")
            ]
            for table in ("users", "expenses")
        }


@pytest.fixture
def user_id(app):
    """A user with no expenses."""
    return db.create_user("Asha Rao", "asha@example.com", "password1")


@pytest.fixture
def other_id(app):
    """Another user, with one expense in the middle of March 2026."""
    other = db.create_user("Vikram Shah", "vikram@example.com", "password2")
    add_expenses(other, [("2026-03-10", 9999.00, "Travel", "Vikram's flight")])
    return other


@pytest.fixture
def march(user_id):
    """The user's id, after adding the MARCH expenses."""
    add_expenses(user_id, MARCH)
    return user_id


@pytest.fixture
def signed_in(client, march):
    """A client signed in as the user with the MARCH expenses."""
    sign_in(client, march)
    return client


@pytest.fixture
def new_user(client, user_id):
    """A client signed in as the user with no expenses."""
    sign_in(client, user_id)
    return client


# ---------------------------------------------------------------- #
# Sign-in rules and isolation                                      #
# ---------------------------------------------------------------- #

@pytest.mark.parametrize(
    "date_from, date_to",
    [
        (None, None),
        ("2026-03-05", None),
        (None, "2026-03-05"),
        ("2026-03-05", "2026-03-15"),
        ("abc", None),
        ("2026-03-15", "2026-03-05"),
    ],
)
def test_profile_redirects_signed_out_visitors_to_login(client, date_from, date_to):
    page = visit(client, date_from, date_to)
    assert page.status == 302
    assert page.location == "/login"


@pytest.mark.parametrize(
    "date_from, date_to",
    [(None, None), ("2026-03-05", "2026-03-15"), ("abc", None)],
)
def test_profile_never_shows_another_users_expenses(
    signed_in, other_id, date_from, date_to
):
    page = visit(signed_in, date_from, date_to)
    assert page.descriptions
    assert "flight" not in page.text
    assert "Travel" not in page.text
    assert "9,999.00" not in page.text


def test_profile_ignores_user_id_in_the_request(signed_in, other_id):
    page = visit(signed_in, user_id=other_id, id=other_id)
    assert page.status == 200
    assert page.descriptions == NEWEST_FIRST


def test_range_matching_only_another_users_expense_is_empty(signed_in, other_id):
    page = visit(signed_in, "2026-03-10", "2026-03-10")
    assert page.rows == []
    assert NO_MATCHES in page.text


# ---------------------------------------------------------------- #
# Unfiltered page                                                  #
# ---------------------------------------------------------------- #

@pytest.mark.parametrize(
    "date_from, date_to",
    [(None, None), ("", ""), ("", None), (None, ""), ("  ", "  ")],
)
def test_blank_or_missing_dates_show_all_expenses(signed_in, date_from, date_to):
    page = visit(signed_in, date_from, date_to)
    assert page.status == 200
    assert page.descriptions == NEWEST_FIRST
    assert page.context["filtered"] is False
    assert page.context["error"] is None
    assert page.alerts == []


def test_unfiltered_summary_covers_all_expenses(signed_in):
    page = visit(signed_in)
    assert page.context["summary"] == {
        "total": pytest.approx(6848.50),
        "count": 8,
        "top_category": "Shopping",
    }
    assert "₹6,848.50" in page.text


def test_unfiltered_page_has_blank_date_inputs(signed_in):
    page = visit(signed_in)
    assert (page.value("from"), page.value("to")) == ("", "")
    assert (page.context["date_from"], page.context["date_to"]) == ("", "")


def test_user_without_expenses_sees_empty_page(new_user):
    page = visit(new_user)
    assert page.status == 200
    assert NO_EXPENSES in page.text
    assert NO_MATCHES not in page.text
    assert "₹0.00" in page.text
    assert BREAKDOWN not in page.text
    assert page.rows == []


def test_expense_row_shows_date_description_category_and_amount(new_user, user_id):
    add_expenses(user_id, [("2026-12-07", 1234.5, "Food", "Lunch")])
    assert visit(new_user).rows == [["7 Dec 2026", "Lunch", "Food", "₹1,234.50"]]


def test_missing_description_is_shown_as_a_dash(new_user, user_id):
    add_expenses(user_id, [("2026-03-05", 10, "Food", None)])
    assert visit(new_user, "2026-03-05").descriptions == ["—"]


def test_same_day_expenses_are_listed_latest_added_first(new_user, user_id):
    add_expenses(
        user_id,
        [
            ("2026-03-05", 10, "Food", "first"),
            ("2026-03-06", 10, "Food", "next day"),
            ("2026-03-05", 10, "Food", "second"),
        ],
    )
    assert visit(new_user).descriptions == ["next day", "second", "first"]


# ---------------------------------------------------------------- #
# Filtering                                                        #
# ---------------------------------------------------------------- #

@pytest.mark.parametrize(
    "date_from, date_to, expected",
    [
        pytest.param(
            "2026-03-05",
            "2026-03-15",
            ["Movie tickets", "Pharmacy", "Electricity bill", "Auto rickshaw"],
            id="both-dates-inclusive",
        ),
        pytest.param(
            "2026-03-06",
            "2026-03-14",
            ["Pharmacy", "Electricity bill"],
            id="just-inside-both-dates",
        ),
        pytest.param(
            "2026-03-19",
            None,
            ["Dinner with friends", "Birthday card and gift wrap", "New shoes"],
            id="from-only",
        ),
        pytest.param(
            "2026-03-19",
            "",
            ["Dinner with friends", "Birthday card and gift wrap", "New shoes"],
            id="from-with-blank-to",
        ),
        pytest.param(
            None, "2026-03-05", ["Auto rickshaw", "Groceries"], id="to-only"
        ),
        pytest.param(
            "", "2026-03-05", ["Auto rickshaw", "Groceries"], id="to-with-blank-from"
        ),
        pytest.param(
            "2026-03-15", "2026-03-15", ["Movie tickets"], id="single-day"
        ),
        pytest.param(
            "0001-01-01", "9999-12-31", NEWEST_FIRST, id="widest-possible-range"
        ),
    ],
)
def test_filter_shows_only_expenses_in_range(signed_in, date_from, date_to, expected):
    page = visit(signed_in, date_from, date_to)
    assert page.status == 200
    assert page.descriptions == expected
    assert page.context["filtered"] is True
    assert page.context["error"] is None
    assert page.alerts == []


@pytest.mark.parametrize(
    "date_from, date_to, total, shown_total, count, top_category",
    [
        ("2026-03-05", "2026-03-15", 3069.00, "₹3,069.00", 4, "Bills"),
        ("2026-03-19", None, 3329.50, "₹3,329.50", 3, "Shopping"),
        (None, "2026-03-05", 570.00, "₹570.00", 2, "Food"),
    ],
)
def test_summary_covers_only_the_filtered_expenses(
    signed_in, date_from, date_to, total, shown_total, count, top_category
):
    page = visit(signed_in, date_from, date_to)
    assert page.context["summary"] == {
        "total": pytest.approx(total),
        "count": count,
        "top_category": top_category,
    }
    assert shown_total in page.text


def test_breakdown_covers_only_the_filtered_expenses(signed_in):
    page = visit(signed_in, "2026-03-05", "2026-03-15")
    assert BREAKDOWN in page.text
    assert page.context["categories"] == [
        {"name": name, "amount": amount, "percent": pytest.approx(amount / 3069 * 100)}
        for name, amount in [
            ("Bills", 1850),
            ("Health", 600),
            ("Entertainment", 499),
            ("Transport", 120),
        ]
    ]
    assert "Shopping" not in page.text


def test_filter_works_across_a_year_boundary(new_user, user_id):
    add_expenses(
        user_id,
        [
            ("2025-12-30", 10, "Food", "too early"),
            ("2025-12-31", 10, "Food", "new year's eve"),
            ("2026-01-01", 10, "Food", "new year's day"),
            ("2026-01-02", 10, "Food", "too late"),
        ],
    )
    page = visit(new_user, "2025-12-31", "2026-01-01")
    assert page.descriptions == ["new year's day", "new year's eve"]


def test_surrounding_spaces_are_trimmed_from_dates(signed_in):
    page = visit(signed_in, "  2026-03-05 ", " 2026-03-15  ")
    assert page.status == 200
    assert page.context["summary"]["count"] == 4


def test_leap_day_is_a_valid_date(new_user, user_id):
    add_expenses(user_id, [("2028-02-29", 10, "Food", "Leap lunch")])
    page = visit(new_user, "2028-02-29", "2028-02-29")
    assert page.status == 200
    assert page.descriptions == ["Leap lunch"]


def test_future_dates_are_allowed(new_user, user_id):
    add_expenses(user_id, [("9998-06-15", 10, "Food", "Far future")])
    page = visit(new_user, "9998-01-01", "9998-12-31")
    assert page.status == 200
    assert page.descriptions == ["Far future"]


def test_range_without_expenses_shows_empty_message(signed_in):
    page = visit(signed_in, "2026-04-01", "2026-04-30")
    assert page.status == 200
    assert NO_MATCHES in page.text
    assert NO_EXPENSES not in page.text
    assert "₹0.00" in page.text
    assert BREAKDOWN not in page.text
    assert page.rows == []
    assert page.alerts == []


# ---------------------------------------------------------------- #
# Validation                                                       #
# ---------------------------------------------------------------- #

@pytest.mark.parametrize("field", ["date_from", "date_to"])
@pytest.mark.parametrize(
    "value",
    [
        "abc",
        "2026-02-30",
        "2026-02-29",
        "2026-13-01",
        "2026-00-10",
        "2026-03-00",
        "20261205",
        "2026-W10-4",
        "2026-3-5",
        "05-03-2026",
        "2026/03/05",
        "2026-03",
        "2026-03-05T00:00:00",
        "2026-03-05' OR '1'='1",
    ],
)
def test_invalid_date_is_rejected_and_all_expenses_shown(signed_in, field, value):
    page = visit(signed_in, **{field: value})
    assert page.status == 400
    assert page.alerts == [INVALID_DATES]
    assert page.context["error"] == INVALID_DATES
    assert page.context["filtered"] is False
    assert page.descriptions == NEWEST_FIRST


@pytest.mark.parametrize(
    "date_from, date_to", [("2026-03-15", "abc"), ("abc", "2026-03-15")]
)
def test_valid_date_is_not_applied_when_the_other_is_invalid(
    signed_in, date_from, date_to
):
    page = visit(signed_in, date_from, date_to)
    assert page.status == 400
    assert page.alerts == [INVALID_DATES]
    assert page.descriptions == NEWEST_FIRST


@pytest.mark.parametrize(
    "date_from, date_to",
    [("2026-03-15", "2026-03-05"), ("2026-03-16", "2026-03-15")],
)
def test_from_after_to_is_rejected_and_all_expenses_shown(
    signed_in, date_from, date_to
):
    page = visit(signed_in, date_from, date_to)
    assert page.status == 400
    assert page.alerts == [WRONG_ORDER]
    assert page.context["error"] == WRONG_ORDER
    assert page.context["filtered"] is False
    assert page.descriptions == NEWEST_FIRST
    assert "₹6,848.50" in page.text


def test_error_without_any_expenses_shows_unfiltered_empty_message(new_user):
    page = visit(new_user, "abc")
    assert page.status == 400
    assert NO_EXPENSES in page.text
    assert NO_MATCHES not in page.text


# ---------------------------------------------------------------- #
# Filter form                                                      #
# ---------------------------------------------------------------- #

def test_filter_form_submits_to_profile_with_get(signed_in):
    form = visit(signed_in).filter_form
    assert form.attrs.get("method", "get").lower() == "get"
    assert form.attrs.get("action") == "/profile"
    assert "Apply" in [button.text for button in form.find_all("button")]


@pytest.mark.parametrize("name, label", [("from", "From"), ("to", "To")])
def test_filter_form_has_labelled_date_inputs(signed_in, name, label):
    page = visit(signed_in)
    field = page.input(name)
    assert field.attrs.get("type") == "date"
    labels = [
        element.text
        for element in page.filter_form.find_all("label")
        if element.attrs.get("for") == field.attrs.get("id")
        or field in element.find_all("input")
    ]
    assert labels == [label]


def test_filter_form_is_between_account_header_and_summary(signed_in):
    page = visit(signed_in)
    elements = list(page.root.walk())
    first_amount = next(
        element
        for element in elements
        if any(isinstance(c, str) and "₹" in c for c in element.children)
    )
    heading = page.root.find_all("h1")[0]
    positions = [elements.index(e) for e in (heading, page.filter_form, first_amount)]
    assert positions == sorted(positions)


@pytest.mark.parametrize(
    "date_from, date_to",
    [
        ("2026-03-05", "2026-03-15"),
        ("2026-03-05", ""),
        ("", "2026-03-15"),
        ("2026-03-15", "2026-03-05"),
        ("abc", "2026-03-15"),
        ("2026-03-05", "2026-02-30"),
    ],
)
def test_submitted_dates_are_put_back_in_the_form(signed_in, date_from, date_to):
    page = visit(signed_in, date_from, date_to)
    assert (page.value("from"), page.value("to")) == (date_from, date_to)
    assert page.context["date_from"] == date_from
    assert page.context["date_to"] == date_to


@pytest.mark.parametrize(
    "date_from, date_to",
    [
        ("2026-03-05", "2026-03-15"),
        ("2026-03-05", None),
        (None, "2026-03-15"),
        ("abc", None),
        ("2026-03-15", "2026-03-05"),
    ],
)
def test_clear_link_to_profile_is_shown_when_a_date_was_submitted(
    signed_in, date_from, date_to
):
    assert visit(signed_in, date_from, date_to).clear_links == ["/profile"]


@pytest.mark.parametrize("date_from, date_to", [(None, None), ("", ""), (" ", " ")])
def test_clear_link_is_hidden_when_dates_are_blank(signed_in, date_from, date_to):
    assert visit(signed_in, date_from, date_to).clear_links == []


def test_expense_table_heading_is_expenses(signed_in):
    page = visit(signed_in)
    elements = page.root.find_all("h1", "h2", "h3", "h4", "table")
    table = next(i for i, element in enumerate(elements) if element.tag == "table")
    assert elements[table - 1].text == "Expenses"
    assert "Recent expenses" not in page.text


# ---------------------------------------------------------------- #
# Escaping                                                         #
# ---------------------------------------------------------------- #

@pytest.mark.parametrize("field, name", [("date_from", "from"), ("date_to", "to")])
def test_html_in_a_submitted_date_is_escaped(signed_in, field, name):
    payload = '"><script>alert(1)</script>'
    page = visit(signed_in, **{field: payload})
    assert page.status == 400
    assert "<script>alert(1)" not in page.html
    assert page.value(name) == payload


def test_html_in_an_expense_is_escaped(new_user, user_id):
    payload = "<script>alert(1)</script>"
    add_expenses(user_id, [("2026-03-05", 10, payload, payload)])
    page = visit(new_user)
    assert payload not in page.html
    assert page.rows[0][1:3] == [payload, payload]


# ---------------------------------------------------------------- #
# No stored state or database changes                              #
# ---------------------------------------------------------------- #

def test_filter_is_not_remembered_by_the_next_visit(signed_in):
    assert visit(signed_in, "2026-03-15", "2026-03-15").descriptions == [
        "Movie tickets"
    ]
    page = visit(signed_in)
    assert page.descriptions == NEWEST_FIRST
    assert (page.value("from"), page.value("to")) == ("", "")


@pytest.mark.parametrize(
    "date_from, date_to", [("2026-03-05", "2026-03-15"), ("abc", None)]
)
def test_filter_is_not_stored_in_the_session(signed_in, march, date_from, date_to):
    visit(signed_in, date_from, date_to)
    with signed_in.session_transaction() as session:
        assert dict(session) == {"user_id": march}


def test_reloading_a_filtered_page_gives_the_same_result(signed_in):
    first = visit(signed_in, "2026-03-05", "2026-03-15")
    second = visit(signed_in, "2026-03-05", "2026-03-15")
    assert first.context["summary"]["count"] == 4
    assert (second.status, second.html) == (first.status, first.html)


@pytest.mark.parametrize(
    "date_from, date_to",
    [
        (None, None),
        ("2026-03-05", "2026-03-15"),
        ("2026-04-01", None),
        ("abc", None),
        ("2026-03-15", "2026-03-05"),
        ("2026-03-05'; DELETE FROM expenses; --", None),
    ],
)
def test_viewing_profile_does_not_change_the_database(
    signed_in, other_id, date_from, date_to
):
    before = database_rows()
    visit(signed_in, date_from, date_to)
    assert database_rows() == before


def test_profile_rejects_post(signed_in):
    before = database_rows()
    response = signed_in.post("/profile", data={"from": "2026-03-05"})
    assert response.status_code == 405
    assert database_rows() == before


# ---------------------------------------------------------------- #
# get_expenses()                                                   #
# ---------------------------------------------------------------- #

def test_get_expenses_returns_dicts_with_the_documented_fields(user_id):
    add_expenses(user_id, [("2026-03-05", 120.5, "Transport", "Auto rickshaw")])
    expenses = db.get_expenses(user_id)
    assert type(expenses) is list
    assert len(expenses) == 1
    expense = expenses[0]
    assert type(expense) is dict
    assert type(expense["date"]) is date
    assert expense["date"] == date(2026, 3, 5)
    assert expense["description"] == "Auto rickshaw"
    assert expense["category"] == "Transport"
    assert expense["amount"] == 120.5


def test_get_expenses_returns_none_for_a_missing_description(user_id):
    add_expenses(user_id, [("2026-03-05", 10, "Food", None)])
    assert db.get_expenses(user_id)[0]["description"] is None


def test_get_expenses_orders_by_date_then_id_newest_first(user_id):
    add_expenses(
        user_id,
        [
            ("2026-03-05", 10, "Food", "first"),
            ("2026-03-06", 10, "Food", "next day"),
            ("2026-03-05", 10, "Food", "second"),
            ("2026-03-04", 10, "Food", "day before"),
        ],
    )
    descriptions = [expense["description"] for expense in db.get_expenses(user_id)]
    assert descriptions == ["next day", "second", "first", "day before"]


@pytest.mark.parametrize(
    "limits, days",
    [
        ({}, [27, 23, 19, 15, 11, 8, 5, 2]),
        ({"start": None, "end": None}, [27, 23, 19, 15, 11, 8, 5, 2]),
        ({"start": date(2026, 3, 19)}, [27, 23, 19]),
        ({"end": date(2026, 3, 5)}, [5, 2]),
        ({"start": date(2026, 3, 5), "end": date(2026, 3, 15)}, [15, 11, 8, 5]),
        ({"start": date(2026, 3, 15), "end": date(2026, 3, 15)}, [15]),
        ({"start": date(2026, 4, 1)}, []),
    ],
)
def test_get_expenses_applies_inclusive_limits(march, limits, days):
    assert [e["date"].day for e in db.get_expenses(march, **limits)] == days


def test_get_expenses_accepts_limits_by_position(march):
    expenses = db.get_expenses(march, date(2026, 3, 8), date(2026, 3, 11))
    assert [e["description"] for e in expenses] == ["Pharmacy", "Electricity bill"]


@pytest.mark.parametrize(
    "limits", [{}, {"start": date(2026, 3, 1)}, {"end": date(2026, 3, 31)}]
)
def test_get_expenses_returns_only_the_given_users_expenses(march, other_id, limits):
    assert len(db.get_expenses(march, **limits)) == 8
    assert [e["description"] for e in db.get_expenses(other_id, **limits)] == [
        "Vikram's flight"
    ]


def test_get_expenses_returns_empty_list_for_user_without_expenses(user_id, other_id):
    assert db.get_expenses(user_id) == []


def test_get_expenses_returns_empty_list_for_unknown_user(march):
    assert db.get_expenses(march + 1000) == []


def test_get_expenses_does_not_change_the_database(march):
    before = database_rows()
    db.get_expenses(march, date(2026, 3, 5), date(2026, 3, 15))
    assert database_rows() == before


def test_get_expenses_closes_its_connection(march, monkeypatch):
    connections = []
    open_connection = db.get_db

    def tracked_get_db():
        connections.append(open_connection())
        return connections[-1]

    monkeypatch.setattr(db, "get_db", tracked_get_db)
    db.get_expenses(march)
    assert connections
    for conn in connections:
        with pytest.raises(sqlite3.ProgrammingError, match="closed"):
            conn.execute("SELECT 1")


# ---------------------------------------------------------------- #
# Definition of done: demo account and project rules               #
# ---------------------------------------------------------------- #

@pytest.fixture
def demo_month(client):
    """Seed the demo data, sign in through the form and return its YYYY-MM."""
    db.seed_db()
    response = client.post(
        "/login", data={"email": "demo@spendly.com", "password": "demo123"}
    )
    assert response.status_code == 302
    with closing(db.get_db()) as conn:
        return conn.execute("SELECT MIN(date) FROM expenses").fetchone()[0][:7]


@pytest.mark.parametrize(
    "from_day, to_day, count, total, top_category",
    [
        (None, None, 8, "₹6,848.50", "Shopping"),
        ("05", "15", 4, "₹3,069.00", "Bills"),
        ("19", None, 3, "₹3,329.50", "Shopping"),
        (None, "05", 2, "₹570.00", "Food"),
        ("15", "15", 1, "₹499.00", "Entertainment"),
    ],
)
def test_demo_account_shows_the_figures_in_the_spec(
    client, demo_month, from_day, to_day, count, total, top_category
):
    page = visit(
        client,
        from_day and f"{demo_month}-{from_day}",
        to_day and f"{demo_month}-{to_day}",
    )
    assert page.status == 200
    assert len(page.rows) == count
    assert total in page.text
    assert page.context["summary"]["top_category"] == top_category


def test_newly_registered_account_does_not_see_demo_expenses(client):
    db.seed_db()
    account = {"name": "Asha", "email": "asha@example.com", "password": "password1"}
    client.post("/register", data=account)
    client.post("/login", data=account)
    page = visit(client)
    assert page.status == 200
    assert NO_EXPENSES in page.text
    assert "₹0.00" in page.text
    assert BREAKDOWN not in page.text
    assert page.rows == []


def test_sample_expenses_constant_is_removed():
    import app as app_module

    assert not hasattr(app_module, "SAMPLE_EXPENSES")


def test_profile_css_contains_no_hex_colours():
    path = Path(__file__).resolve().parent.parent / "static" / "css" / "profile.css"
    css = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.DOTALL)
    # Only look inside declarations, so that id selectors don't count.
    assert re.findall(r":[^;{}]*(#[0-9a-fA-F]{3,8})\b[^;{}]*[;}]", css) == []
