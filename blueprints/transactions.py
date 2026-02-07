from flask import Blueprint, render_template, request, redirect, url_for, flash

from db import get_db

bp = Blueprint('transactions', __name__)


@bp.route('/')
def list_transactions():
    """List transactions with optional filters."""
    db = get_db()

    # Build filter conditions
    conditions = []
    params = []

    month_id = request.args.get('month_id', type=int)
    if month_id:
        conditions.append('t.month_id = ?')
        params.append(month_id)

    week_id = request.args.get('week_id', type=int)
    if week_id:
        conditions.append('t.week_id = ?')
        params.append(week_id)

    category_id = request.args.get('category_id', type=int)
    if category_id:
        conditions.append('t.category_id = ?')
        params.append(category_id)

    owner = request.args.get('owner')
    if owner:
        conditions.append('t.budget_owner = ?')
        params.append(owner)

    where = ''
    if conditions:
        where = 'WHERE ' + ' AND '.join(conditions)

    transactions = db.execute(
        f'''SELECT t.*, c.name as category_name, cm.name as major_category
            FROM "transaction" t
            LEFT JOIN category c ON t.category_id = c.id
            LEFT JOIN category_major cm ON c.major_category_id = cm.id
            {where}
            ORDER BY t.date DESC, t.id DESC
            LIMIT 200''',
        params
    ).fetchall()

    # Get filter options
    months = db.execute(
        'SELECT * FROM budget_month ORDER BY month DESC'
    ).fetchall()
    categories = db.execute(
        '''SELECT c.id, c.name, cm.name as major_name
           FROM category c
           JOIN category_major cm ON c.major_category_id = cm.id
           WHERE c.is_active = 1
           ORDER BY cm.sort_order, c.name'''
    ).fetchall()

    return render_template('transactions/list.html',
                           transactions=transactions,
                           months=months,
                           categories=categories,
                           filters=request.args)


@bp.route('/add', methods=['GET', 'POST'])
def add():
    """Add a new transaction."""
    db = get_db()
    if request.method == 'POST':
        date = request.form['date']
        description = request.form['description']
        amount_str = request.form['amount']
        category_id = request.form.get('category_id', type=int)
        budget_owner = request.form.get('budget_owner', 'joint')
        notes = request.form.get('notes', '')

        # Convert dollars to cents
        amount = int(round(float(amount_str) * 100))

        # Find which week this falls in
        week = db.execute(
            '''SELECT bw.id, bw.month_id FROM budget_week bw
               JOIN budget_month bm ON bw.month_id = bm.id
               WHERE ? BETWEEN bw.start_date AND bw.end_date
               LIMIT 1''',
            (date,)
        ).fetchone()

        week_id = week['id'] if week else None
        month_id = week['month_id'] if week else None

        db.execute(
            '''INSERT INTO "transaction"
               (date, description, amount, category_id, week_id, month_id,
                budget_owner, source, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, 'manual', ?)''',
            (date, description, amount, category_id, week_id, month_id,
             budget_owner, notes)
        )

        # Apply auto-categorization rule learning
        if category_id and description:
            from services.categorizer import learn_rule
            learn_rule(db, description, category_id)

        db.commit()
        flash('Transaction added.', 'success')

        if week_id:
            return redirect(url_for('weeks.detail', week_id=week_id))
        return redirect(url_for('transactions.list_transactions'))

    categories = db.execute(
        '''SELECT c.id, c.name, cm.name as major_name
           FROM category c
           JOIN category_major cm ON c.major_category_id = cm.id
           WHERE c.is_active = 1
           ORDER BY cm.sort_order, c.name'''
    ).fetchall()
    return render_template('transactions/form.html', categories=categories,
                           transaction=None)


@bp.route('/<int:txn_id>/edit', methods=['GET', 'POST'])
def edit(txn_id):
    """Edit an existing transaction."""
    db = get_db()
    txn = db.execute(
        'SELECT * FROM "transaction" WHERE id = ?', (txn_id,)
    ).fetchone()
    if not txn:
        flash('Transaction not found.', 'error')
        return redirect(url_for('transactions.list_transactions'))

    if request.method == 'POST':
        date = request.form['date']
        description = request.form['description']
        amount = int(round(float(request.form['amount']) * 100))
        category_id = request.form.get('category_id', type=int)
        budget_owner = request.form.get('budget_owner', 'joint')
        notes = request.form.get('notes', '')

        # Re-determine week
        week = db.execute(
            '''SELECT bw.id, bw.month_id FROM budget_week bw
               JOIN budget_month bm ON bw.month_id = bm.id
               WHERE ? BETWEEN bw.start_date AND bw.end_date
               LIMIT 1''',
            (date,)
        ).fetchone()
        week_id = week['id'] if week else None
        month_id = week['month_id'] if week else None

        db.execute(
            '''UPDATE "transaction"
               SET date=?, description=?, amount=?, category_id=?,
                   week_id=?, month_id=?, budget_owner=?, notes=?
               WHERE id=?''',
            (date, description, amount, category_id,
             week_id, month_id, budget_owner, notes, txn_id)
        )
        db.commit()
        flash('Transaction updated.', 'success')
        return redirect(url_for('transactions.list_transactions'))

    categories = db.execute(
        '''SELECT c.id, c.name, cm.name as major_name
           FROM category c
           JOIN category_major cm ON c.major_category_id = cm.id
           WHERE c.is_active = 1
           ORDER BY cm.sort_order, c.name'''
    ).fetchall()
    return render_template('transactions/form.html',
                           categories=categories, transaction=txn)


@bp.route('/<int:txn_id>/delete', methods=['POST'])
def delete(txn_id):
    """Delete a transaction."""
    db = get_db()
    db.execute('DELETE FROM "transaction" WHERE id = ?', (txn_id,))
    db.commit()
    flash('Transaction deleted.', 'success')
    return redirect(url_for('transactions.list_transactions'))
