import importlib
import os
import sqlite3

from flask import g, current_app


def get_db():
    """Get database connection for current request, creating if needed."""
    if 'db' not in g:
        os.makedirs(current_app.config['DATA_DIR'], exist_ok=True)
        g.db = sqlite3.connect(
            current_app.config['DATABASE'],
            detect_types=sqlite3.PARSE_DECLTYPES,
        )
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys=ON')
        g.db.execute('PRAGMA journal_mode=WAL')
    return g.db


def close_db(e=None):
    """Close database connection at end of request."""
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db():
    """Initialize database from schema.sql and seed data."""
    db = get_db()
    with current_app.open_resource('schema.sql', mode='r') as f:
        db.executescript(f.read())
    seed_categories(db)
    db.commit()


def seed_categories(db):
    """Seed default major and granular categories if they don't exist."""
    major_categories = {
        'Income': [
            'Salary', 'Bonus', 'Freelance', 'Other Income',
        ],
        'Housing': [
            'Rent/Mortgage', 'Property Tax', 'Home Insurance',
            'Home Maintenance', 'HOA Fees',
        ],
        'Utilities': [
            'Electric', 'Gas/Heating', 'Water', 'Internet',
            'Phone', 'Streaming Services',
        ],
        'Transportation': [
            'Car Payment', 'Car Insurance', 'Gas/Fuel',
            'Parking', 'Public Transit', 'Car Maintenance',
        ],
        'Groceries': [
            'Groceries', 'Household Supplies',
        ],
        'Dining': [
            'Restaurants', 'Coffee Shops', 'Fast Food',
            'Takeout/Delivery',
        ],
        'Healthcare': [
            'Health Insurance', 'Doctor/Medical', 'Dental',
            'Pharmacy', 'Vision',
        ],
        'Insurance': [
            'Life Insurance', 'Disability Insurance',
            'Other Insurance',
        ],
        'Debt': [
            'Student Loans', 'Credit Card Payment',
            'Personal Loan', 'Other Debt',
        ],
        'Discretionary': [
            'Entertainment', 'Shopping', 'Clothing',
            'Hobbies', 'Subscriptions', 'Gifts',
            'Personal Care', 'Education',
        ],
        'Savings': [
            'Emergency Fund', 'Retirement', 'Investments',
            'Other Savings',
        ],
        'Other': [
            'Miscellaneous', 'Fees/Charges', 'Taxes',
            'Uncategorized',
        ],
    }

    for sort_order, (major_name, granular_list) in enumerate(major_categories.items()):
        # Insert major category if not exists
        existing = db.execute(
            'SELECT id FROM category_major WHERE name = ?', (major_name,)
        ).fetchone()
        if existing:
            major_id = existing['id']
        else:
            cursor = db.execute(
                'INSERT INTO category_major (name, sort_order) VALUES (?, ?)',
                (major_name, sort_order),
            )
            major_id = cursor.lastrowid

        # Insert granular categories
        for granular_name in granular_list:
            db.execute(
                '''INSERT OR IGNORE INTO category (name, major_category_id)
                   VALUES (?, ?)''',
                (granular_name, major_id),
            )


def run_migrations(db):
    """Run unapplied migrations from the migrations/ directory.

    On fresh databases (from schema.sql), all tables already exist with new columns,
    so migrations are marked as applied without running.
    """
    # Check if this is an initialized database (has tables)
    tables = db.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()
    table_names = {t['name'] for t in tables}
    if not table_names or 'bill_schedule' not in table_names:
        # Empty or uninitialized DB - nothing to migrate
        return

    # Create tracking table if it doesn't exist
    db.execute('''
        CREATE TABLE IF NOT EXISTS schema_migration (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            applied_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    ''')
    db.commit()

    # Find migration files
    migrations_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'migrations')
    if not os.path.isdir(migrations_dir):
        return

    applied = {row['name'] for row in
               db.execute('SELECT name FROM schema_migration').fetchall()}

    migration_files = sorted(
        f for f in os.listdir(migrations_dir)
        if f.endswith('.py') and f != '__init__.py'
    )

    # Check if this is a fresh DB (schema.sql already has new columns)
    # by checking for a column that only exists in the new schema
    col_check = db.execute("PRAGMA table_info(bill_schedule)").fetchall()
    col_names = {c['name'] for c in col_check}
    is_fresh = 'every_n' in col_names

    for filename in migration_files:
        name = filename[:-3]  # strip .py
        if name in applied:
            continue
        if is_fresh:
            # Fresh DB already has new schema - mark as applied without running
            db.execute('INSERT INTO schema_migration (name) VALUES (?)', (name,))
        else:
            module = importlib.import_module(f'migrations.{name}')
            module.up(db)
            db.execute('INSERT INTO schema_migration (name) VALUES (?)', (name,))
        db.commit()


def init_app(app):
    """Register database functions with Flask app."""
    app.teardown_appcontext(close_db)

    @app.cli.command('init-db')
    def init_db_command():
        """Clear existing data and create fresh tables."""
        init_db()
        print('Initialized the database.')
