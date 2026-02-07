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


def init_app(app):
    """Register database functions with Flask app."""
    app.teardown_appcontext(close_db)

    @app.cli.command('init-db')
    def init_db_command():
        """Clear existing data and create fresh tables."""
        init_db()
        print('Initialized the database.')
