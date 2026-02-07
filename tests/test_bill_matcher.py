"""Tests for bill matching service."""

from services.bill_matcher import find_matches, confirm_match


def test_match_by_amount_and_description(db):
    """Should score highly when both amount and description match."""
    # Set up month
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 100000, 'active')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    # Create bill schedule with description pattern
    db.execute(
        '''INSERT INTO bill_schedule
           (name, amount, cadence, day_of_month, budget_owner, description_pattern)
           VALUES ('Electric', 12000, 'monthly', 15, 'joint', 'POWER COMPANY')'''
    )
    schedule_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    # Create expected bill
    db.execute(
        '''INSERT INTO expected_bill
           (schedule_id, month_id, expected_date, expected_amount, status)
           VALUES (?, ?, '2026-04-15', 12000, 'pending')''',
        (schedule_id, month_id)
    )
    db.commit()

    # Transaction that matches
    txn = {
        'amount': 11800,  # within 10%
        'description': 'POWER COMPANY PAYMENT',
        'date': '2026-04-14',
        'month_id': month_id,
    }

    matches = find_matches(db, txn)

    assert len(matches) >= 1
    assert matches[0]['score'] >= 60  # Should get high score


def test_no_match_for_dissimilar_transaction(db):
    """Should not match transactions that are very different."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 100000, 'active')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    db.execute(
        '''INSERT INTO bill_schedule
           (name, amount, cadence, day_of_month, budget_owner, description_pattern)
           VALUES ('Rent', 150000, 'monthly', 1, 'joint', 'LANDLORD')'''
    )
    schedule_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    db.execute(
        '''INSERT INTO expected_bill
           (schedule_id, month_id, expected_date, expected_amount, status)
           VALUES (?, ?, '2026-04-01', 150000, 'pending')''',
        (schedule_id, month_id)
    )
    db.commit()

    # Very different transaction
    txn = {
        'amount': 500,  # $5 vs $1500
        'description': 'COFFEE SHOP',
        'date': '2026-04-20',
        'month_id': month_id,
    }

    matches = find_matches(db, txn)

    # Should be empty or very low score
    assert len(matches) == 0 or matches[0]['score'] < 20


def test_confirm_match(db):
    """Confirming a match should update both expected bill and transaction."""
    db.execute(
        "INSERT INTO budget_month (month, total_budget, status) VALUES ('2026-04', 100000, 'active')"
    )
    month_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    db.execute(
        '''INSERT INTO bill_schedule (name, amount, cadence, day_of_month, budget_owner)
           VALUES ('Internet', 8000, 'monthly', 5, 'joint')'''
    )
    schedule_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    db.execute(
        '''INSERT INTO expected_bill
           (schedule_id, month_id, expected_date, expected_amount, status)
           VALUES (?, ?, '2026-04-05', 8000, 'pending')''',
        (schedule_id, month_id)
    )
    bill_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]

    db.execute(
        '''INSERT INTO "transaction"
           (date, description, amount, month_id, budget_owner)
           VALUES ('2026-04-05', 'ISP PAYMENT', 8000, ?, 'joint')''',
        (month_id,)
    )
    txn_id = db.execute('SELECT last_insert_rowid()').fetchone()[0]
    db.commit()

    confirm_match(db, txn_id, bill_id)
    db.commit()

    # Check expected bill was updated
    bill = db.execute('SELECT * FROM expected_bill WHERE id = ?', (bill_id,)).fetchone()
    assert bill['status'] == 'matched'
    assert bill['matched_transaction_id'] == txn_id

    # Check transaction was linked
    txn = db.execute('SELECT * FROM "transaction" WHERE id = ?', (txn_id,)).fetchone()
    assert txn['expected_bill_id'] == bill_id
