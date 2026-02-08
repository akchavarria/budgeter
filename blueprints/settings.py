from flask import Blueprint, render_template, request, redirect, url_for, flash

from db import get_db

bp = Blueprint('settings', __name__)


@bp.route('/')
def index():
    """App settings: income sources, projections, preferences."""
    db = get_db()
    sources = db.execute(
        'SELECT * FROM income_source ORDER BY owner, name'
    ).fetchall()

    # Get recent income history
    history = db.execute(
        '''SELECT ih.*, ins.name as source_name, ins.owner
           FROM income_history ih
           JOIN income_source ins ON ih.source_id = ins.id
           ORDER BY ih.month DESC, ins.owner, ins.name
           LIMIT 24'''
    ).fetchall()

    # Get projections
    projections = db.execute(
        '''SELECT ip.*, ins.name as source_name, ins.owner
           FROM income_projection ip
           JOIN income_source ins ON ip.source_id = ins.id
           ORDER BY ip.month, ins.owner, ins.name'''
    ).fetchall()

    # App settings
    settings = {}
    for row in db.execute('SELECT key, value FROM settings').fetchall():
        settings[row['key']] = row['value']

    return render_template('settings/index.html',
                           sources=sources, history=history,
                           projections=projections, settings=settings)


@bp.route('/income-source/add', methods=['POST'])
def add_income_source():
    """Add a new income source."""
    db = get_db()
    name = request.form['name']
    owner = request.form['owner']
    db.execute(
        'INSERT INTO income_source (name, owner) VALUES (?, ?)',
        (name, owner)
    )
    db.commit()
    flash(f'Income source "{name}" added.', 'success')
    return redirect(url_for('settings.index'))


@bp.route('/income-history/add', methods=['POST'])
def add_income_history():
    """Record actual income for a pay date."""
    db = get_db()
    source_id = request.form['source_id']
    pay_date = request.form['pay_date']  # YYYY-MM-DD
    month = pay_date[:7]  # Derive YYYY-MM from pay_date
    gross = int(round(float(request.form['gross_amount']) * 100))
    net_str = request.form.get('net_amount', '').strip()
    net = int(round(float(net_str) * 100)) if net_str else None

    db.execute(
        '''INSERT OR REPLACE INTO income_history
           (source_id, month, pay_date, gross_amount, net_amount)
           VALUES (?, ?, ?, ?, ?)''',
        (source_id, month, pay_date, gross, net)
    )
    db.commit()
    flash('Income recorded.', 'success')
    return redirect(url_for('settings.index'))


@bp.route('/income-projection/add', methods=['POST'])
def add_income_projection():
    """Add or update income projection."""
    db = get_db()
    source_id = request.form['source_id']
    month = request.form['month']
    gross = int(round(float(request.form['gross_amount']) * 100))
    net_str = request.form.get('net_amount', '').strip()
    net = int(round(float(net_str) * 100)) if net_str else None

    db.execute(
        '''INSERT OR REPLACE INTO income_projection
           (source_id, month, gross_amount, net_amount)
           VALUES (?, ?, ?, ?)''',
        (source_id, month, gross, net)
    )
    db.commit()
    flash('Projection saved.', 'success')
    return redirect(url_for('settings.index'))


@bp.route('/update', methods=['POST'])
def update_settings():
    """Update app settings (key/value pairs)."""
    db = get_db()
    for key in request.form:
        if key.startswith('setting_'):
            setting_key = key[8:]  # strip 'setting_' prefix
            value = request.form[key]
            db.execute(
                'INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)',
                (setting_key, value)
            )
    db.commit()
    flash('Settings updated.', 'success')
    return redirect(url_for('settings.index'))
