# Spec: Profile Page

## Overview
This step replaces the `/profile` placeholder string with a real page — the
first screen a user lands on after signing in (Step 3 already redirects
login, and logged-in visits to `/login` / `/register`, to `/profile`). The
page shows the signed-in user's account details (name, email, member since),
a small summary of their spending (total spent, number of expenses, top
category) and a table of their most recent expenses. It is read-only: adding,
editing and deleting expenses come in Steps 7–9, and editing account details
is out of scope. Building it now gives every later expense step a page to
return to and confirms that per-user data is scoped correctly by `user_id`.

## Depends on
- **Step 1 — Database setup**: `users` and `expenses` tables, `get_db()`,
  seeded demo user with 8 sample expenses.
- **Step 2 — Registration**: new users exist with zero expenses (empty state).
- **Step 3 — Login and Logout**: `session["user_id"]`, `g.user`,
  `login_required`, success flashes after login.

## Routes
- `GET /profile` — render `profile.html` for the signed-in user (replaces
  the existing placeholder body; keeps `@login_required`) — logged-in

No other new routes.

## Database changes
No database changes. All needed columns already exist (`users.created_at`,
`expenses.amount/category/date/description`).

Helper changes in `database/db.py` (no schema change):
- `get_user_by_id(user_id)` — also select `created_at` (still never
  selects `password_hash`)
- `get_expense_summary(user_id)` — new; returns a dict with:
  - `total` — `SUM(amount)` for the user, `0` when there are no expenses
    (use `COALESCE`)
  - `count` — `COUNT(*)` for the user
  - `top_category` — category with the highest summed amount, or `None`
    when there are no expenses
- `get_recent_expenses(user_id, limit=10)` — new; returns rows
  `id, amount, category, date, description` for the user, ordered by
  `date DESC, id DESC`, limited to `limit`

## Templates
- **Create:**
  - `templates/profile.html` — extends `base.html`; sections:
    1. Flash messages (category `"success"`) so "Welcome back, …!" from
       Step 3 is visible
    2. Account card — avatar circle with the user's first initial, name,
       email, "Member since <Month YYYY>"
    3. Summary row — three stat cards: Total spent (₹, 2 decimals),
       Expenses (count), Top category (or "—")
    4. Recent expenses — table with Date, Description, Category, Amount
       (₹, 2 decimals, right-aligned); description falls back to "—"
    5. Empty state when the user has no expenses: short message instead of
       the table (no link to `/expenses/add` yet — it is still a placeholder)
- **Modify:**
  - `templates/base.html` — make the `.nav-user` name a link to
    `url_for('profile')`

## Files to change
- `app.py` — import the new helpers; implement `profile()` to fetch the
  summary and recent expenses for `g.user["id"]` and render `profile.html`
- `database/db.py` — extend `get_user_by_id()`; add
  `get_expense_summary()` and `get_recent_expenses()`
- `templates/base.html` — nav user name links to the profile
- `static/css/style.css` — profile page styles (account card, avatar,
  stat cards, expenses table, category badge, empty state) using existing
  variables

## Files to create
- `templates/profile.html`

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only — never build SQL with f-strings or `%`/`.format`
- Passwords hashed with werkzeug (unchanged here; never select or render
  `password_hash` on this page)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- All DB access goes through helpers in `database/db.py`, not raw SQL in `app.py`
- Always close connections (`try/finally`, matching the existing style in `db.py`)
- Every expense query filters by `user_id = ?` — a user must never see
  another user's data
- Use the user id from `g.user`, never from a query-string or form value
- Format money in the template with `"%.2f"|format(value)` and a `₹` prefix;
  keep raw numbers in Python
- Format "Member since" from `created_at` (`YYYY-MM-DD HH:MM:SS`) in Python
  or Jinja without new dependencies; fall back gracefully if it is `None`
- Use the existing font and radius variables (`--font-display`,
  `--font-body`, `--radius-*`); layout must stack to one column on narrow
  screens
- Keep the route and function name `profile` so existing `url_for('profile')`
  references keep working

## Definition of done
- [ ] `python app.py` starts without errors on port 5001
- [ ] Signing in as `demo@spendly.com` / `demo123` lands on `/profile`
      showing "Welcome back, Demo User!" and the profile page (no placeholder text)
- [ ] Account card shows "Demo User", `demo@spendly.com`, a "D" avatar and
      a "Member since" month/year
- [ ] Total spent for the demo user shows ₹7,029.25 (or ₹7029.25) — the sum
      of the 8 seeded expenses
- [ ] Expenses count shows 8 and top category shows "Shopping"
- [ ] Recent expenses table lists the seeded expenses newest date first,
      with amounts to 2 decimals and ₹ prefix
- [ ] A newly registered user sees ₹0.00, 0 expenses, "—" for top category
      and the empty-state message instead of a table
- [ ] The new user's profile shows none of the demo user's expenses
- [ ] Clicking the user name in the navbar goes to `/profile`
- [ ] While logged out, visiting `/profile` redirects to `/login`
- [ ] Page renders correctly at a narrow (mobile) browser width
- [ ] No hardcoded hex colours added to CSS or templates
