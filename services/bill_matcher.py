"""Service for matching transactions to expected bills.

Suggests matches based on amount proximity, description pattern, and date proximity.
"""


def find_matches(db, transaction):
    """Find potential expected bill matches for a transaction.

    Scoring:
    - Amount within 10%: +40 points
    - Description pattern match: +40 points
    - Date within 7 days: +20 points (scaled by proximity)

    Returns list of (expected_bill, score) tuples, sorted by score desc.
    """
    # Get pending expected bills in the same month
    bills = db.execute(
        '''SELECT eb.*, bs.name as bill_name, bs.description_pattern, bs.amount as scheduled_amount
           FROM expected_bill eb
           JOIN bill_schedule bs ON eb.schedule_id = bs.id
           WHERE eb.status = 'pending'
             AND eb.month_id = ?''',
        (transaction['month_id'],)
    ).fetchall()

    matches = []
    for bill in bills:
        score = _score_match(transaction, bill)
        if score > 20:  # minimum threshold
            matches.append({'bill': dict(bill), 'score': score})

    matches.sort(key=lambda m: m['score'], reverse=True)
    return matches


def _score_match(transaction, bill):
    """Calculate match score between a transaction and expected bill."""
    score = 0
    txn_amount = abs(transaction['amount'])
    bill_amount = bill['expected_amount']

    # Amount proximity (within 10%)
    if bill_amount > 0:
        ratio = txn_amount / bill_amount
        if 0.9 <= ratio <= 1.1:
            score += 40
        elif 0.8 <= ratio <= 1.2:
            score += 20

    # Description pattern match
    pattern = bill['description_pattern']
    if pattern and transaction['description']:
        if pattern.upper() in transaction['description'].upper():
            score += 40

    # Date proximity (within 7 days)
    if transaction['date'] and bill['expected_date']:
        from datetime import date as dt_date
        txn_date = dt_date.fromisoformat(transaction['date'])
        bill_date = dt_date.fromisoformat(bill['expected_date'])
        days_diff = abs((txn_date - bill_date).days)
        if days_diff <= 7:
            score += int(20 * (1 - days_diff / 7))

    return score


def confirm_match(db, transaction_id, expected_bill_id):
    """Confirm a match between a transaction and an expected bill."""
    db.execute(
        '''UPDATE expected_bill
           SET status = 'matched', matched_transaction_id = ?,
               actual_amount = (SELECT amount FROM "transaction" WHERE id = ?)
           WHERE id = ?''',
        (transaction_id, transaction_id, expected_bill_id)
    )
    db.execute(
        '''UPDATE "transaction"
           SET expected_bill_id = ?
           WHERE id = ?''',
        (expected_bill_id, transaction_id)
    )
