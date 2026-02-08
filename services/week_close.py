"""Service for closing a budget week.

Calculates actual spending, surplus/deficit, and updates the pot.
"""


def calculate_actual(db, week_id):
    """Calculate live actual spending for a week (sum of joint positive transactions)."""
    row = db.execute(
        '''SELECT COALESCE(SUM(amount), 0) as total
           FROM "transaction"
           WHERE week_id = ? AND budget_owner = 'joint' AND amount > 0''',
        (week_id,)
    ).fetchone()
    return row['total']


def close_week(db, week_id):
    """Close a week and calculate surplus/deficit.

    Returns dict with surplus_deficit or error.
    """
    week = db.execute(
        'SELECT * FROM budget_week WHERE id = ?', (week_id,)
    ).fetchone()
    if not week:
        return {'error': 'Week not found.'}

    if week['status'] == 'closed':
        return {'error': 'Week is already closed.'}

    actual = calculate_actual(db, week_id)

    surplus_deficit = week['budget_amount'] - actual

    db.execute(
        '''UPDATE budget_week
           SET actual_amount = ?, surplus_deficit = ?,
               status = 'closed', closed_at = datetime('now')
           WHERE id = ?''',
        (actual, surplus_deficit, week_id)
    )

    return {'surplus_deficit': surplus_deficit, 'actual': actual}
