"""Tests for CSV processor service."""

import io
from unittest.mock import MagicMock

from services.categorizer import auto_categorize, learn_rule, _extract_pattern


def test_extract_pattern_simple():
    """Should extract merchant name from transaction description."""
    assert _extract_pattern('STARBUCKS #12345 SEATTLE WA') == 'STARBUCKS'
    assert _extract_pattern('WALMART SUPERCENTER #1234') == 'WALMART SUPERCENTER'


def test_extract_pattern_with_prefix():
    """Should strip common transaction prefixes."""
    assert _extract_pattern('POS STARBUCKS #12345') == 'STARBUCKS'
    assert _extract_pattern('DEBIT WALMART 1234') == 'WALMART'


def test_extract_pattern_empty():
    """Should return None for empty descriptions. Short patterns are filtered by learn_rule."""
    assert _extract_pattern('') is None
    # Short patterns are allowed by _extract_pattern; learn_rule filters < 3 chars
    assert _extract_pattern('AB') == 'AB'


def test_auto_categorize_no_rules(db):
    """Should return None when no rules exist."""
    result = auto_categorize(db, 'STARBUCKS #12345')
    assert result is None


def test_auto_categorize_with_matching_rule(db):
    """Should return category_id when a rule matches."""
    # Get a category id from seeded data
    cat = db.execute("SELECT id FROM category WHERE name = 'Coffee Shops'").fetchone()
    assert cat is not None
    cat_id = cat['id']

    # Add a rule
    db.execute(
        "INSERT INTO category_rule (pattern, category_id, is_regex, priority) VALUES ('STARBUCKS', ?, 0, 0)",
        (cat_id,)
    )
    db.commit()

    result = auto_categorize(db, 'STARBUCKS #12345 SEATTLE WA')
    assert result == cat_id


def test_learn_rule_creates_new(db):
    """Learning a categorization should create a new rule."""
    cat = db.execute("SELECT id FROM category WHERE name = 'Coffee Shops'").fetchone()
    cat_id = cat['id']

    learn_rule(db, 'STARBUCKS #12345 SEATTLE WA', cat_id)
    db.commit()

    rule = db.execute(
        "SELECT * FROM category_rule WHERE pattern = 'STARBUCKS'"
    ).fetchone()
    assert rule is not None
    assert rule['category_id'] == cat_id


def test_learn_rule_updates_existing(db):
    """Re-categorizing should update the existing rule."""
    coffee_cat = db.execute("SELECT id FROM category WHERE name = 'Coffee Shops'").fetchone()
    restaurant_cat = db.execute("SELECT id FROM category WHERE name = 'Restaurants'").fetchone()

    # First categorization
    learn_rule(db, 'STARBUCKS #12345', coffee_cat['id'])
    db.commit()

    # Re-categorize to restaurants
    learn_rule(db, 'STARBUCKS #99999', restaurant_cat['id'])
    db.commit()

    rules = db.execute(
        "SELECT * FROM category_rule WHERE pattern = 'STARBUCKS'"
    ).fetchall()
    assert len(rules) == 1
    assert rules[0]['category_id'] == restaurant_cat['id']
