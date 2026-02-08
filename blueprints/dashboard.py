from flask import Blueprint, render_template

from db import get_db

bp = Blueprint('dashboard', __name__)


@bp.route('/')
def index():
    """Main dashboard: current month overview, pot status, upcoming bills."""
    db = get_db()

    # Get the most recent active or draft month
    current_month = db.execute(
        '''SELECT * FROM budget_month
           WHERE status IN ('active', 'draft')
           ORDER BY month DESC LIMIT 1'''
    ).fetchone()

    weeks = []
    monthly_pot = 0
    if current_month:
        from services.week_close import calculate_actual
        raw_weeks = db.execute(
            '''SELECT * FROM budget_week
               WHERE month_id = ? ORDER BY week_number''',
            (current_month['id'],)
        ).fetchall()
        # For open weeks, compute live actual from transactions
        weeks = []
        for w in raw_weeks:
            w = dict(w)
            if w['status'] == 'open':
                w['actual_amount'] = calculate_actual(db, w['id'])
            weeks.append(w)
        # Monthly pot = sum of surplus/deficit from closed weeks
        row = db.execute(
            '''SELECT COALESCE(SUM(surplus_deficit), 0) as pot
               FROM budget_week
               WHERE month_id = ? AND status = 'closed' ''',
            (current_month['id'],)
        ).fetchone()
        monthly_pot = row['pot']

    # Cumulative pot = sum across all closed weeks ever
    row = db.execute(
        '''SELECT COALESCE(SUM(surplus_deficit), 0) as pot
           FROM budget_week WHERE status = 'closed' '''
    ).fetchone()
    cumulative_pot = row['pot']

    # Upcoming expected bills (pending, next 14 days)
    upcoming_bills = db.execute(
        '''SELECT eb.*, bs.name as bill_name
           FROM expected_bill eb
           JOIN bill_schedule bs ON eb.schedule_id = bs.id
           WHERE eb.status = 'pending'
           ORDER BY eb.expected_date LIMIT 10'''
    ).fetchall()

    # Savings bucket summaries
    savings = db.execute(
        '''SELECT sb.*,
                  COALESCE((SELECT SUM(actual_amount) FROM savings_entry WHERE bucket_id = sb.id), 0) as balance
           FROM savings_bucket sb
           WHERE sb.is_active = 1
           ORDER BY sb.name'''
    ).fetchall()

    return render_template('dashboard.html',
                           current_month=current_month,
                           weeks=weeks,
                           monthly_pot=monthly_pot,
                           cumulative_pot=cumulative_pot,
                           upcoming_bills=upcoming_bills,
                           savings=savings)
