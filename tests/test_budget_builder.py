"""Tests for the budget builder service."""

from services.budget_builder import calculate_week_budget, recalculate_month_budgets
from services.month_setup import generate_weeks, generate_expected_bills


def test_week_budget_from_line_items(db):
    """Week budget should be sum of (daily_rate * num_days) for active joint items."""
    # Create a month and weeks
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 0, 'draft')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    generate_weeks(db, month_id, '2026-04')

    # Add line items
    db.execute(
        "INSERT INTO budget_line_item (name, daily_rate, budget_owner, is_active) VALUES ('Groceries', 1500, 'joint', 1)"
    )
    db.execute(
        "INSERT INTO budget_line_item (name, daily_rate, budget_owner, is_active) VALUES ('Discretionary', 1000, 'joint', 1)"
    )
    db.commit()

    # Week 1 of April 2026: 4 days (Apr 1-4)
    week = db.execute(
        'SELECT * FROM budget_week WHERE month_id = ? AND week_number = 1', (month_id,)
    ).fetchone()

    budget = calculate_week_budget(db, week['id'])

    # (1500 + 1000) * 4 = 10000 cents = $100
    assert budget == 10000


def test_week_budget_includes_expected_bills(db):
    """Week budget should include expected bill amounts."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 0, 'draft')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    generate_weeks(db, month_id, '2026-04')

    # Add a line item
    db.execute(
        "INSERT INTO budget_line_item (name, daily_rate, budget_owner, is_active) VALUES ('Groceries', 1500, 'joint', 1)"
    )

    # Add a monthly bill schedule on the 1st (falls in week 1)
    db.execute(
        '''INSERT INTO bill_schedule (name, amount, cadence, day_of_month, budget_owner, every_n)
           VALUES ('Rent', 150000, 'monthly', 1, 'joint', 1)'''
    )
    generate_expected_bills(db, month_id, '2026-04')
    db.commit()

    week = db.execute(
        'SELECT * FROM budget_week WHERE month_id = ? AND week_number = 1', (month_id,)
    ).fetchone()

    budget = calculate_week_budget(db, week['id'])

    # Line items: 1500 * 4 = 6000, plus Rent: 150000 = 156000
    assert budget == 156000


def test_week_budget_excludes_partner_items(db):
    """Partner line items should not be included in joint week budget."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 0, 'draft')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    generate_weeks(db, month_id, '2026-04')

    db.execute(
        "INSERT INTO budget_line_item (name, daily_rate, budget_owner, is_active) VALUES ('Joint item', 1000, 'joint', 1)"
    )
    db.execute(
        "INSERT INTO budget_line_item (name, daily_rate, budget_owner, is_active) VALUES ('Partner item', 2000, 'partner', 1)"
    )
    db.commit()

    week = db.execute(
        'SELECT * FROM budget_week WHERE month_id = ? AND week_number = 1', (month_id,)
    ).fetchone()

    budget = calculate_week_budget(db, week['id'])

    # Only joint: 1000 * 4 = 4000
    assert budget == 4000


def test_week_budget_excludes_inactive_items(db):
    """Inactive line items should not count."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 0, 'draft')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    generate_weeks(db, month_id, '2026-04')

    db.execute(
        "INSERT INTO budget_line_item (name, daily_rate, budget_owner, is_active) VALUES ('Active', 1000, 'joint', 1)"
    )
    db.execute(
        "INSERT INTO budget_line_item (name, daily_rate, budget_owner, is_active) VALUES ('Inactive', 5000, 'joint', 0)"
    )
    db.commit()

    week = db.execute(
        'SELECT * FROM budget_week WHERE month_id = ? AND week_number = 1', (month_id,)
    ).fetchone()

    budget = calculate_week_budget(db, week['id'])
    assert budget == 4000  # 1000 * 4 days


def test_recalculate_month_budgets(db):
    """Recalculate should update open weeks and total_budget."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 0, 'draft')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    generate_weeks(db, month_id, '2026-04')

    db.execute(
        "INSERT INTO budget_line_item (name, daily_rate, budget_owner, is_active) VALUES ('Food', 1000, 'joint', 1)"
    )
    db.commit()

    total = recalculate_month_budgets(db, month_id)

    # 1000 cents/day * 30 days = 30000
    assert total == 30000

    month = db.execute(
        'SELECT total_budget FROM budget_month WHERE id = ?', (month_id,)
    ).fetchone()
    assert month['total_budget'] == 30000


def test_recalculate_preserves_closed_week_budget(db):
    """Recalculating should not modify closed weeks' budget_amount in the DB."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 0, 'draft')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    generate_weeks(db, month_id, '2026-04')

    # Close week 1 with a specific budget
    db.execute(
        '''UPDATE budget_week SET status = 'closed', budget_amount = 99999
           WHERE month_id = ? AND week_number = 1''',
        (month_id,)
    )

    db.execute(
        "INSERT INTO budget_line_item (name, daily_rate, budget_owner, is_active) VALUES ('Food', 1000, 'joint', 1)"
    )
    db.commit()

    recalculate_month_budgets(db, month_id)

    # Week 1 should still have the closed budget_amount
    week1 = db.execute(
        'SELECT budget_amount FROM budget_week WHERE month_id = ? AND week_number = 1',
        (month_id,)
    ).fetchone()
    assert week1['budget_amount'] == 99999
