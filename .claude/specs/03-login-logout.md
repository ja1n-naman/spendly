# Spec: Login and Logout

## Overview
This step makes the existing sign-in page actually authenticate users and adds
a working sign-out. Right now `GET /login` only renders `login.html`, the
form's `POST /login` has no handler, and `/logout` returns a placeholder
string. This step adds a `POST /login` handler that looks the user up by
email, verifies the password hash with werkzeug and stores the user's id in
Flask's signed `session` cookie. `/logout` clears the session. A small
`before_request` hook loads the current user into `g.user` so templates and
later steps (Profile in Step 4, expenses in Steps 7–9) can tell who is signed
in, and a `login_required` decorator protects logged-in-only routes. The
navbar switches between "Sign in / Get started" and the user's name plus
"Sign out" depending on login state.

## Depends on
- **Step 1 — Database setup**: `users` table, `get_db()`, seeded demo user
  (`demo@spendly.com` / `demo123`).
- **Step 2 — Registration**: `app.secret_key`, `get_user_by_email()`,
  werkzeug-hashed passwords, success flash rendering in `login.html`.

## Routes
- `GET /login` — render the sign-in form; if already logged in, redirect to
  `/profile` — public
- `POST /login` — validate credentials; on success clear and set the session,
  flash a welcome message and redirect to `/profile`; on failure re-render
  `login.html` with an error and the previously entered email — public
- `GET /logout` — clear the session, flash "You have been signed out." and
  redirect to `/login` (replaces the existing placeholder) — public (safe to
  hit when already logged out)
- `GET /register` — existing route; add: if already logged in, redirect to
  `/profile` — public

`login()` uses `methods=["GET", "POST"]`. No other new routes. The existing
placeholder routes `/profile`, `/expenses/add`, `/expenses/<id>/edit` and
`/expenses/<id>/delete` keep their placeholder bodies but are wrapped with
`@login_required`.

## Database changes
No database changes. The existing `users` table already stores
`password_hash`.

New helper function in `database/db.py` (no schema change):
- `get_user_by_id(user_id)` — returns `id, name, email` as a `sqlite3.Row`
  or `None` (never selects `password_hash`)

## Templates
- **Create:** none
- **Modify:**
  - `templates/login.html` — keep the submitted email in the input after a
    failed submit (`value="{{ email or '' }}"`); never re-fill the password.
    The existing success-flash loop should also show the "signed out" flash
    (it already filters on `"success"`, so use that category).
  - `templates/base.html` — in `.nav-links`, if `g.user` is set show the
    user's name (e.g. `<span class="nav-user">{{ g.user.name }}</span>`) and a
    "Sign out" link to `url_for('logout')`; otherwise show the existing
    "Sign in" and "Get started" links.

## Files to change
- `app.py` — import `session`, `g` and `functools.wraps`; import
  `check_password_hash` from `werkzeug.security`; add `before_request`
  loader for `g.user`; add `login_required` decorator; implement
  `login()` GET/POST; implement `logout()`; redirect logged-in users away
  from `/register` and `/login`; wrap placeholder logged-in routes with
  `@login_required`
- `database/db.py` — add `get_user_by_id()`
- `templates/login.html` — sticky email value
- `templates/base.html` — login-aware navbar
- `static/css/style.css` — add `.nav-user` style in the navbar section using
  existing variables (e.g. `--ink-muted`)

## Files to create
- None (this spec file aside)

## New dependencies
No new dependencies. Uses `flask` (`session`, `g`) and `werkzeug.security`,
both already in `requirements.txt`.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only — never build SQL with f-strings or `%`/`.format`
- Passwords hashed with werkzeug — verify with `check_password_hash`; never
  compare plain strings, never log or re-render the password
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- All DB access goes through helpers in `database/db.py`, not raw SQL in `app.py`
- Always close connections (`try/finally`, matching the existing style in `db.py`)
- Normalise the email before lookup: `email.strip().lower()`
- Do **not** apply the registration password-length rule on login (the seeded
  demo password `demo123` is 7 characters)
- Validation on `POST /login`, first failure wins:
  1. Email and password both non-empty → "Please enter your email and password."
  2. User exists **and** `check_password_hash` passes → otherwise the single
     generic message "Invalid email or password." (never reveal which part
     was wrong)
- On success: `session.clear()` first (avoid session fixation), then
  `session["user_id"] = user["id"]`; store only the id in the session
- On success: `flash(f"Welcome back, {name}!", "success")` then
  `redirect(url_for("profile"))` (Post/Redirect/Get)
- `before_request` sets `g.user = get_user_by_id(session["user_id"])` when the
  key exists, else `None`; if the id no longer matches a user, clear the
  session and set `g.user = None`
- `login_required` redirects to `url_for("login")` when `g.user` is `None`;
  do not implement a `next` parameter (avoids open-redirect handling for now)
- `logout()` calls `session.clear()`, flashes
  `("You have been signed out.", "success")` and redirects to `login`
- Keep route and function names matching existing `url_for('login')`,
  `url_for('logout')`, `url_for('register')` and `url_for('profile')` references

## Definition of done
- [ ] `python app.py` starts without errors on port 5001
- [ ] Signing in as `demo@spendly.com` / `demo123` redirects to `/profile`
      and shows the placeholder text
- [ ] Signing @in with `DEMOSpendly.com ` (mixed case, trailing space) also works
- [ ] A wrong password re-renders `/login` with "Invalid email or password.",
      email pre-filled, password empty
- [ ] An unknown email shows the same "Invalid email or password." message
- [ ] Submitting empty fields (browser validation bypassed) shows
      "Please enter your email and password."
- [ ] While logged in, the navbar shows the user's name and "Sign out"
      instead of "Sign in" / "Get started"
- [ ] While logged in, visiting `/login` or `/register` redirects to `/profile`
- [ ] Clicking "Sign out" redirects to `/login`, shows "You have been signed
      out.", and the navbar shows "Sign in" / "Get started" again
- [ ] While logged out, visiting `/profile` or `/expenses/add` redirects to `/login`
- [ ] Visiting `/logout` while already logged out does not error
- [ ] A newly registered user (Step 2 flow) can sign in with their new password
- [ ] Refreshing `/profile` after login does not resubmit the login form
- [ ] No hardcoded hex colours added to CSS or templates
