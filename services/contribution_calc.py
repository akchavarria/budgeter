"""Service for calculating partner contribution to joint budget.

Formula: partner_share = total_joint_budget * (partner_6mo_avg / (my_6mo_avg + partner_6mo_avg))
"""


def calculate_contribution(db, month_str):
    """Calculate partner's share of the joint budget for a given month.

    Uses 6-month rolling average of gross income for both partners.
    Returns dict with calculation details.
    """
    # Get the 6 most recent months of income for each owner
    # SUM gross_amount per month to handle multiple pay dates in one month
    my_incomes = db.execute(
        '''SELECT SUM(ih.gross_amount) as gross_amount
           FROM income_history ih
           JOIN income_source ins ON ih.source_id = ins.id
           WHERE ins.owner = 'me' AND ih.month < ?
           GROUP BY ih.month
           ORDER BY ih.month DESC
           LIMIT 6''',
        (month_str,)
    ).fetchall()

    partner_incomes = db.execute(
        '''SELECT SUM(ih.gross_amount) as gross_amount
           FROM income_history ih
           JOIN income_source ins ON ih.source_id = ins.id
           WHERE ins.owner = 'partner' AND ih.month < ?
           GROUP BY ih.month
           ORDER BY ih.month DESC
           LIMIT 6''',
        (month_str,)
    ).fetchall()

    my_avg = _average([row['gross_amount'] for row in my_incomes])
    partner_avg = _average([row['gross_amount'] for row in partner_incomes])
    total_avg = my_avg + partner_avg

    # Get total joint budget for the month
    month_row = db.execute(
        'SELECT total_budget FROM budget_month WHERE month = ?',
        (month_str,)
    ).fetchone()
    total_budget = month_row['total_budget'] if month_row else 0

    if total_avg > 0:
        partner_share = int(total_budget * partner_avg / total_avg)
        my_share = total_budget - partner_share
        partner_pct = partner_avg / total_avg * 100
    else:
        partner_share = total_budget // 2
        my_share = total_budget - partner_share
        partner_pct = 50.0

    return {
        'my_6mo_avg': my_avg,
        'partner_6mo_avg': partner_avg,
        'my_share': my_share,
        'partner_share': partner_share,
        'partner_pct': round(partner_pct, 1),
        'total_budget': total_budget,
        'months_of_data': {
            'me': len(my_incomes),
            'partner': len(partner_incomes),
        },
    }


def _average(amounts):
    """Calculate average of a list of amounts, or 0 if empty."""
    if not amounts:
        return 0
    return sum(amounts) // len(amounts)
