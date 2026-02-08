"""Tests for week close-out service."""

from services.week_close import close_week, calculate_actual


def test_close_week_with_surplus(db):
    """Closing a week under budget should produce a surplus."""
    # Set up month and week
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 100000, 'active')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    db.execute(
        '''INSERT INTO budget_week (month_id, week_number, start_date, end_date, num_days, budget_amount)
           VALUES (?, 1, '2026-04-01', '2026-04-04', 4, 40000)''',
        (month_id,)
    )
    week_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    # Add transactions totaling $350 (35000 cents) against $400 budget
    db.execute(
        '''INSERT INTO "transaction" (date, description, amount, week_id, month_id, budget_owner)
           VALUES ('2026-04-01', 'Groceries', 20000, ?, ?, 'joint')''',
        (week_id, month_id)
    )
    db.execute(
        '''INSERT INTO "transaction" (date, description, amount, week_id, month_id, budget_owner)
           VALUES ('2026-04-02', 'Gas', 15000, ?, ?, 'joint')''',
        (week_id, month_id)
    )
    db.commit()

    result = close_week(db, week_id)

    assert 'error' not in result
    assert result['actual'] == 35000
    assert result['surplus_deficit'] == 5000  # $50 surplus


def test_close_week_with_deficit(db):
    """Closing a week over budget should produce a deficit."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 100000, 'active')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    db.execute(
        '''INSERT INTO budget_week (month_id, week_number, start_date, end_date, num_days, budget_amount)
           VALUES (?, 1, '2026-04-01', '2026-04-04', 4, 20000)''',
        (month_id,)
    )
    week_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    # Add transactions totaling $250 against $200 budget
    db.execute(
        '''INSERT INTO "transaction" (date, description, amount, week_id, month_id, budget_owner)
           VALUES ('2026-04-01', 'Dinner out', 25000, ?, ?, 'joint')''',
        (week_id, month_id)
    )
    db.commit()

    result = close_week(db, week_id)

    assert result['surplus_deficit'] == -5000  # $50 deficit


def test_close_week_excludes_partner_transactions(db):
    """Partner transactions should not count toward joint week close-out."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 100000, 'active')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    db.execute(
        '''INSERT INTO budget_week (month_id, week_number, start_date, end_date, num_days, budget_amount)
           VALUES (?, 1, '2026-04-01', '2026-04-04', 4, 40000)''',
        (month_id,)
    )
    week_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    # Joint transaction
    db.execute(
        '''INSERT INTO "transaction" (date, description, amount, week_id, month_id, budget_owner)
           VALUES ('2026-04-01', 'Joint expense', 10000, ?, ?, 'joint')''',
        (week_id, month_id)
    )
    # Partner transaction (should be excluded)
    db.execute(
        '''INSERT INTO "transaction" (date, description, amount, week_id, month_id, budget_owner)
           VALUES ('2026-04-02', 'Partner expense', 50000, ?, ?, 'partner')''',
        (week_id, month_id)
    )
    db.commit()

    result = close_week(db, week_id)

    assert result['actual'] == 10000  # Only joint
    assert result['surplus_deficit'] == 30000  # $300 surplus


def test_close_already_closed_week(db):
    """Should return error when trying to close an already-closed week."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 100000, 'active')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    db.execute(
        '''INSERT INTO budget_week (month_id, week_number, start_date, end_date, num_days, budget_amount, status)
           VALUES (?, 1, '2026-04-01', '2026-04-04', 4, 40000, 'closed')''',
        (month_id,)
    )
    week_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    db.commit()

    result = close_week(db, week_id)

    assert 'error' in result


def test_calculate_actual_for_open_week(db):
    """calculate_actual should return live spending total for open weeks."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 100000, 'active')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    db.execute(
        '''INSERT INTO budget_week (month_id, week_number, start_date, end_date, num_days, budget_amount)
           VALUES (?, 1, '2026-04-01', '2026-04-04', 4, 40000)''',
        (month_id,)
    )
    week_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    # No transactions yet
    assert calculate_actual(db, week_id) == 0

    # Add a joint transaction
    db.execute(
        '''INSERT INTO "transaction" (date, description, amount, week_id, month_id, budget_owner)
           VALUES ('2026-04-01', 'Groceries', 5000, ?, ?, 'joint')''',
        (week_id, month_id)
    )
    db.commit()

    assert calculate_actual(db, week_id) == 5000

    # Add another transaction
    db.execute(
        '''INSERT INTO "transaction" (date, description, amount, week_id, month_id, budget_owner)
           VALUES ('2026-04-02', 'Coffee', 500, ?, ?, 'joint')''',
        (week_id, month_id)
    )
    db.commit()

    assert calculate_actual(db, week_id) == 5500


def test_calculate_actual_excludes_non_joint(db):
    """calculate_actual should only sum joint positive transactions."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 100000, 'active')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    db.execute(
        '''INSERT INTO budget_week (month_id, week_number, start_date, end_date, num_days, budget_amount)
           VALUES (?, 1, '2026-04-01', '2026-04-04', 4, 40000)''',
        (month_id,)
    )
    week_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    # Joint expense
    db.execute(
        '''INSERT INTO "transaction" (date, description, amount, week_id, month_id, budget_owner)
           VALUES ('2026-04-01', 'Joint', 3000, ?, ?, 'joint')''',
        (week_id, month_id)
    )
    # Partner expense (excluded)
    db.execute(
        '''INSERT INTO "transaction" (date, description, amount, week_id, month_id, budget_owner)
           VALUES ('2026-04-01', 'Partner', 9000, ?, ?, 'partner')''',
        (week_id, month_id)
    )
    # Negative amount / refund (excluded)
    db.execute(
        '''INSERT INTO "transaction" (date, description, amount, week_id, month_id, budget_owner)
           VALUES ('2026-04-02', 'Refund', -1000, ?, ?, 'joint')''',
        (week_id, month_id)
    )
    db.commit()

    assert calculate_actual(db, week_id) == 3000
