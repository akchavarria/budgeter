from flask import Blueprint, render_template, request, redirect, url_for, flash

from db import get_db

bp = Blueprint('bills', __name__)


def _get_categories(db):
    """Get active categories for dropdown."""
    return db.execute(
        '''SELECT c.id, c.name, cm.name as major_name
           FROM category c
           JOIN category_major cm ON c.major_category_id = cm.id
           WHERE c.is_active = 1
           ORDER BY cm.sort_order, c.name'''
    ).fetchall()


@bp.route('/')
def schedules():
    """Manage recurring bill schedules."""
    db = get_db()
    bills = db.execute(
        '''SELECT bs.*, c.name as category_name, cm.name as major_category
           FROM bill_schedule bs
           LEFT JOIN category c ON bs.category_id = c.id
           LEFT JOIN category_major cm ON c.major_category_id = cm.id
           ORDER BY bs.budget_owner, bs.name'''
    ).fetchall()
    categories = _get_categories(db)
    return render_template('bills/schedules.html', bills=bills, categories=categories)


@bp.route('/add', methods=['GET', 'POST'])
def add_schedule():
    """Add a new bill schedule."""
    db = get_db()
    if request.method == 'POST':
        name = request.form['name']
        amount = int(round(float(request.form['amount']) * 100))
        cadence = request.form['cadence']
        anchor_date = request.form.get('anchor_date', '').strip() or None
        every_n = request.form.get('every_n', 1, type=int) or 1
        pct_increase_str = request.form.get('pct_increase', '').strip()
        pct_increase = float(pct_increase_str) if pct_increase_str else None
        category_id = request.form.get('category_id', type=int)
        budget_owner = request.form.get('budget_owner', 'joint')
        description_pattern = request.form.get('description_pattern', '').strip() or None

        db.execute(
            '''INSERT INTO bill_schedule
               (name, amount, cadence, anchor_date, every_n, pct_increase,
                category_id, budget_owner, description_pattern)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
            (name, amount, cadence, anchor_date, every_n, pct_increase,
             category_id, budget_owner, description_pattern)
        )
        db.commit()
        flash(f'Bill schedule "{name}" created.', 'success')
        return redirect(url_for('bills.schedules'))

    categories = _get_categories(db)
    return render_template('bills/schedules.html', bills=[], categories=categories,
                           adding=True)


@bp.route('/<int:bill_id>/edit', methods=['POST'])
def edit_schedule(bill_id):
    """Edit a bill schedule."""
    db = get_db()
    name = request.form['name']
    amount = int(round(float(request.form['amount']) * 100))
    cadence = request.form['cadence']
    anchor_date = request.form.get('anchor_date', '').strip() or None
    every_n = request.form.get('every_n', 1, type=int) or 1
    pct_increase_str = request.form.get('pct_increase', '').strip()
    pct_increase = float(pct_increase_str) if pct_increase_str else None
    category_id = request.form.get('category_id', type=int)
    budget_owner = request.form.get('budget_owner', 'joint')
    description_pattern = request.form.get('description_pattern', '').strip() or None
    is_active = 1 if request.form.get('is_active') else 0

    db.execute(
        '''UPDATE bill_schedule
           SET name=?, amount=?, cadence=?, anchor_date=?, every_n=?, pct_increase=?,
               category_id=?, budget_owner=?, description_pattern=?, is_active=?
           WHERE id=?''',
        (name, amount, cadence, anchor_date, every_n, pct_increase,
         category_id, budget_owner, description_pattern, is_active, bill_id)
    )
    db.commit()
    flash(f'Bill schedule "{name}" updated.', 'success')
    return redirect(url_for('bills.schedules'))


@bp.route('/<int:bill_id>/delete', methods=['POST'])
def delete_schedule(bill_id):
    """Delete a bill schedule."""
    db = get_db()
    db.execute('DELETE FROM bill_schedule WHERE id = ?', (bill_id,))
    db.commit()
    flash('Bill schedule deleted.', 'success')
    return redirect(url_for('bills.schedules'))


@bp.route('/expected')
def expected():
    """View expected bills for a specific month."""
    db = get_db()
    month_id = request.args.get('month_id', type=int)
    bills = []
    month = None
    if month_id:
        month = db.execute(
            'SELECT * FROM budget_month WHERE id = ?', (month_id,)
        ).fetchone()
        bills = db.execute(
            '''SELECT eb.*, bs.name as bill_name, bs.budget_owner
               FROM expected_bill eb
               JOIN bill_schedule bs ON eb.schedule_id = bs.id
               WHERE eb.month_id = ?
               ORDER BY eb.expected_date''',
            (month_id,)
        ).fetchall()

    months = db.execute(
        'SELECT * FROM budget_month ORDER BY month DESC'
    ).fetchall()
    return render_template('bills/expected.html',
                           bills=bills, month=month, months=months)
