from flask import Blueprint, render_template, request, redirect, url_for, flash

from db import get_db

bp = Blueprint('csv_import', __name__)


@bp.route('/', methods=['GET', 'POST'])
def upload():
    """CSV import: upload, map columns, preview, confirm."""
    db = get_db()
    if request.method == 'POST':
        # Handle file upload
        if 'csv_file' not in request.files:
            flash('No file uploaded.', 'error')
            return redirect(url_for('csv_import.upload'))

        file = request.files['csv_file']
        if not file.filename:
            flash('No file selected.', 'error')
            return redirect(url_for('csv_import.upload'))

        account_label = request.form.get('account_label', '').strip()

        from services.csv_processor import process_upload
        result = process_upload(db, file, account_label)
        db.commit()

        if result.get('error'):
            flash(result['error'], 'error')
            return redirect(url_for('csv_import.upload'))

        flash(f'Imported {result["count"]} transactions.', 'success')
        return redirect(url_for('transactions.list_transactions'))

    # Show saved column mappings
    mappings = db.execute(
        'SELECT * FROM csv_column_map ORDER BY account_label'
    ).fetchall()
    return render_template('import/csv.html', mappings=mappings)
