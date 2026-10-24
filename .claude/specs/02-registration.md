# Spec: Registration

## Overview
This step makes the existing sign-up page actually create accounts. Right now
`GET /register` only renders `register.html`, and the form's `POST /register`
has no handler. This step adds that handler. It validates the submitted name,
email and password, rejects duplicate emails, hashes the password with
werkzeug and inserts a row into the `users` table built in Step 1. On success
the user is redirected to the sign-in page with a confirmation message. This
is the first feature that writes user data. Login and sessions (Step 3) build
directly on it, so registration does **not** log the user in.

## Depends on
- **Step 1 — Database setup**: `users` table (with `UNIQUE` email), `get_db()`,
  `init_db()` and `seed_db()` in `database/db.py`.

## Routes
- `GET /register` — render the registration form (already exists, unchanged
  behaviour) — public
- `POST /register` — validate input, create the user, redirect to
  `/login` with a success flash; on validation failure re-render
  `register.html` with an error and the previously entered name/email — public

Both are handled by the existing `register()` view using
`methods=["GET", "POST"]`.

## Database changes
No database changes. The existing `users` table (`id`, `name`, `email UNIQUE`,
`password_hash`, `created_at`) already supports registration.

New helper functions in `database/db.py` (no schema change):
- `get_user_by_email(email)` — returns the matching `sqlite3.Row` or `None`
- `create_user(name, email, password)` — hashes the password with
  `generate_password_hash`, inserts the row, returns the new user id

## Templates
- **Create:** none
- **Modify:**
  - `templates/register.html` — keep the submitted `name` and `email` in the
    inputs after a failed submit (`value="{{ name or '' }}"`,
    `value="{{ email or '' }}"`); add `minlength="8"` to the password input.
    Never re-fill the password.
  - `templates/login.html` — show flashed success messages above the form
    (inside `.auth-card`, before the existing `auth-error` block) using
    `get_flashed_messages(category_filter=["success"])`

## Files to change
- `app.py` — set `app.secret_key` (read from `SECRET_KEY` env var, fall back
  to a dev-only default), import `request`, `redirect`, `url_for`, `flash`,
  make `register()` accept GET and POST and implement the POST logic
- `database/db.py` — add `get_user_by_email()` and `create_user()`
- `templates/register.html` — sticky name/email values, `minlength="8"`
- `templates/login.html` — render success flash
- `static/css/style.css` — add `.auth-success` style next to `.auth-error`,
  using existing variables (`--accent`, `--accent-light`)

## Files to create
- None (this spec file aside)

## New dependencies
No new dependencies. Uses `flask` and `werkzeug.security`, both already in
`requirements.txt`.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only — never build SQL with f-strings or `%`/`.format`
- Passwords hashed with werkzeug (`generate_password_hash`); never store or
  log the plain password
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- All DB access goes through helpers in `database/db.py`, not raw SQL in `app.py`
- Always close connections (`try/finally`, matching the existing style in `db.py`)
- Normalise input before validating: `name.strip()`, `email.strip().lower()`
- Server-side validation is required even though the form has HTML
  `required` attributes. Rules, checked in this order, first failure wins:
  1. All fields present and non-empty → "All fields are required."
  2. Email contains `@` and a `.` after it → "Please enter a valid email address."
  3. Password length ≥ 8 → "Password must be at least 8 characters."
  4. Email not already registered → "An account with this email already exists."
- Check for duplicates with `get_user_by_email` first, **and** also catch
  `sqlite3.IntegrityError` on insert as a fallback
- On success: `flash("Account created! Please sign in.", "success")` then
  `redirect(url_for("login"))` (Post/Redirect/Get)
- Do not set any session/login state — that is Step 3
- Keep route and function names matching the existing `url_for('register')`
  and `url_for('login')` references

## Definition of done
- [ ] `python app.py` starts without errors on port 5001
- [ ] Visiting `/register` shows the form as before
- [ ] Submitting valid details (new email, password ≥ 8 chars) redirects to
      `/login` and shows "Account created! Please sign in."
- [ ] The new row exists in `users` with `email` stored lowercase and
      `password_hash` starting with a werkzeug hash prefix (e.g. `scrypt:`),
      not the plain password
- [ ] Registering again with the same email (any letter case, e.g.
      `Demo@Spendly.com`) re-renders the form with "An account with this
      email already exists." and creates no new row
- [ ] A password shorter than 8 characters shows the length error
- [ ] An invalid email like `abc` (submitted with browser validation bypassed)
      shows the email error
- [ ] Whitespace-only name shows "All fields are required."
- [ ] After any failed submit, name and email are pre-filled and password is empty
- [ ] Refreshing `/login` after a successful sign-up does not resubmit the form
      and the flash message disappears
- [ ] No hardcoded hex colours added to CSS or templates
