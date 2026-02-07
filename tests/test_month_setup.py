"""Tests for month setup service: week generation and expected bill generation."""

from services.month_setup import generate_weeks, generate_expected_bills


def test_generate_weeks_april_2026(db):
    """April 2026 starts on Wednesday. Should produce 5 weeks with correct boundaries."""
    # Create a month
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 100000, 'draft')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    weeks = generate_weeks(db, month_id, '2026-04')
    db.commit()

    assert len(weeks) == 5

    # Week 1: Apr 1 (Wed) - Apr 4 (Sat) = 4 days
    assert weeks[0]['start_date'] == '2026-04-01'
    assert weeks[0]['end_date'] == '2026-04-04'
    assert weeks[0]['num_days'] == 4

    # Week 2: Apr 5 (Sun) - Apr 11 (Sat) = 7 days
    assert weeks[1]['start_date'] == '2026-04-05'
    assert weeks[1]['end_date'] == '2026-04-11'
    assert weeks[1]['num_days'] == 7

    # Week 3: Apr 12 (Sun) - Apr 18 (Sat) = 7 days
    assert weeks[2]['start_date'] == '2026-04-12'
    assert weeks[2]['end_date'] == '2026-04-18'
    assert weeks[2]['num_days'] == 7

    # Week 4: Apr 19 (Sun) - Apr 25 (Sat) = 7 days
    assert weeks[3]['start_date'] == '2026-04-19'
    assert weeks[3]['end_date'] == '2026-04-25'
    assert weeks[3]['num_days'] == 7

    # Week 5: Apr 26 (Sun) - Apr 30 (Thu) = 5 days
    assert weeks[4]['start_date'] == '2026-04-26'
    assert weeks[4]['end_date'] == '2026-04-30'
    assert weeks[4]['num_days'] == 5

    # Total days should equal 30
    total_days = sum(w['num_days'] for w in weeks)
    assert total_days == 30


def test_generate_weeks_budget_proportional(db):
    """Budget should be distributed proportionally by number of days."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 300000, 'draft')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    weeks = generate_weeks(db, month_id, '2026-04')
    db.commit()

    # Total budget = $3000.00 = 300000 cents, 30 days = $100/day
    # Week 1: 4 days = ~$400
    assert weeks[0]['budget_amount'] == 40000
    # Week 2: 7 days = ~$700
    assert weeks[1]['budget_amount'] == 70000


def test_generate_weeks_february_2026(db):
    """February 2026 starts on Sunday. Week 1 should be full Sun-Sat."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-02', 280000, 'draft')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    weeks = generate_weeks(db, month_id, '2026-02')
    db.commit()

    # Feb 2026: Sun Feb 1 - Sat Feb 28 = 28 days
    assert len(weeks) == 4
    # All weeks should be 7 days
    for w in weeks:
        assert w['num_days'] == 7
    assert sum(w['num_days'] for w in weeks) == 28


def test_generate_expected_bills_monthly(db):
    """Monthly bills should generate one entry per month."""
    # Create month
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 100000, 'draft')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    generate_weeks(db, month_id, '2026-04')

    # Create a bill schedule
    db.execute(
        '''INSERT INTO bill_schedule (name, amount, cadence, day_of_month, budget_owner)
           VALUES ('Rent', 150000, 'monthly', 1, 'joint')'''
    )

    bills = generate_expected_bills(db, month_id, '2026-04')
    db.commit()

    assert len(bills) == 1
    assert bills[0]['date'] == '2026-04-01'
    assert bills[0]['amount'] == 150000


def test_generate_expected_bills_weekly(db):
    """Weekly bills should generate multiple entries per month."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 100000, 'draft')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    generate_weeks(db, month_id, '2026-04')

    # Weekly bill on Monday (day_of_week=1)
    db.execute(
        '''INSERT INTO bill_schedule (name, amount, cadence, day_of_week, budget_owner)
           VALUES ('Gym', 2500, 'weekly', 1, 'personal')'''
    )

    bills = generate_expected_bills(db, month_id, '2026-04')
    db.commit()

    # April 2026: Mondays are 6, 13, 20, 27
    assert len(bills) >= 4
