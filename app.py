import os
import re
import secrets
import sqlite3
from datetime import date

from flask import Flask, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database.db import (
    create_user,
    get_db,
    get_user_by_email,
    get_user_by_id,
    init_db,
    seed_db,
)

app = Flask(__name__)
# The random fallback signs everyone out whenever the server restarts.
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# name@domain.tld, with no spaces
EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s.]+(\.[^@\s.]+)+")
MIN_PASSWORD_LENGTH = 8

# Shown on the profile page until it reads the user's own expenses.
SAMPLE_EXPENSES = [
    {"date": day, "description": description, "category": category, "amount": amount}
    for day, amount, category, description in [
        (date(2026, 12, 2), 450.00, "Food", "Groceries"),
        (date(2026, 12, 5), 120.00, "Transport", "Auto rickshaw"),
        (date(2026, 12, 8), 1850.00, "Bills", "Electricity bill"),
        (date(2026, 12, 11), 600.00, "Health", "Pharmacy"),
        (date(2026, 12, 15), 499.00, "Entertainment", "Movie tickets"),
        (date(2026, 12, 19), 2299.00, "Shopping", "New shoes"),
        (date(2026, 12, 23), 250.00, "Other", "Birthday card and gift wrap"),
        (date(2026, 12, 27), 780.50, "Food", "Dinner with friends"),
    ]
]

with app.app_context():
    init_db()
    seed_db()


@app.before_request
def load_user():
    """Set g.user to the signed-in user's row, or None."""
    g.user = None
    if request.endpoint == "static" or "user_id" not in session:
        return
    g.user = get_user_by_id(session["user_id"])
    if g.user is None:
        session.clear()


def summarise_expenses(expenses):
    """Return (summary, categories) for the profile page, largest category first."""
    total = sum(expense["amount"] for expense in expenses)

    amounts = {}
    for expense in expenses:
        category = expense["category"]
        amounts[category] = amounts.get(category, 0) + expense["amount"]

    categories = [
        {"name": name, "amount": amount, "percent": amount / total * 100 if total else 0}
        for name, amount in sorted(
            amounts.items(), key=lambda item: item[1], reverse=True
        )
    ]
    summary = {
        "total": total,
        "count": len(expenses),
        "top_category": categories[0]["name"] if categories else None,
    }
    return summary, categories


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("profile"))
    if request.method == "GET":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    def form_error(message, status):
        page = render_template("register.html", error=message, name=name, email=email)
        return page, status

    if not name:
        return form_error("Please enter your name.", 400)
    if not EMAIL_PATTERN.fullmatch(email):
        return form_error("Please enter a valid email address.", 400)
    if len(password) < MIN_PASSWORD_LENGTH:
        return form_error(
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters.", 400
        )

    try:
        create_user(name, email, password)
    except sqlite3.IntegrityError:
        return form_error("An account with this email already exists.", 409)

    return redirect(url_for("login", registered=1))


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("profile"))
    if request.method == "GET":
        return render_template("login.html")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not email or not password:
        error = "Please enter your email and password."
        return render_template("login.html", error=error, email=email), 400

    user = get_user_by_email(email)
    if user is None or not check_password_hash(user["password_hash"], password):
        error = "Incorrect email or password."
        return render_template("login.html", error=error, email=email), 401

    session.clear()
    session["user_id"] = user["id"]
    return redirect(url_for("profile"))


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("landing"))


@app.route("/profile")
def profile():
    if g.user is None:
        return redirect(url_for("login"))

    expenses = sorted(
        SAMPLE_EXPENSES, key=lambda expense: expense["date"], reverse=True
    )
    summary, categories = summarise_expenses(expenses)
    return render_template(
        "profile.html", expenses=expenses, summary=summary, categories=categories
    )


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/expenses/add")
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)
