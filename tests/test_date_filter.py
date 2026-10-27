from datetime import date, timedelta

import pytest

import database.db as db
from database import queries


# ------------------------------------------------------------------ #
# Helpers                                                             #
# ------------------------------------------------------------------ #

def day(n):
    """ISO date string for day n of the current month."""
    return date.today().replace(day=n).isoformat()


def insert_expense(user_id, amount, category, iso_date, description):
    conn = db.get_db()
    try:
        conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, amount, category, iso_date, description),
        )
        conn.commit()
    finally:
        conn.close()


def login_as(client, user_id):
    with client.session_transaction() as sess:
        sess["user_id"] = user_id


# ------------------------------------------------------------------ #
# Unit tests: get_summary_stats                                       #
# ------------------------------------------------------------------ #

class TestSummaryStatsFilter:
    def test_range_subset_counts_only_in_range(self, seed_user_id):
        stats = queries.get_summary_stats(
            seed_user_id, date_from=day(1), date_to=day(10)
        )
        assert stats["total_spent"] == pytest.approx(3020.50)
        assert stats["transaction_count"] == 4
        assert stats["top_category"] == "Bills"

    def test_range_with_no_expenses_returns_zeros(self, seed_user_id):
        stats = queries.get_summary_stats(
            seed_user_id, date_from="2000-01-01", date_to="2000-01-31"
        )
        assert stats["total_spent"] == 0
        assert stats["transaction_count"] == 0
        assert stats["top_category"] == "—"

    def test_only_date_from_includes_on_and_after(self, seed_user_id):
        stats = queries.get_summary_stats(seed_user_id, date_from=day(15))
        # days 15 (2499.00), 20 (300.00), 24 (210.75)
        assert stats["total_spent"] == pytest.approx(3009.75)
        assert stats["transaction_count"] == 3
        assert stats["top_category"] == "Shopping"

    def test_only_date_to_includes_on_and_before(self, seed_user_id):
        stats = queries.get_summary_stats(seed_user_id, date_to=day(5))
        # days 2 (450.00), 4 (120.50), 5 (1800.00)
        assert stats["total_spent"] == pytest.approx(2370.50)
        assert stats["transaction_count"] == 3
        assert stats["top_category"] == "Bills"

    def test_single_day_range_is_inclusive(self, seed_user_id):
        stats = queries.get_summary_stats(
            seed_user_id, date_from=day(12), date_to=day(12)
        )
        assert stats["total_spent"] == pytest.approx(999.00)
        assert stats["transaction_count"] == 1
        assert stats["top_category"] == "Entertainment"

    def test_single_day_without_expenses_is_empty(self, seed_user_id):
        stats = queries.get_summary_stats(
            seed_user_id, date_from=day(3), date_to=day(3)
        )
        assert stats["transaction_count"] == 0

    def test_no_date_args_matches_all_time(self, seed_user_id):
        stats = queries.get_summary_stats(seed_user_id)
        assert stats["total_spent"] == pytest.approx(7029.25)
        assert stats["transaction_count"] == 8
        assert stats["top_category"] == "Shopping"

    def test_explicit_none_matches_no_args(self, seed_user_id):
        assert queries.get_summary_stats(
            seed_user_id, date_from=None, date_to=None
        ) == queries.get_summary_stats(seed_user_id)

    def test_empty_user_filtered_returns_zeros(self, empty_user_id):
        assert queries.get_summary_stats(
            empty_user_id, date_from=day(1), date_to=day(28)
        ) == {"total_spent": 0, "transaction_count": 0, "top_category": "—"}


# ------------------------------------------------------------------ #
# Unit tests: get_recent_transactions                                 #
# ------------------------------------------------------------------ #

class TestRecentTransactionsFilter:
    def test_range_returns_only_in_range_newest_first(self, seed_user_id):
        txns = queries.get_recent_transactions(
            seed_user_id, date_from=day(1), date_to=day(10)
        )
        dates = [t["date"] for t in txns]
        assert len(txns) == 4
        assert dates == sorted(dates, reverse=True)
        assert all(day(1) <= d <= day(10) for d in dates)
        assert {t["category"] for t in txns} == {
            "Food", "Transport", "Bills", "Health"
        }

    def test_single_day_range_is_inclusive(self, seed_user_id):
        txns = queries.get_recent_transactions(
            seed_user_id, date_from=day(15), date_to=day(15)
        )
        assert len(txns) == 1
        assert txns[0]["date"] == day(15)
        assert txns[0]["category"] == "Shopping"

    def test_only_date_from(self, seed_user_id):
        txns = queries.get_recent_transactions(seed_user_id, date_from=day(20))
        assert [t["date"] for t in txns] == [day(24), day(20)]

    def test_only_date_to(self, seed_user_id):
        txns = queries.get_recent_transactions(seed_user_id, date_to=day(4))
        assert [t["date"] for t in txns] == [day(4), day(2)]

    def test_range_with_no_expenses_returns_empty_list(self, seed_user_id):
        assert queries.get_recent_transactions(
            seed_user_id, date_from="2000-01-01", date_to="2000-01-31"
        ) == []

    def test_limit_still_applies_with_range(self, seed_user_id):
        txns = queries.get_recent_transactions(
            seed_user_id, limit=2, date_from=day(1), date_to=day(10)
        )
        assert [t["date"] for t in txns] == [day(8), day(5)]

    def test_no_date_args_matches_all_time(self, seed_user_id):
        txns = queries.get_recent_transactions(seed_user_id)
        assert len(txns) == 8
        dates = [t["date"] for t in txns]
        assert dates == sorted(dates, reverse=True)


# ------------------------------------------------------------------ #
# Unit tests: get_category_breakdown                                  #
# ------------------------------------------------------------------ #

class TestCategoryBreakdownFilter:
    def test_range_returns_only_in_range_categories(self, seed_user_id):
        cats = queries.get_category_breakdown(
            seed_user_id, date_from=day(1), date_to=day(10)
        )
        names = {c["name"] for c in cats}
        assert names == {"Food", "Transport", "Bills", "Health"}
        assert cats[0]["name"] == "Bills"
        food = next(c for c in cats if c["name"] == "Food")
        assert food["amount"] == pytest.approx(450.00)

    def test_pct_are_ints_summing_to_100(self, seed_user_id):
        cats = queries.get_category_breakdown(
            seed_user_id, date_from=day(1), date_to=day(10)
        )
        assert all(isinstance(c["pct"], int) for c in cats)
        assert sum(c["pct"] for c in cats) == 100

    def test_amounts_sorted_descending(self, seed_user_id):
        cats = queries.get_category_breakdown(
            seed_user_id, date_from=day(1), date_to=day(24)
        )
        amounts = [c["amount"] for c in cats]
        assert amounts == sorted(amounts, reverse=True)

    def test_single_day_range_is_inclusive(self, seed_user_id):
        cats = queries.get_category_breakdown(
            seed_user_id, date_from=day(8), date_to=day(8)
        )
        assert len(cats) == 1
        assert cats[0]["name"] == "Health"
        assert cats[0]["amount"] == pytest.approx(650.00)
        assert cats[0]["pct"] == 100

    def test_range_with_no_expenses_returns_empty_list(self, seed_user_id):
        assert queries.get_category_breakdown(
            seed_user_id, date_from="2000-01-01", date_to="2000-01-31"
        ) == []

    def test_only_date_from_pct_sum_100(self, seed_user_id):
        cats = queries.get_category_breakdown(seed_user_id, date_from=day(12))
        assert {c["name"] for c in cats} == {
            "Entertainment", "Shopping", "Other", "Food"
        }
        assert sum(c["pct"] for c in cats) == 100

    def test_no_date_args_matches_all_time(self, seed_user_id):
        cats = queries.get_category_breakdown(seed_user_id)
        assert len(cats) == 7
        assert cats[0]["name"] == "Shopping"
        assert sum(c["pct"] for c in cats) == 100


# ------------------------------------------------------------------ #
# Unit tests: user isolation                                          #
# ------------------------------------------------------------------ #

class TestFilterUserIsolation:
    def test_helpers_exclude_other_users_in_range(self, seed_user_id, empty_user_id):
        insert_expense(empty_user_id, 77777.0, "Food", day(3), "OtherUserSecret")

        stats = queries.get_summary_stats(
            seed_user_id, date_from=day(1), date_to=day(10)
        )
        txns = queries.get_recent_transactions(
            seed_user_id, date_from=day(1), date_to=day(10)
        )
        cats = queries.get_category_breakdown(
            seed_user_id, date_from=day(1), date_to=day(10)
        )
        assert stats["total_spent"] == pytest.approx(3020.50)
        assert stats["transaction_count"] == 4
        assert all(t["description"] != "OtherUserSecret" for t in txns)
        food = next(c for c in cats if c["name"] == "Food")
        assert food["amount"] == pytest.approx(450.00)

    def test_other_user_sees_only_own_expenses_in_range(
        self, seed_user_id, empty_user_id
    ):
        insert_expense(empty_user_id, 50.0, "Food", day(3), "Mine")
        stats = queries.get_summary_stats(
            empty_user_id, date_from=day(1), date_to=day(10)
        )
        assert stats["total_spent"] == pytest.approx(50.0)
        assert stats["transaction_count"] == 1


# ------------------------------------------------------------------ #
# Route tests                                                         #
# ------------------------------------------------------------------ #

class TestProfileDateFilterRoute:
    def test_unauthenticated_with_range_redirects_to_login(self, client):
        resp = client.get(f"/profile?from={day(1)}&to={day(10)}")
        assert resp.status_code == 302
        assert "/login" in resp.headers["Location"]

    def test_no_params_shows_all_time(self, logged_in_client):
        resp = logged_in_client.get("/profile")
        assert resp.status_code == 200
        body = resp.get_data(as_text=True)
        assert "₹7,029.25" in body
        assert "Shopping" in body
        assert "filter-error" not in body

    def test_valid_range_shows_filtered_data(self, logged_in_client):
        resp = logged_in_client.get(f"/profile?from={day(1)}&to={day(10)}")
        assert resp.status_code == 200
        body = resp.get_data(as_text=True)
        assert "₹3,020.50" in body
        assert "₹7,029.25" not in body
        assert "Bills" in body
        assert "filter-error" not in body

    def test_valid_range_lists_only_in_range_transactions(self, logged_in_client):
        resp = logged_in_client.get(f"/profile?from={day(1)}&to={day(10)}")
        body = resp.get_data(as_text=True)
        for desc in ("Groceries", "Metro card recharge", "Electricity bill", "Pharmacy"):
            assert desc in body, f"{desc} should be in range"
        for desc in ("Movie and dinner", "New shoes", "Gift", "Lunch with friends"):
            assert desc not in body, f"{desc} should be out of range"

    def test_valid_range_excludes_out_of_range_category(self, logged_in_client):
        resp = logged_in_client.get(f"/profile?from={day(1)}&to={day(10)}")
        body = resp.get_data(as_text=True)
        assert "Shopping" not in body
        assert "Entertainment" not in body

    def test_date_inputs_prefilled_with_active_range(self, logged_in_client):
        resp = logged_in_client.get(f"/profile?from={day(1)}&to={day(10)}")
        body = resp.get_data(as_text=True)
        assert 'name="from"' in body
        assert 'name="to"' in body
        assert f'value="{day(1)}"' in body
        assert f'value="{day(10)}"' in body

    def test_filter_bar_controls_present(self, logged_in_client):
        body = logged_in_client.get("/profile").get_data(as_text=True)
        assert 'type="date"' in body
        assert "Apply" in body
        assert "Clear" in body
        for preset in ("This month", "Last month", "Last 3 months", "All time"):
            assert preset in body, f"Missing preset link: {preset}"

    def test_only_from_param_filters_lower_bound(self, logged_in_client):
        resp = logged_in_client.get(f"/profile?from={day(15)}")
        assert resp.status_code == 200
        body = resp.get_data(as_text=True)
        assert "₹3,009.75" in body

    def test_only_to_param_filters_upper_bound(self, logged_in_client):
        resp = logged_in_client.get(f"/profile?to={day(5)}")
        assert resp.status_code == 200
        body = resp.get_data(as_text=True)
        assert "₹2,370.50" in body

    def test_empty_params_treated_as_no_limit(self, logged_in_client):
        resp = logged_in_client.get("/profile?from=&to=")
        assert resp.status_code == 200
        body = resp.get_data(as_text=True)
        assert "₹7,029.25" in body
        assert "filter-error" not in body

    def test_single_day_range_inclusive(self, logged_in_client):
        resp = logged_in_client.get(f"/profile?from={day(12)}&to={day(12)}")
        assert resp.status_code == 200
        body = resp.get_data(as_text=True)
        assert "₹999.00" in body
        assert "Movie and dinner" in body

    # ---- invalid input ------------------------------------------------

    @pytest.mark.parametrize("query", [
        "from=not-a-date",
        "to=not-a-date",
        "from=2026-13-45",
        "from=2026-02-30",
        "from=10/05/2026",
        "from=abc&to=def",
    ])
    def test_invalid_date_shows_error_not_500(self, logged_in_client, query):
        resp = logged_in_client.get(f"/profile?{query}")
        assert resp.status_code == 200, f"{query} must not error"
        body = resp.get_data(as_text=True)
        assert "filter-error" in body, "Expected inline error element"
        assert "₹7,029.25" in body, "Invalid input should fall back to all-time"

    def test_reversed_range_shows_error_and_all_time(self, logged_in_client):
        resp = logged_in_client.get(f"/profile?from={day(10)}&to={day(1)}")
        assert resp.status_code == 200
        body = resp.get_data(as_text=True)
        assert "filter-error" in body
        assert "₹7,029.25" in body
        assert "₹3,020.50" not in body

    def test_sql_injection_value_treated_as_invalid(
        self, logged_in_client, empty_user_id
    ):
        insert_expense(empty_user_id, 88888.0, "Food", day(3), "OtherUserSecret")
        resp = logged_in_client.get("/profile?from=2026-01-01' OR '1'='1")
        assert resp.status_code == 200
        body = resp.get_data(as_text=True)
        assert "filter-error" in body
        assert "₹7,029.25" in body
        assert "OtherUserSecret" not in body
        assert "88,888" not in body

    def test_sql_injection_in_to_param_does_not_error(self, logged_in_client):
        resp = logged_in_client.get("/profile?to=2026-12-31'; DROP TABLE expenses;--")
        assert resp.status_code == 200
        # Table must still exist and data be intact.
        again = logged_in_client.get("/profile")
        assert "₹7,029.25" in again.get_data(as_text=True)

    # ---- empty states -------------------------------------------------

    def test_far_past_range_shows_period_empty_state(self, logged_in_client):
        resp = logged_in_client.get("/profile?from=2000-01-01&to=2000-01-31")
        assert resp.status_code == 200
        body = resp.get_data(as_text=True)
        assert "No expenses in this period" in body
        assert "No expenses yet" not in body
        assert "₹7,029.25" not in body

    def test_far_future_range_shows_period_empty_state(self, logged_in_client):
        far = date.today() + timedelta(days=365 * 5)
        resp = logged_in_client.get(
            f"/profile?from={far.isoformat()}&to={far.isoformat()}"
        )
        assert resp.status_code == 200
        assert "No expenses in this period" in resp.get_data(as_text=True)

    def test_user_with_no_expenses_sees_no_expenses_yet(self, client, empty_user_id):
        login_as(client, empty_user_id)
        resp = client.get("/profile")
        assert resp.status_code == 200
        body = resp.get_data(as_text=True)
        assert "No expenses yet" in body
        assert "No expenses in this period" not in body

    def test_unfiltered_seed_user_shows_no_empty_state(self, logged_in_client):
        body = logged_in_client.get("/profile").get_data(as_text=True)
        assert "No expenses yet" not in body
        assert "No expenses in this period" not in body

    # ---- isolation ----------------------------------------------------

    def test_other_users_expenses_never_in_filtered_view(
        self, logged_in_client, empty_user_id
    ):
        insert_expense(empty_user_id, 77777.0, "Food", day(3), "OtherUserSecret")
        resp = logged_in_client.get(f"/profile?from={day(1)}&to={day(10)}")
        assert resp.status_code == 200
        body = resp.get_data(as_text=True)
        assert "OtherUserSecret" not in body
        assert "77,777" not in body
        assert "₹3,020.50" in body

    def test_other_user_filtered_view_shows_only_own(
        self, client, seed_user_id, empty_user_id
    ):
        insert_expense(empty_user_id, 50.0, "Food", day(3), "MyOwnItem")
        login_as(client, empty_user_id)
        resp = client.get(f"/profile?from={day(1)}&to={day(10)}")
        assert resp.status_code == 200
        body = resp.get_data(as_text=True)
        assert "MyOwnItem" in body
        assert "Groceries" not in body
        assert "₹50.00" in body
