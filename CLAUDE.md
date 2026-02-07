# Budget Tracker

Single-user household budget tracker. Replaces a multi-sheet Google Sheets workflow with a local, portable web app. Tracks three simultaneous budgets (joint, personal, partner) with weekly close-outs, a running surplus/deficit "pot," bill matching, auto-categorization, and partner contribution calculation.

## Quick Start

```bash
cd budget-tracker
python3 app.py
# Open http://localhost:5000
```

The database is auto-created on first run at `data/budget.db`.

## Tech Stack

- **Backend:** Python 3 + Flask (vendored in `vendor/`)
- **Frontend:** Jinja2 templates + htmx + Alpine.js (vendored in `static/js/vendor/`)
- **Storage:** SQLite (single file at `data/budget.db`)
- **CSS:** Custom vanilla CSS (`static/css/style.css`)

No build step. No external dependencies beyond Python 3 stdlib + vendored packages.

## Project Structure

```
app.py                  — Flask entry point, blueprint registration
config.py               — App configuration (paths, secret key)
db.py                   — DB connection (Flask g-pattern), init, migrations, seed data
schema.sql              — Complete DDL (all CREATE TABLE statements)

blueprints/             — Route handlers (one file per section)
    dashboard.py        — Main dashboard (/)
    months.py           — Month setup & detail (/months/)
    weeks.py            — Week detail & close-out (/weeks/)
    transactions.py     — Transaction CRUD (/transactions/)
    bills.py            — Bill schedule & expected bills (/bills/)
    csv_import.py       — CSV upload & import (/import/)
    savings.py          — Savings buckets (/savings/)
    categories.py       — Category & rule management (/categories/)
    settings.py         — Income sources, projections, prefs (/settings/)

services/               — Business logic (no Flask imports needed)
    month_setup.py      — Generate weeks + expected bills for a month
    week_close.py       — Close week, calculate surplus/deficit
    bill_matcher.py     — Match transactions to expected bills (scoring)
    contribution_calc.py — Partner contribution formula (rolling 6-mo avg)
    csv_processor.py    — Parse CSV, apply column mapping, auto-categorize
    categorizer.py      — Auto-categorization rule engine + learning
    savings_tracker.py  — Balance calculations, projections

templates/              — Jinja2 templates (server-rendered)
    base.html           — Layout with sidebar nav
    dashboard.html      — Month overview, pot, savings
    month/              — setup.html, detail.html
    week/               — detail.html (transactions + expected bills)
    transactions/       — list.html, form.html
    bills/              — schedules.html, expected.html
    import/             — csv.html
    savings/            — overview.html, bucket_detail.html
    categories/         — manage.html
    settings/           — index.html
    partials/           — htmx fragments (transaction_row, week_summary, pot_display, bill_match_suggestion)

static/
    css/style.css       — All styles
    js/app.js           — Shared client-side helpers
    js/vendor/          — htmx.min.js, alpine.min.js

vendor/                 — Vendored Python packages (flask, werkzeug, jinja2, etc.)
data/                   — Git-ignored. Contains budget.db
tests/                  — pytest tests for service layer
```

## Architecture

**Server-rendered + htmx:** Pages are full HTML rendered by Jinja2. htmx handles dynamic updates (swap partials without full reload). Alpine.js handles client-side interactivity (modals, inline edits, collapsible sections).

**Blueprint/service pattern:** Blueprints handle HTTP (routes, forms, redirects). Services contain pure business logic and receive a `db` connection. This keeps logic testable without Flask context.

**SQLite storage:** Single file, WAL mode, foreign keys enforced. All monetary amounts stored as INTEGER cents to avoid floating-point issues. Dates stored as ISO 8601 text.

## Data Model

Key tables: `budget_month` → `budget_week` → `transaction`. Categories use a two-level hierarchy: `category_major` → `category`. Bills: `bill_schedule` → `expected_bill` ← `transaction` (matched).

**`budget_owner` field** on transactions and bill schedules: `'joint'`, `'personal'`, or `'partner'`. All data lives in one table; views filter by owner.

## Key Concepts

**Weekly close-out:** Each month is divided into Sun–Sat weeks (first/last may be partial). When a week is closed, `surplus_deficit = budget_amount - actual_spending`. This feeds the pot.

**The pot:**
- Monthly pot = sum of surplus/deficit from closed weeks in that month
- Cumulative pot = sum across all closed weeks ever
- Both displayed on dashboard

**Bill matching:** Expected bills are generated from schedules during month setup. When transactions arrive, the system scores potential matches on amount proximity (±10%), description pattern, and date proximity (±7 days).

**Auto-categorization:** When a user categorizes a transaction, a rule is learned (e.g., "STARBUCKS" → Coffee Shops). Future transactions matching the pattern are auto-categorized. Rules are editable.

**Partner contribution:** `partner_share = total_joint_budget × (partner_6mo_avg / (my_6mo_avg + partner_6mo_avg))`. Uses rolling 6-month gross income averages.

## Development Conventions

- **No external deps.** Everything vendored. `vendor/` for Python, `static/js/vendor/` for JS.
- **Services for logic, blueprints for routes.** Services receive `db` as argument, no Flask imports needed.
- **`data/` is git-ignored.** Never commit the database. Back up by copying the file.
- **Amounts in cents.** `$12.34` → `1234` in the database. Convert at display time in templates.
- **Week boundaries:** Sun–Sat calendar weeks. First/last weeks of month may be partial.

## Testing

```bash
python3 -m pytest tests/ -v
```

Tests cover service-layer logic: month setup (week generation), week close-out, bill matching, contribution calculation, CSV processing.

## Backup

Copy `data/budget.db` to cloud storage (Google Drive, Dropbox, etc.). To restore, replace the file. SQLite is a single portable file.
