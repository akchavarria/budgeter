from flask import Blueprint, render_template, request, redirect, url_for, flash

from db import get_db

bp = Blueprint('savings', __name__)


@bp.route('/')
def overview():
    """All savings buckets with balances and projections."""
    db = get_db()
    buckets = db.execute(
        '''SELECT sb.*,
                  COALESCE((SELECT SUM(actual_amount) FROM savings_entry WHERE bucket_id = sb.id), 0) as balance
           FROM savings_bucket sb
           WHERE sb.is_active = 1
           ORDER BY sb.name'''
    ).fetchall()
    return render_template('savings/overview.html', buckets=buckets)


@bp.route('/add', methods=['POST'])
def add_bucket():
    """Create a new savings bucket."""
    db = get_db()
    name = request.form['name']
    target = request.form.get('target_amount')
    target_amount = int(round(float(target) * 100)) if target else None
    planned_monthly = int(round(float(request.form.get('planned_monthly', 0)) * 100))

    db.execute(
        '''INSERT INTO savings_bucket (name, target_amount, planned_monthly)
           VALUES (?, ?, ?)''',
        (name, target_amount, planned_monthly)
    )
    db.commit()
    flash(f'Savings bucket "{name}" created.', 'success')
    return redirect(url_for('savings.overview'))


@bp.route('/<int:bucket_id>')
def bucket_detail(bucket_id):
    """Single bucket history and details."""
    db = get_db()
    bucket = db.execute(
        'SELECT * FROM savings_bucket WHERE id = ?', (bucket_id,)
    ).fetchone()
    if not bucket:
        flash('Bucket not found.', 'error')
        return redirect(url_for('savings.overview'))

    entries = db.execute(
        '''SELECT se.*, bm.month
           FROM savings_entry se
           JOIN budget_month bm ON se.month_id = bm.id
           WHERE se.bucket_id = ?
           ORDER BY bm.month DESC''',
        (bucket_id,)
    ).fetchall()

    balance = db.execute(
        'SELECT COALESCE(SUM(actual_amount), 0) as total FROM savings_entry WHERE bucket_id = ?',
        (bucket_id,)
    ).fetchone()['total']

    return render_template('savings/bucket_detail.html',
                           bucket=bucket, entries=entries, balance=balance)


@bp.route('/<int:bucket_id>/contribute', methods=['POST'])
def contribute(bucket_id):
    """Add a contribution to a savings bucket."""
    db = get_db()
    month_id = request.form['month_id']
    actual_amount = int(round(float(request.form['amount']) * 100))

    # Upsert entry
    existing = db.execute(
        'SELECT id FROM savings_entry WHERE bucket_id = ? AND month_id = ?',
        (bucket_id, month_id)
    ).fetchone()

    if existing:
        db.execute(
            'UPDATE savings_entry SET actual_amount = actual_amount + ? WHERE id = ?',
            (actual_amount, existing['id'])
        )
    else:
        planned = db.execute(
            'SELECT planned_monthly FROM savings_bucket WHERE id = ?',
            (bucket_id,)
        ).fetchone()['planned_monthly']
        db.execute(
            '''INSERT INTO savings_entry (bucket_id, month_id, planned_amount, actual_amount)
               VALUES (?, ?, ?, ?)''',
            (bucket_id, month_id, planned, actual_amount)
        )

    db.commit()
    flash('Contribution recorded.', 'success')
    return redirect(url_for('savings.bucket_detail', bucket_id=bucket_id))
