import os
import sqlite3
from datetime import date, datetime, timedelta
from functools import wraps

from flask import Flask, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database import queries
from database.db import (
    create_user,
    get_db,
    get_user_by_email,
    get_user_by_id,
    init_db,
    seed_db,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")

with app.app_context():
    init_db()
    seed_db()


# ------------------------------------------------------------------ #
# Auth helpers                                                        #
# ------------------------------------------------------------------ #

@app.before_request
def load_current_user():
    user_id = session.get("user_id")
    g.user = get_user_by_id(user_id) if user_id is not None else None
    if user_id is not None and g.user is None:
        session.clear()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


# ------------------------------------------------------------------ #
# Template filters                                                    #
# ------------------------------------------------------------------ #

@app.template_filter("inr")
def inr(value):
    return "₹{:,.2f}".format(value)


@app.template_filter("pretty_date")
def pretty_date(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime("%d %b %Y")
    except (TypeError, ValueError):
        return value


# ------------------------------------------------------------------ #
# Date filter helpers                                                 #
# ------------------------------------------------------------------ #

def _parse_iso_date(value):
    """Return (date or None, is_invalid). An empty value means no bound."""
    if not value:
        return None, False
    try:
        return datetime.strptime(value, "%Y-%m-%d").date(), False
    except ValueError:
        return None, True


def _date_presets(today):
    first_of_month = today.replace(day=1)
    last_of_prev = first_of_month - timedelta(days=1)
    first_of_prev = last_of_prev.replace(day=1)
    first_of_3_months = (first_of_prev - timedelta(days=1)).replace(day=1)

    ranges = [
        ("this_month", "This month", first_of_month, today),
        ("last_month", "Last month", first_of_prev, last_of_prev),
        ("last_3_months", "Last 3 months", first_of_3_months, today),
        ("all_time", "All time", None, None),
    ]
    presets = []
    for key, label, start, end in ranges:
        start = start.isoformat() if start else None
        end = end.isoformat() if end else None
        url = url_for("profile", **{"from": start, "to": end}) if start else url_for("profile")
        presets.append({"key": key, "label": label, "from": start, "to": end, "url": url})
    return presets


def _range_label(date_from, date_to):
    if date_from and date_to:
        return f"{pretty_date(date_from)} – {pretty_date(date_to)}"
    if date_from:
        return f"Since {pretty_date(date_from)}"
    if date_to:
        return f"Up to {pretty_date(date_to)}"
    return "Across all expenses"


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

    error = None
    if not name or not email or not password:
        error = "All fields are required."
    elif "@" not in email or "." not in email.split("@", 1)[1]:
        error = "Please enter a valid email address."
    elif len(password) < 8:
        error = "Password must be at least 8 characters."
    elif get_user_by_email(email) is not None:
        error = "An account with this email already exists."

    if error is None:
        try:
            create_user(name, email, password)
        except sqlite3.IntegrityError:
            error = "An account with this email already exists."

    if error:
        return render_template("register.html", error=error, name=name, email=email)

    flash("Account created! Please sign in.", "success")
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("profile"))

    if request.method == "GET":
        return render_template("login.html")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    user = None
    error = None
    if not email or not password:
        error = "Please enter your email and password."
    else:
        user = get_user_by_email(email)
        if user is None or not check_password_hash(user["password_hash"], password):
            error = "Invalid email or password."

    if error:
        return render_template("login.html", error=error, email=email)

    session.clear()
    session["user_id"] = user["id"]
    flash(f"Welcome back, {user['name']}!", "success")
    return redirect(url_for("profile"))


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("login"))


@app.route("/profile")
@login_required
def profile():
    uid = g.user["id"]
    user = queries.get_user_by_id(uid)

    start, start_invalid = _parse_iso_date(request.args.get("from", "").strip())
    end, end_invalid = _parse_iso_date(request.args.get("to", "").strip())

    error = None
    if start_invalid or end_invalid:
        error = "Please enter dates as YYYY-MM-DD."
    elif start and end and start > end:
        error = "Start date must be on or before end date."
        start = end = None

    date_from = start.isoformat() if start else None
    date_to = end.isoformat() if end else None
    is_filtered = bool(date_from or date_to)

    expenses = queries.get_recent_transactions(uid, date_from=date_from, date_to=date_to)

    stats = queries.get_summary_stats(uid, date_from=date_from, date_to=date_to)
    summary = {
        "total": stats["total_spent"],
        "count": stats["transaction_count"],
        "top_category": stats["top_category"],
    }

    categories = [
        {"name": c["name"], "total": c["amount"], "percent": c["pct"]}
        for c in queries.get_category_breakdown(uid, date_from=date_from, date_to=date_to)
    ]

    if is_filtered:
        has_any_expenses = queries.get_summary_stats(uid)["transaction_count"] > 0
    else:
        has_any_expenses = stats["transaction_count"] > 0

    presets = _date_presets(date.today())
    active_preset = next(
        (p["key"] for p in presets if p["from"] == date_from and p["to"] == date_to),
        None,
    )

    filters = {
        "from": date_from or "",
        "to": date_to or "",
        "error": error,
        "active_preset": active_preset,
        "range_label": _range_label(date_from, date_to),
        "is_filtered": is_filtered,
    }

    return render_template(
        "profile.html",
        user=user,
        summary=summary,
        expenses=expenses,
        categories=categories,
        filters=filters,
        presets=presets,
        has_any_expenses=has_any_expenses,
    )


@app.route("/expenses/add")
@login_required
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
@login_required
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
@login_required
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)
