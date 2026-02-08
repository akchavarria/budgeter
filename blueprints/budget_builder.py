from flask import Blueprint, render_template, request, redirect, url_for, flash

from db import get_db

bp = Blueprint('budget_builder', __name__)


@bp.route('/')
def line_items():
    """Manage budget line items."""
    db = get_db()
    items = db.execute(
        '''SELECT bli.*, c.name as category_name, cm.name as major_category
           FROM budget_line_item bli
           LEFT JOIN category c ON bli.category_id = c.id
           LEFT JOIN category_major cm ON c.major_category_id = cm.id
           ORDER BY bli.sort_order, bli.name'''
    ).fetchall()
    categories = db.execute(
        '''SELECT c.id, c.name, cm.name as major_name
           FROM category c
           JOIN category_major cm ON c.major_category_id = cm.id
           WHERE c.is_active = 1
           ORDER BY cm.sort_order, c.name'''
    ).fetchall()
    return render_template('budget/line_items.html', items=items, categories=categories)


@bp.route('/add', methods=['POST'])
def add_item():
    """Add a new budget line item."""
    db = get_db()
    name = request.form['name']
    daily_rate = int(round(float(request.form['daily_rate']) * 100))
    category_id = request.form.get('category_id', type=int)
    budget_owner = request.form.get('budget_owner', 'joint')

    db.execute(
        '''INSERT INTO budget_line_item (name, daily_rate, category_id, budget_owner)
           VALUES (?, ?, ?, ?)''',
        (name, daily_rate, category_id, budget_owner)
    )
    db.commit()
    flash(f'Line item "{name}" added.', 'success')
    return redirect(url_for('budget_builder.line_items'))


@bp.route('/<int:item_id>/edit', methods=['POST'])
def edit_item(item_id):
    """Edit a budget line item."""
    db = get_db()
    name = request.form['name']
    daily_rate = int(round(float(request.form['daily_rate']) * 100))
    category_id = request.form.get('category_id', type=int)
    budget_owner = request.form.get('budget_owner', 'joint')
    is_active = 1 if request.form.get('is_active') else 0

    db.execute(
        '''UPDATE budget_line_item
           SET name=?, daily_rate=?, category_id=?, budget_owner=?, is_active=?
           WHERE id=?''',
        (name, daily_rate, category_id, budget_owner, is_active, item_id)
    )
    db.commit()
    flash(f'Line item "{name}" updated.', 'success')
    return redirect(url_for('budget_builder.line_items'))


@bp.route('/<int:item_id>/delete', methods=['POST'])
def delete_item(item_id):
    """Delete a budget line item."""
    db = get_db()
    db.execute('DELETE FROM budget_line_item WHERE id = ?', (item_id,))
    db.commit()
    flash('Line item deleted.', 'success')
    return redirect(url_for('budget_builder.line_items'))


@bp.route('/recalculate/<int:month_id>', methods=['POST'])
def recalculate(month_id):
    """Recalculate budgets for a month from line items + expected bills."""
    db = get_db()
    month = db.execute(
        'SELECT * FROM budget_month WHERE id = ?', (month_id,)
    ).fetchone()
    if not month:
        flash('Month not found.', 'error')
        return redirect(url_for('months.list_months'))

    from services.budget_builder import recalculate_month_budgets
    total = recalculate_month_budgets(db, month_id)
    db.commit()
    flash(f'Budgets recalculated. Total: ${total/100:.2f}', 'success')
    return redirect(url_for('months.detail', month_id=month_id))
