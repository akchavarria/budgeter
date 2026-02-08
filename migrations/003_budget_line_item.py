"""Create budget_line_item table for the budget builder."""


def up(db):
    db.execute('''
        CREATE TABLE IF NOT EXISTS budget_line_item (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            daily_rate INTEGER NOT NULL DEFAULT 0,
            category_id INTEGER REFERENCES category(id),
            budget_owner TEXT NOT NULL DEFAULT 'joint'
                CHECK (budget_owner IN ('joint', 'personal', 'partner')),
            is_active INTEGER NOT NULL DEFAULT 1,
            sort_order INTEGER NOT NULL DEFAULT 0
        )
    ''')
