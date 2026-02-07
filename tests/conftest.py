import os
import sys
import tempfile

import pytest

# Add vendor to path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'vendor'))
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app import create_app
from db import get_db, init_db


@pytest.fixture
def app():
    """Create app with a temp database for testing."""
    db_fd, db_path = tempfile.mkstemp()
    app = create_app({
        'TESTING': True,
        'DATABASE': db_path,
        'DATA_DIR': os.path.dirname(db_path),
    })

    with app.app_context():
        init_db()

    yield app

    os.close(db_fd)
    os.unlink(db_path)


@pytest.fixture
def db(app):
    """Get a database connection."""
    with app.app_context():
        yield get_db()


@pytest.fixture
def client(app):
    """Get a test client."""
    return app.test_client()
