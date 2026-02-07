from flask import Blueprint, render_template, request, redirect, url_for, flash

from db import get_db

bp = Blueprint('categories', __name__)


@bp.route('/')
def manage():
    """Manage major and granular categories, plus auto-categorization rules."""
    db = get_db()
    majors = db.execute(
        'SELECT * FROM category_major ORDER BY sort_order'
    ).fetchall()

    categories = db.execute(
        '''SELECT c.*, cm.name as major_name
           FROM category c
           JOIN category_major cm ON c.major_category_id = cm.id
           ORDER BY cm.sort_order, c.name'''
    ).fetchall()

    rules = db.execute(
        '''SELECT cr.*, c.name as category_name, cm.name as major_name
           FROM category_rule cr
           JOIN category c ON cr.category_id = c.id
           JOIN category_major cm ON c.major_category_id = cm.id
           ORDER BY cr.priority DESC, cr.pattern'''
    ).fetchall()

    return render_template('categories/manage.html',
                           majors=majors, categories=categories, rules=rules)


@bp.route('/add-major', methods=['POST'])
def add_major():
    """Add a new major category."""
    db = get_db()
    name = request.form['name']
    max_order = db.execute(
        'SELECT COALESCE(MAX(sort_order), 0) + 1 as next_order FROM category_major'
    ).fetchone()['next_order']
    db.execute(
        'INSERT INTO category_major (name, sort_order) VALUES (?, ?)',
        (name, max_order)
    )
    db.commit()
    flash(f'Major category "{name}" added.', 'success')
    return redirect(url_for('categories.manage'))


@bp.route('/add', methods=['POST'])
def add_category():
    """Add a new granular category."""
    db = get_db()
    name = request.form['name']
    major_id = request.form['major_category_id']
    db.execute(
        'INSERT OR IGNORE INTO category (name, major_category_id) VALUES (?, ?)',
        (name, major_id)
    )
    db.commit()
    flash(f'Category "{name}" added.', 'success')
    return redirect(url_for('categories.manage'))


@bp.route('/rules/add', methods=['POST'])
def add_rule():
    """Add an auto-categorization rule."""
    db = get_db()
    pattern = request.form['pattern']
    category_id = request.form['category_id']
    is_regex = 1 if request.form.get('is_regex') else 0
    priority = request.form.get('priority', 0, type=int)

    db.execute(
        '''INSERT INTO category_rule (pattern, category_id, is_regex, priority)
           VALUES (?, ?, ?, ?)''',
        (pattern, category_id, is_regex, priority)
    )
    db.commit()
    flash('Categorization rule added.', 'success')
    return redirect(url_for('categories.manage'))


@bp.route('/rules/<int:rule_id>/delete', methods=['POST'])
def delete_rule(rule_id):
    """Delete an auto-categorization rule."""
    db = get_db()
    db.execute('DELETE FROM category_rule WHERE id = ?', (rule_id,))
    db.commit()
    flash('Rule deleted.', 'success')
    return redirect(url_for('categories.manage'))
