# Spec: Date Filter for Profile Page

## Overview
Step 6 adds a date-range filter to the `/profile` page so a logged-in user can
narrow their summary stats, transaction history, and category breakdown to a
specific period. Step 5 connected the page to live data, but every section
always shows all-time totals. This step lets the user pick a start and end
date (or a quick preset such as "This month") and re-renders the page from
filtered queries. The filter is driven by GET query-string parameters, so a
filtered view can be bookmarked, refreshed, and shared, and no new route is
needed.

## Depends on
- Step 1: Database setup (`expenses.date` is stored as `YYYY-MM-DD` text)
- Step 3: Login / Logout (`/profile` is protected by `login_required`)
- Step 4: Profile page static UI (template sections exist)
- Step 5: Backend connection (`database/queries.py` helpers power the page)

## Routes
No new routes. The existing `GET /profile` route is modified to accept
optional query-string parameters:
- `GET /profile?from=YYYY-MM-DD&to=YYYY-MM-DD` — profile page filtered to the
  inclusive date range — logged-in only

Parameter behaviour:
- Both `from` and `to` are optional. A missing or empty bound means "no limit"
  on that side.
- No parameters means all time (identical to the current Step 5 behaviour).
- A value that is not a valid `YYYY-MM-DD` date is ignored. The page renders
  unfiltered on that side and shows an inline error message. It does not
  return a 400 or 500.
- If `from` is later than `to`, the filter is not applied. The page renders
  all-time data with an inline error message.

## Database changes
No database changes. Filtering uses the existing `expenses.date` column.
ISO-format text compares correctly with `>=` and `<=` in SQLite.

## Templates
- **Create:** none
- **Modify:** `templates/profile.html`
  - Add a filter bar above the summary stats row. It contains a
    `<form method="get" action="{{ url_for('profile') }}">` with two
    `<input type="date">` fields named `from` and `to`, an "Apply" submit
    button, and a "Clear" link to `url_for('profile')`.
  - Pre-fill the date inputs with the currently active (validated) filter
    values.
  - Add quick preset links: **This month**, **Last month**, **Last 3 months**,
    **All time**. Each is a plain `<a>` built with
    `url_for('profile', from=..., to=...)`, and its dates are computed
    server-side in `app.py`. Highlight the active preset with a CSS class.
  - Show an inline error message (styled with existing danger CSS variables)
    when the filter input is invalid.
  - Show the active range in the stat captions: "Across all expenses" becomes
    e.g. "01 Oct 2026 – 28 Oct 2026" when a filter is active.
  - The empty state must tell two cases apart: "No expenses yet" (the user
    has no expenses at all) and "No expenses in this period" (a filter is
    active but matched nothing). The second case shows a link to clear the
    filter.

## Files to change
- `database/queries.py`: add optional `date_from=None, date_to=None` keyword
  parameters to `get_recent_transactions`, `get_summary_stats`, and
  `get_category_breakdown`. Append the date conditions to the `WHERE` clause
  only when a bound is provided, and pass every value as a `?` parameter.
- `app.py`:
  - In `profile()`, read `request.args.get("from")` / `("to")`, validate them
    with `datetime.strptime(value, "%Y-%m-%d")`, and pass the validated
    values to the query helpers.
  - Compute the preset date ranges from `date.today()`.
  - Pass `filters` (`from`, `to`, `active_preset`, `error`), `presets`, and a
    `has_any_expenses` flag to the template.
- `templates/profile.html`: filter bar, presets, error message, captions, and
  empty-state changes as described above.
- `static/css/profile.css`: styles for the filter bar, preset links, active
  preset state, and error message.

## Files to create
No new files.

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs. Use raw `sqlite3` via `get_db()` only.
- Parameterised queries only. Never string-format dates or any user input
  into SQL. Build the `WHERE` clause from fixed SQL fragments and collect the
  values in a params list.
- Passwords hashed with werkzeug (no auth changes in this step).
- Use CSS variables. Never hardcode hex values.
- All templates extend `base.html`.
- No inline styles.
- Query helpers in `database/queries.py` stay free of Flask imports.
- Date bounds are inclusive on both ends (`date >= ?` and `date <= ?`).
- Existing helper calls with no date arguments must behave exactly as in
  Step 5. The Step 5 tests must still pass.
- Validate dates with `datetime.strptime`. Never trust raw query-string
  values.
- Invalid input must never cause a 500. Fall back to unfiltered on the
  affected side and show a message.
- The `pct` values in the filtered category breakdown must still be integers
  summing to 100.
- Users only ever see their own expenses. The `user_id = ?` condition must
  always remain in every filtered query.

## Tests to write
File: `tests/test_date_filter.py`

### Unit tests (query helpers)
| Function | Input | Expected |
|---|---|---|
| `get_summary_stats` | range covering a subset of expenses | total and count only for expenses in range |
| `get_summary_stats` | range with no expenses | zeros and `"—"` |
| `get_summary_stats` | only `date_from` | includes everything on/after that date |
| `get_summary_stats` | only `date_to` | includes everything on/before that date |
| `get_recent_transactions` | range | only in-range rows, newest-first |
| `get_category_breakdown` | range | only in-range categories; `pct` sums to 100 |
| any helper | range where `date_from == date_to` | expenses on exactly that day (inclusive bounds) |
| any helper | no date args | identical to Step 5 output |

### Route tests
- `GET /profile?from=...&to=...` while unauthenticated returns a 302 to
  `/login`.
- `GET /profile` with a range covering days 1–10 of the current month (seed
  user) returns 200 with total ₹3,020.50, 4 transactions, and top category
  "Bills".
- `GET /profile?from=not-a-date` returns 200 (not 500), shows an error
  message, and renders all-time totals.
- `GET /profile?from=<later>&to=<earlier>` returns 200, shows an error
  message, and renders all-time totals.
- `GET /profile` with a range in the far past returns 200 and shows the "No
  expenses in this period" state.
- An SQL-injection-style value (e.g. `from=2026-01-01' OR '1'='1`) is treated
  as invalid and does not leak extra rows.
- A second user's expenses never appear in the seed user's filtered view.

## Definition of done
- [ ] `/profile` with no query params shows the same all-time data as before
      (₹7,029.25, 8 transactions, top "Shopping" for the seed user).
- [ ] A filter bar with "From" and "To" date inputs, Apply, and Clear appears
      above the stats.
- [ ] Choosing day 1 to day 10 of the current month and clicking Apply updates
      the URL to `?from=...&to=...` and shows ₹3,020.50, 4 transactions, and
      top category "Bills".
- [ ] The transaction table and category breakdown show only expenses inside
      the selected range. Category percentages still add up to 100%.
- [ ] The date inputs stay pre-filled with the active range after the page
      reloads.
- [ ] The "This month", "Last month", "Last 3 months", and "All time" preset
      links work, and the active preset is visually highlighted.
- [ ] "Clear" returns to the unfiltered `/profile`.
- [ ] A range with no matching expenses shows "No expenses in this period"
      with a link to clear the filter, not "No expenses yet".
- [ ] Malformed dates or `from` > `to` show an inline error and never produce
      a 500.
- [ ] Stat captions show the active date range when a filter is applied.
- [ ] No hex colour values or inline styles were added to `profile.html` or
      `profile.css`.
