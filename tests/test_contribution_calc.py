"""Tests for partner contribution calculation."""

from services.contribution_calc import calculate_contribution


def test_equal_income_split(db):
    """Equal incomes should result in 50/50 split."""
    # Create income sources
    db.execute(
        "INSERT INTO income_source (name, owner) VALUES ('My Salary', 'me')"
    )
    my_source = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    db.execute(
        "INSERT INTO income_source (name, owner) VALUES ('Partner Salary', 'partner')"
    )
    partner_source = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    # Add 6 months of equal income history
    for i in range(1, 7):
        month = f'2025-{i:02d}'
        db.execute(
            'INSERT INTO income_history (source_id, month, gross_amount) VALUES (?, ?, ?)',
            (my_source, month, 500000)  # $5000
        )
        db.execute(
            'INSERT INTO income_history (source_id, month, gross_amount) VALUES (?, ?, ?)',
            (partner_source, month, 500000)  # $5000
        )

    # Create month with budget
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2025-07', 400000, 'draft')"
    )
    db.commit()

    result = calculate_contribution(db, '2025-07')

    assert result['partner_pct'] == 50.0
    assert result['partner_share'] == 200000  # $2000
    assert result['my_share'] == 200000


def test_unequal_income_split(db):
    """Higher earner should pay proportionally more."""
    db.execute(
        "INSERT INTO income_source (name, owner) VALUES ('My Salary', 'me')"
    )
    my_source = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    db.execute(
        "INSERT INTO income_source (name, owner) VALUES ('Partner Salary', 'partner')"
    )
    partner_source = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    for i in range(1, 7):
        month = f'2025-{i:02d}'
        db.execute(
            'INSERT INTO income_history (source_id, month, gross_amount) VALUES (?, ?, ?)',
            (my_source, month, 750000)  # $7500
        )
        db.execute(
            'INSERT INTO income_history (source_id, month, gross_amount) VALUES (?, ?, ?)',
            (partner_source, month, 250000)  # $2500
        )

    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2025-07', 400000, 'draft')"
    )
    db.commit()

    result = calculate_contribution(db, '2025-07')

    # Partner earns 25% so should contribute 25%
    assert result['partner_pct'] == 25.0
    assert result['partner_share'] == 100000  # $1000
    assert result['my_share'] == 300000  # $3000


def test_no_income_data_defaults_5050(db):
    """With no income data, should default to 50/50 split."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2025-07', 400000, 'draft')"
    )
    db.commit()

    result = calculate_contribution(db, '2025-07')

    assert result['partner_pct'] == 50.0
    assert result['partner_share'] == 200000


def test_multiple_pay_dates_per_month(db):
    """Multiple pay dates in the same month should be summed."""
    db.execute(
        "INSERT INTO income_source (name, owner) VALUES ('My Salary', 'me')"
    )
    my_source = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    db.execute(
        "INSERT INTO income_source (name, owner) VALUES ('Partner Salary', 'partner')"
    )
    partner_source = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    # My income: two paychecks per month totaling $6000
    for i in range(1, 7):
        month = f'2025-{i:02d}'
        db.execute(
            'INSERT INTO income_history (source_id, month, pay_date, gross_amount) VALUES (?, ?, ?, ?)',
            (my_source, month, f'{month}-01', 300000)  # $3000
        )
        db.execute(
            'INSERT INTO income_history (source_id, month, pay_date, gross_amount) VALUES (?, ?, ?, ?)',
            (my_source, month, f'{month}-15', 300000)  # $3000
        )
        # Partner: single paycheck $4000
        db.execute(
            'INSERT INTO income_history (source_id, month, pay_date, gross_amount) VALUES (?, ?, ?, ?)',
            (partner_source, month, f'{month}-01', 400000)  # $4000
        )

    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2025-07', 500000, 'draft')"
    )
    db.commit()

    result = calculate_contribution(db, '2025-07')

    # My avg = $6000 (sum of two $3000 paychecks), Partner avg = $4000
    # Partner % = 4000/10000 = 40%
    assert result['partner_pct'] == 40.0
    assert result['partner_share'] == 200000  # 40% of $5000
    assert result['my_share'] == 300000  # 60% of $5000
