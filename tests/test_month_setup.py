"""Tests for month setup service: week generation and expected bill generation."""

from services.month_setup import (
    generate_weeks, generate_expected_bills, regenerate_expected_bills,
)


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


def test_monthly_every_n_3_is_quarterly(db):
    """Monthly with every_n=3 should generate only in anchor-aligned months."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 100000, 'draft')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    generate_weeks(db, month_id, '2026-04')

    # Quarterly bill anchored on Jan 15 (every 3 months: Jan, Apr, Jul, Oct)
    db.execute(
        '''INSERT INTO bill_schedule (name, amount, cadence, anchor_date, every_n, budget_owner)
           VALUES ('Insurance', 50000, 'monthly', '2026-01-15', 3, 'joint')'''
    )

    bills = generate_expected_bills(db, month_id, '2026-04')
    db.commit()

    # Apr is 3 months from Jan, so should generate
    assert len(bills) == 1
    assert bills[0]['date'] == '2026-04-15'


def test_monthly_every_n_3_skips_off_months(db):
    """Monthly every_n=3 should NOT generate in non-aligned months."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-03', 100000, 'draft')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    generate_weeks(db, month_id, '2026-03')

    # Quarterly bill anchored on Jan 15
    db.execute(
        '''INSERT INTO bill_schedule (name, amount, cadence, anchor_date, every_n, budget_owner)
           VALUES ('Insurance', 50000, 'monthly', '2026-01-15', 3, 'joint')'''
    )

    bills = generate_expected_bills(db, month_id, '2026-03')
    db.commit()

    # March is only 2 months from Jan, not a multiple of 3
    assert len(bills) == 0


def test_annual_bill_only_in_anchor_month(db):
    """Annual bills should only generate in the anchor month."""
    # Test in the anchor month (June)
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-06', 100000, 'draft')"
    )
    month_id_june = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    generate_weeks(db, month_id_june, '2026-06')

    db.execute(
        '''INSERT INTO bill_schedule (name, amount, cadence, anchor_date, every_n, budget_owner)
           VALUES ('Annual Sub', 120000, 'annual', '2026-06-20', 1, 'joint')'''
    )

    bills = generate_expected_bills(db, month_id_june, '2026-06')
    db.commit()
    assert len(bills) == 1
    assert bills[0]['date'] == '2026-06-20'

    # Test in a different month (April) - should NOT generate
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 100000, 'draft')"
    )
    month_id_apr = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    generate_weeks(db, month_id_apr, '2026-04')

    bills = generate_expected_bills(db, month_id_apr, '2026-04')
    db.commit()
    assert len(bills) == 0


def test_biweekly_via_weekly_every_2(db):
    """Weekly with every_n=2 should generate biweekly dates."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 100000, 'draft')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    generate_weeks(db, month_id, '2026-04')

    # Biweekly on Fridays, anchored on Apr 3 (a Friday)
    db.execute(
        '''INSERT INTO bill_schedule (name, amount, cadence, anchor_date, every_n, budget_owner)
           VALUES ('Paycheck', 300000, 'weekly', '2026-04-03', 2, 'joint')'''
    )

    bills = generate_expected_bills(db, month_id, '2026-04')
    db.commit()

    dates = sorted([b['date'] for b in bills])
    # Apr 3 (Fri), Apr 17 (Fri) - biweekly from anchor
    assert '2026-04-03' in dates
    assert '2026-04-17' in dates
    assert len(dates) == 2


def test_regenerate_preserves_matched_bills(db):
    """Regeneration should keep matched bills and re-create pending ones."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 100000, 'draft')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    generate_weeks(db, month_id, '2026-04')

    db.execute(
        '''INSERT INTO bill_schedule (name, amount, cadence, day_of_month, budget_owner)
           VALUES ('Rent', 150000, 'monthly', 1, 'joint')'''
    )
    db.execute(
        '''INSERT INTO bill_schedule (name, amount, cadence, day_of_month, budget_owner)
           VALUES ('Electric', 12000, 'monthly', 15, 'joint')'''
    )

    generate_expected_bills(db, month_id, '2026-04')

    # Mark Rent as matched
    db.execute(
        '''UPDATE expected_bill SET status = 'matched'
           WHERE month_id = ? AND expected_date = '2026-04-01' ''',
        (month_id,)
    )
    db.commit()

    # Now regenerate
    new_bills = regenerate_expected_bills(db, month_id, '2026-04')

    # Matched Rent bill should still exist
    matched = db.execute(
        "SELECT * FROM expected_bill WHERE month_id = ? AND status = 'matched'",
        (month_id,)
    ).fetchall()
    assert len(matched) == 1

    # Electric should be regenerated (it was pending, so deleted and re-created)
    all_bills = db.execute(
        'SELECT * FROM expected_bill WHERE month_id = ?', (month_id,)
    ).fetchall()
    assert len(all_bills) == 2  # 1 matched + 1 regenerated


def test_month_validation_rejects_invalid(client):
    """Server should reject invalid month formats."""
    response = client.post('/months/setup', data={'month': 'not-a-month'}, follow_redirects=True)
    assert b'Invalid month format' in response.data

    response = client.post('/months/setup', data={'month': '2026-13'}, follow_redirects=True)
    assert b'Invalid month format' in response.data

    response = client.post('/months/setup', data={'month': '2026-00'}, follow_redirects=True)
    assert b'Invalid month format' in response.data
