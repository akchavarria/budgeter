"""Add every_n, anchor_date, pct_increase to bill_schedule.

Migrate quarterly -> monthly every_n=3, biweekly -> weekly every_n=2.
"""


def up(db):
    # Add new columns
    db.execute('ALTER TABLE bill_schedule ADD COLUMN every_n INTEGER NOT NULL DEFAULT 1')
    db.execute('ALTER TABLE bill_schedule ADD COLUMN anchor_date TEXT')
    db.execute('ALTER TABLE bill_schedule ADD COLUMN pct_increase REAL')

    # Migrate quarterly -> monthly + every_n=3
    db.execute('''
        UPDATE bill_schedule
        SET cadence = 'monthly', every_n = 3
        WHERE cadence = 'quarterly'
    ''')

    # Migrate biweekly -> weekly + every_n=2
    db.execute('''
        UPDATE bill_schedule
        SET cadence = 'weekly', every_n = 2
        WHERE cadence = 'biweekly'
    ''')

    # Populate anchor_date from day_of_month for monthly/annual bills
    # Use 2026-01-{day} as a reference anchor
    db.execute('''
        UPDATE bill_schedule
        SET anchor_date = '2026-01-' || printf('%02d', COALESCE(day_of_month, 1))
        WHERE cadence IN ('monthly', 'annual') AND anchor_date IS NULL AND day_of_month IS NOT NULL
    ''')

    # Populate anchor_date from day_of_week for weekly bills
    # Map day_of_week (0=Sun..6=Sat) to a known date in 2026-01 (Jan 4=Sun, Jan 5=Mon, etc.)
    db.execute('''
        UPDATE bill_schedule
        SET anchor_date = date('2026-01-04', '+' || COALESCE(day_of_week, 0) || ' days')
        WHERE cadence = 'weekly' AND anchor_date IS NULL AND day_of_week IS NOT NULL
    ''')
