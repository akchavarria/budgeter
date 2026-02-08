import os
import sys

# Add vendor directory to path for vendored dependencies
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vendor'))

from flask import Flask

from config import Config
import db


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if config:
        app.config.update(config)

    # Initialize database
    db.init_app(app)

    # Auto-initialize DB on first request if it doesn't exist
    with app.app_context():
        if not os.path.exists(app.config['DATABASE']):
            db.init_db()
        # Run any pending migrations (skips gracefully on fresh DBs)
        db.run_migrations(db.get_db())

    # Register blueprints
    from blueprints.dashboard import bp as dashboard_bp
    from blueprints.months import bp as months_bp
    from blueprints.weeks import bp as weeks_bp
    from blueprints.transactions import bp as transactions_bp
    from blueprints.bills import bp as bills_bp
    from blueprints.csv_import import bp as csv_import_bp
    from blueprints.savings import bp as savings_bp
    from blueprints.categories import bp as categories_bp
    from blueprints.settings import bp as settings_bp
    from blueprints.budget_builder import bp as budget_builder_bp

    app.register_blueprint(dashboard_bp)
    app.register_blueprint(months_bp, url_prefix='/months')
    app.register_blueprint(weeks_bp, url_prefix='/weeks')
    app.register_blueprint(transactions_bp, url_prefix='/transactions')
    app.register_blueprint(bills_bp, url_prefix='/bills')
    app.register_blueprint(csv_import_bp, url_prefix='/import')
    app.register_blueprint(savings_bp, url_prefix='/savings')
    app.register_blueprint(categories_bp, url_prefix='/categories')
    app.register_blueprint(settings_bp, url_prefix='/settings')
    app.register_blueprint(budget_builder_bp, url_prefix='/budget')

    return app


if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, port=5000, host='0.0.0.0')
