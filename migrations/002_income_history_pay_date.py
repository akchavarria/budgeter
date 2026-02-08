"""Add pay_date column to income_history, populate from month."""


def up(db):
    db.execute('ALTER TABLE income_history ADD COLUMN pay_date TEXT')

    # Populate pay_date from month for existing rows
    db.execute('''
        UPDATE income_history
        SET pay_date = month || '-01'
        WHERE pay_date IS NULL
    ''')
