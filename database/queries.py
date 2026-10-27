from datetime import datetime

from database.db import get_db


def get_user_by_id(user_id):
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT name, email, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        return None

    try:
        member_since = datetime.strptime(row["created_at"], "%Y-%m-%d %H:%M:%S").strftime("%B %Y")
    except (TypeError, ValueError):
        member_since = row["created_at"]

    return {"name": row["name"], "email": row["email"], "member_since": member_since}


def _date_filter(date_from, date_to):
    clauses, params = [], []
    if date_from:
        clauses.append("AND date >= ?")
        params.append(date_from)
    if date_to:
        clauses.append("AND date <= ?")
        params.append(date_to)
    return " ".join(clauses), params


def get_recent_transactions(user_id, limit=10, date_from=None, date_to=None):
    date_sql, date_params = _date_filter(date_from, date_to)
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT id, date, description, category, amount FROM expenses "
            f"WHERE user_id = ? {date_sql} ORDER BY date DESC, id DESC LIMIT ?",
            (user_id, *date_params, limit),
        ).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


def get_summary_stats(user_id, date_from=None, date_to=None):
    date_sql, date_params = _date_filter(date_from, date_to)
    conn = get_db()
    try:
        totals = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS count "
            f"FROM expenses WHERE user_id = ? {date_sql}",
            (user_id, *date_params),
        ).fetchone()
        top = conn.execute(
            f"SELECT category FROM expenses WHERE user_id = ? {date_sql} "
            "GROUP BY category ORDER BY SUM(amount) DESC LIMIT 1",
            (user_id, *date_params),
        ).fetchone()
    finally:
        conn.close()

    if totals["count"] == 0:
        return {"total_spent": 0, "transaction_count": 0, "top_category": "—"}

    return {
        "total_spent": float(totals["total"]),
        "transaction_count": int(totals["count"]),
        "top_category": top["category"],
    }


def get_category_breakdown(user_id, date_from=None, date_to=None):
    date_sql, date_params = _date_filter(date_from, date_to)
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT category, SUM(amount) AS amount FROM expenses "
            f"WHERE user_id = ? {date_sql} GROUP BY category ORDER BY amount DESC",
            (user_id, *date_params),
        ).fetchall()
    finally:
        conn.close()

    total = sum(row["amount"] for row in rows)
    if not rows or total <= 0:
        return []

    breakdown = [
        {
            "name": row["category"],
            "amount": float(row["amount"]),
            "pct": int(round(row["amount"] / total * 100)),
        }
        for row in rows
    ]
    breakdown[0]["pct"] += 100 - sum(item["pct"] for item in breakdown)
    return breakdown
