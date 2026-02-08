"""Service for building weekly budgets from daily-rate line items + expected bills."""


def calculate_week_budget(db, week_id):
    """Calculate budget for a week: sum of (daily_rate * num_days) for active joint
    line items + sum of expected bill amounts in the week.
    """
    week = db.execute(
        'SELECT * FROM budget_week WHERE id = ?', (week_id,)
    ).fetchone()
    if not week:
        return 0

    num_days = week['num_days']

    # Sum daily_rate * num_days for active joint line items
    row = db.execute(
        '''SELECT COALESCE(SUM(daily_rate), 0) as total_daily
           FROM budget_line_item
           WHERE is_active = 1 AND budget_owner = 'joint' '''
    ).fetchone()
    line_item_total = row['total_daily'] * num_days

    # Sum expected bill amounts for this week
    row = db.execute(
        '''SELECT COALESCE(SUM(eb.expected_amount), 0) as total_bills
           FROM expected_bill eb
           JOIN bill_schedule bs ON eb.schedule_id = bs.id
           WHERE eb.week_id = ? AND bs.budget_owner = 'joint' ''',
        (week_id,)
    ).fetchone()
    bills_total = row['total_bills']

    return line_item_total + bills_total


def recalculate_month_budgets(db, month_id):
    """Recalculate budget_amount for all open weeks and update total_budget."""
    weeks = db.execute(
        'SELECT * FROM budget_week WHERE month_id = ? ORDER BY week_number',
        (month_id,)
    ).fetchall()

    total = 0
    for week in weeks:
        budget = calculate_week_budget(db, week['id'])
        total += budget
        if week['status'] == 'open':
            db.execute(
                'UPDATE budget_week SET budget_amount = ? WHERE id = ?',
                (budget, week['id'])
            )

    db.execute(
        'UPDATE budget_month SET total_budget = ? WHERE id = ?',
        (total, month_id)
    )

    return total
