from flask import Blueprint, render_template, request, redirect, url_for, flash

from db import get_db

bp = Blueprint('months', __name__)


@bp.route('/')
def list_months():
    """List all budget months."""
    db = get_db()
    months = db.execute(
        'SELECT * FROM budget_month ORDER BY month DESC'
    ).fetchall()
    return render_template('month/detail.html', months=months, month=None)


@bp.route('/setup', methods=['GET', 'POST'])
def setup():
    """Set up a new budget month."""
    db = get_db()
    if request.method == 'POST':
        month = request.form['month']  # YYYY-MM

        # Check if already exists
        existing = db.execute(
            'SELECT id FROM budget_month WHERE month = ?', (month,)
        ).fetchone()
        if existing:
            flash(f'Month {month} already exists.', 'error')
            return redirect(url_for('months.detail', month_id=existing['id']))

        # Create the month record
        cursor = db.execute(
            '''INSERT INTO budget_month (month, status) VALUES (?, 'draft')''',
            (month,)
        )
        month_id = cursor.lastrowid

        # Generate weeks and expected bills via service
        from services.month_setup import generate_weeks, generate_expected_bills
        generate_weeks(db, month_id, month)
        generate_expected_bills(db, month_id, month)

        db.commit()
        flash(f'Month {month} created successfully.', 'success')
        return redirect(url_for('months.detail', month_id=month_id))

    return render_template('month/setup.html')


@bp.route('/<int:month_id>')
def detail(month_id):
    """Month detail: weekly breakdown, category totals."""
    db = get_db()
    month = db.execute(
        'SELECT * FROM budget_month WHERE id = ?', (month_id,)
    ).fetchone()
    if not month:
        flash('Month not found.', 'error')
        return redirect(url_for('months.list_months'))

    weeks = db.execute(
        '''SELECT * FROM budget_week
           WHERE month_id = ? ORDER BY week_number''',
        (month_id,)
    ).fetchall()

    # Category spending breakdown for this month
    categories = db.execute(
        '''SELECT cm.name as major_name, c.name as category_name,
                  COALESCE(SUM(t.amount), 0) as total
           FROM "transaction" t
           JOIN category c ON t.category_id = c.id
           JOIN category_major cm ON c.major_category_id = cm.id
           WHERE t.month_id = ? AND t.amount > 0
           GROUP BY cm.name, c.name
           ORDER BY cm.sort_order, total DESC''',
        (month_id,)
    ).fetchall()

    months = db.execute(
        'SELECT * FROM budget_month ORDER BY month DESC'
    ).fetchall()

    return render_template('month/detail.html',
                           month=month, weeks=weeks,
                           categories=categories, months=months)
