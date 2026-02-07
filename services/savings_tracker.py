"""Service for savings bucket calculations and projections."""


def get_bucket_balance(db, bucket_id):
    """Get the current balance of a savings bucket."""
    row = db.execute(
        'SELECT COALESCE(SUM(actual_amount), 0) as balance FROM savings_entry WHERE bucket_id = ?',
        (bucket_id,)
    ).fetchone()
    return row['balance']


def get_all_balances(db):
    """Get balances for all active savings buckets."""
    return db.execute(
        '''SELECT sb.id, sb.name, sb.target_amount, sb.planned_monthly,
                  COALESCE(SUM(se.actual_amount), 0) as balance
           FROM savings_bucket sb
           LEFT JOIN savings_entry se ON sb.id = se.bucket_id
           WHERE sb.is_active = 1
           GROUP BY sb.id
           ORDER BY sb.name'''
    ).fetchall()


def project_balance(db, bucket_id, months_ahead=12):
    """Project a bucket's balance N months into the future.

    Assumes planned_monthly contribution continues at current rate.
    Returns list of (month_offset, projected_balance) tuples.
    """
    bucket = db.execute(
        'SELECT * FROM savings_bucket WHERE id = ?', (bucket_id,)
    ).fetchone()
    if not bucket:
        return []

    current_balance = get_bucket_balance(db, bucket_id)
    monthly = bucket['planned_monthly']

    projections = []
    for i in range(1, months_ahead + 1):
        projected = current_balance + (monthly * i)
        projections.append({
            'month_offset': i,
            'projected_balance': projected,
            'at_target': bucket['target_amount'] and projected >= bucket['target_amount'],
        })

    return projections
