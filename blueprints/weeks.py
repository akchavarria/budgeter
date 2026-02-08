from flask import Blueprint, render_template, request, redirect, url_for, flash

from db import get_db

bp = Blueprint('weeks', __name__)


@bp.route('/<int:week_id>')
def detail(week_id):
    """Week detail: transactions, budget vs actual, close button."""
    db = get_db()
    week = db.execute(
        'SELECT * FROM budget_week WHERE id = ?', (week_id,)
    ).fetchone()
    if not week:
        flash('Week not found.', 'error')
        return redirect(url_for('dashboard.index'))

    # For open weeks, compute live actual from transactions
    week = dict(week)
    if week['status'] == 'open':
        from services.week_close import calculate_actual
        week['actual_amount'] = calculate_actual(db, week['id'])

    month = db.execute(
        'SELECT * FROM budget_month WHERE id = ?', (week['month_id'],)
    ).fetchone()

    transactions = db.execute(
        '''SELECT t.*, c.name as category_name, cm.name as major_category
           FROM "transaction" t
           LEFT JOIN category c ON t.category_id = c.id
           LEFT JOIN category_major cm ON c.major_category_id = cm.id
           WHERE t.week_id = ?
           ORDER BY t.date, t.id''',
        (week_id,)
    ).fetchall()

    expected_bills = db.execute(
        '''SELECT eb.*, bs.name as bill_name
           FROM expected_bill eb
           JOIN bill_schedule bs ON eb.schedule_id = bs.id
           WHERE eb.week_id = ?
           ORDER BY eb.expected_date''',
        (week_id,)
    ).fetchall()

    return render_template('week/detail.html',
                           week=week, month=month,
                           transactions=transactions,
                           expected_bills=expected_bills)


@bp.route('/<int:week_id>/close', methods=['POST'])
def close_week(week_id):
    """Close a week: calculate surplus/deficit, update pot."""
    db = get_db()
    from services.week_close import close_week as do_close
    result = do_close(db, week_id)
    db.commit()

    if result.get('error'):
        flash(result['error'], 'error')
    else:
        surplus = result['surplus_deficit']
        direction = 'surplus' if surplus >= 0 else 'deficit'
        amount = abs(surplus) / 100
        flash(f'Week closed with ${amount:.2f} {direction}.', 'success')

    return redirect(url_for('weeks.detail', week_id=week_id))
