"""Service for auto-categorization of transactions.

Manages rules that map description patterns to categories.
When a user categorizes a transaction, a rule is learned.
"""

import re


def auto_categorize(db, description):
    """Try to auto-categorize a transaction based on its description.

    Checks rules in priority order. Returns category_id or None.
    """
    if not description:
        return None

    rules = db.execute(
        '''SELECT * FROM category_rule
           ORDER BY priority DESC, id'''
    ).fetchall()

    description_upper = description.upper()

    for rule in rules:
        pattern = rule['pattern']
        if rule['is_regex']:
            try:
                if re.search(pattern, description, re.IGNORECASE):
                    return rule['category_id']
            except re.error:
                continue
        else:
            if pattern.upper() in description_upper:
                return rule['category_id']

    return None


def learn_rule(db, description, category_id):
    """Learn an auto-categorization rule from a user's categorization.

    Extracts a meaningful pattern from the description (e.g., "STARBUCKS"
    from "STARBUCKS #12345 SEATTLE WA") and creates a rule.
    """
    # Extract the first meaningful word/phrase (remove numbers, locations, etc.)
    pattern = _extract_pattern(description)
    if not pattern or len(pattern) < 3:
        return

    # Check if a rule already exists for this pattern
    existing = db.execute(
        'SELECT id, category_id FROM category_rule WHERE pattern = ?',
        (pattern,)
    ).fetchone()

    if existing:
        if existing['category_id'] != category_id:
            # Update to new category if user re-categorized
            db.execute(
                'UPDATE category_rule SET category_id = ? WHERE id = ?',
                (category_id, existing['id'])
            )
    else:
        db.execute(
            '''INSERT INTO category_rule (pattern, category_id, is_regex, priority)
               VALUES (?, ?, 0, 0)''',
            (pattern, category_id)
        )


def _extract_pattern(description):
    """Extract a reusable pattern from a transaction description.

    Strips numbers, special characters, and location info to get the
    merchant name portion.
    """
    # Remove common transaction prefixes
    cleaned = description.strip()
    for prefix in ['POS ', 'DEBIT ', 'ACH ', 'PURCHASE ', 'VISA ', 'MC ']:
        if cleaned.upper().startswith(prefix):
            cleaned = cleaned[len(prefix):]

    # Take the first word/phrase before numbers or # symbols
    parts = re.split(r'[#\d]', cleaned, maxsplit=1)
    pattern = parts[0].strip()

    # Remove trailing whitespace, asterisks, dashes
    pattern = pattern.rstrip('* -/')

    return pattern.upper() if pattern else None
