import pytest

import database.db as db
from database import queries


# ------------------------------------------------------------------ #
# User info                                                           #
# ------------------------------------------------------------------ #

def test_get_user_by_id_valid(seed_user_id):
    user = queries.get_user_by_id(seed_user_id)
    assert user["name"] == "Demo User"
    assert user["email"] == "demo@spendly.com"
    assert len(user["member_since"].split()) == 2  # e.g. "October 2026"


def test_get_user_by_id_missing(app):
    assert queries.get_user_by_id(99999) is None


def test_profile_requires_login(client):
    resp = client.get("/profile")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_profile_shows_real_user(logged_in_client):
    resp = logged_in_client.get("/profile")
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "Demo User" in body
    assert "demo@spendly.com" in body
    assert "₹" in body


def test_transactions_seed_user_newest_first(seed_user_id):
    txns = queries.get_recent_transactions(seed_user_id)
    assert len(txns) == 8
    dates = [t["date"] for t in txns]
    assert dates == sorted(dates, reverse=True)
    for t in txns:
        for key in ("date", "description", "category", "amount"):
            assert key in t


def test_transactions_empty_user(empty_user_id):
    assert queries.get_recent_transactions(empty_user_id) == []


def test_transactions_limit_respected(seed_user_id):
    assert len(queries.get_recent_transactions(seed_user_id, limit=3)) == 3


def test_transactions_profile_route(logged_in_client):
    resp = logged_in_client.get("/profile")
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    for desc in (
        "Groceries", "Metro card recharge", "Electricity bill", "Pharmacy",
        "Movie and dinner", "New shoes", "Gift", "Lunch with friends",
    ):
        assert desc in body
    assert body.index("Lunch with friends") < body.index("Groceries")


def test_summary_seed_user(seed_user_id):
    stats = queries.get_summary_stats(seed_user_id)
    assert stats["total_spent"] == pytest.approx(7029.25)
    assert stats["transaction_count"] == 8
    assert stats["top_category"] == "Shopping"


def test_summary_empty_user(empty_user_id):
    assert queries.get_summary_stats(empty_user_id) == {
        "total_spent": 0,
        "transaction_count": 0,
        "top_category": "—",
    }


def test_summary_profile_route(logged_in_client):
    resp = logged_in_client.get("/profile")
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "₹7,029.25" in body
    assert "Shopping" in body


def test_summary_profile_route_empty_user(client, empty_user_id):
    with client.session_transaction() as sess:
        sess["user_id"] = empty_user_id
    resp = client.get("/profile")
    assert resp.status_code == 200
    assert "₹0.00" in resp.get_data(as_text=True)


def test_categories_seed_user_breakdown(seed_user_id):
    cats = queries.get_category_breakdown(seed_user_id)
    assert len(cats) == 7
    amounts = [c["amount"] for c in cats]
    assert amounts == sorted(amounts, reverse=True)
    assert cats[0]["name"] == "Shopping"
    food = next(c for c in cats if c["name"] == "Food")
    assert food["amount"] == pytest.approx(660.75)
    assert all(isinstance(c["pct"], int) for c in cats)
    assert sum(c["pct"] for c in cats) == 100


def test_categories_empty_user(empty_user_id):
    assert queries.get_category_breakdown(empty_user_id) == []


def test_categories_rounding_remainder(app):
    uid = db.create_user("Round User", "round@spendly.com", "password123")
    conn = db.get_db()
    try:
        for cat in ("Food", "Bills", "Health"):
            conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) "
                "VALUES (?, ?, ?, ?, ?)",
                (uid, 10.0, cat, "2026-10-01", "test"),
            )
        conn.commit()
    finally:
        conn.close()

    cats = queries.get_category_breakdown(uid)
    pcts = [c["pct"] for c in cats]
    assert sum(pcts) == 100
    assert pcts[0] == 34
    assert pcts[1:] == [33, 33]


def test_categories_shown_on_profile(logged_in_client):
    resp = logged_in_client.get("/profile")
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    for name in ("Shopping", "Bills", "Entertainment", "Food", "Health", "Other", "Transport"):
        assert name in body
