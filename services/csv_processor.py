"""Service for processing CSV bank statement imports.

Handles file parsing, column mapping, auto-categorization, and bill matching.
"""

import csv
import io
from datetime import datetime


def process_upload(db, file, account_label):
    """Process an uploaded CSV file.

    Steps:
    1. Read and parse CSV
    2. Apply column mapping (or detect columns)
    3. Create import record
    4. For each row: create transaction, auto-categorize, suggest bill matches

    Returns dict with count and any errors.
    """
    try:
        content = file.read().decode('utf-8')
    except UnicodeDecodeError:
        content = file.read().decode('latin-1')

    reader = csv.reader(io.StringIO(content))
    rows = list(reader)

    if len(rows) < 2:
        return {'error': 'CSV file has no data rows.'}

    headers = [h.strip().lower() for h in rows[0]]

    # Try to get saved column mapping
    mapping = None
    if account_label:
        mapping = db.execute(
            'SELECT * FROM csv_column_map WHERE account_label = ?',
            (account_label,)
        ).fetchone()

    # Auto-detect columns if no mapping
    if mapping:
        date_col = headers.index(mapping['date_column'].lower()) if mapping['date_column'].lower() in headers else 0
        desc_col = headers.index(mapping['description_column'].lower()) if mapping['description_column'].lower() in headers else 1
        amt_col = headers.index(mapping['amount_column'].lower()) if mapping['amount_column'].lower() in headers else 2
        date_format = mapping['date_format']
        negate = mapping['amount_negate']
    else:
        date_col, desc_col, amt_col = _detect_columns(headers)
        date_format = '%Y-%m-%d'
        negate = False

    # Create import record
    cursor = db.execute(
        '''INSERT INTO csv_import (filename, account_label, row_count)
           VALUES (?, ?, ?)''',
        (file.filename if hasattr(file, 'filename') else 'upload.csv',
         account_label, len(rows) - 1)
    )
    import_id = cursor.lastrowid

    from services.categorizer import auto_categorize

    count = 0
    matched = 0
    categorized = 0

    for row in rows[1:]:
        if len(row) <= max(date_col, desc_col, amt_col):
            continue

        # Parse date
        date_str = row[date_col].strip()
        try:
            parsed_date = datetime.strptime(date_str, date_format).date()
        except ValueError:
            # Try common formats
            for fmt in ('%m/%d/%Y', '%d/%m/%Y', '%Y-%m-%d', '%m-%d-%Y'):
                try:
                    parsed_date = datetime.strptime(date_str, fmt).date()
                    break
                except ValueError:
                    continue
            else:
                continue  # skip unparseable rows

        description = row[desc_col].strip()
        try:
            amount = int(round(float(row[amt_col].strip().replace(',', '').replace('$', '')) * 100))
        except (ValueError, IndexError):
            continue

        if negate:
            amount = -amount

        # Make expenses positive
        if amount < 0:
            amount = -amount

        # Auto-categorize
        category_id = auto_categorize(db, description)
        if category_id:
            categorized += 1

        # Find which week this falls in
        week = db.execute(
            '''SELECT bw.id, bw.month_id FROM budget_week bw
               WHERE ? BETWEEN bw.start_date AND bw.end_date
               LIMIT 1''',
            (parsed_date.isoformat(),)
        ).fetchone()

        week_id = week['id'] if week else None
        month_id = week['month_id'] if week else None

        cursor = db.execute(
            '''INSERT INTO "transaction"
               (date, description, amount, category_id, week_id, month_id,
                budget_owner, source, csv_import_id)
               VALUES (?, ?, ?, ?, ?, ?, 'joint', 'csv_import', ?)''',
            (parsed_date.isoformat(), description, amount, category_id,
             week_id, month_id, import_id)
        )
        count += 1

    # Update import record
    db.execute(
        '''UPDATE csv_import
           SET matched_count = ?, categorized_count = ?
           WHERE id = ?''',
        (matched, categorized, import_id)
    )

    return {'count': count, 'matched': matched, 'categorized': categorized,
            'import_id': import_id}


def _detect_columns(headers):
    """Auto-detect date, description, and amount columns from headers."""
    date_col = 0
    desc_col = 1
    amt_col = 2

    date_keywords = ['date', 'posted', 'transaction date']
    desc_keywords = ['description', 'memo', 'narrative', 'details', 'payee']
    amt_keywords = ['amount', 'debit', 'withdrawal', 'value']

    for i, h in enumerate(headers):
        h_lower = h.lower().strip()
        if any(k in h_lower for k in date_keywords):
            date_col = i
        elif any(k in h_lower for k in desc_keywords):
            desc_col = i
        elif any(k in h_lower for k in amt_keywords):
            amt_col = i

    return date_col, desc_col, amt_col
