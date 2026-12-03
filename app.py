import os
from flask import Flask, session, render_template
from config import Config
from database.db import close_db, init_db
from routes import register_blueprints
from utils.helpers import format_currency, get_currency_symbol, current_month_str


def create_app(test_config=None):
    """Create and configure the SpendSmart Flask application."""
    app = Flask(__name__)
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    app.teardown_appcontext(close_db)
    register_blueprints(app)

    @app.template_filter("currency")
    def currency_filter(value, currency_code=None):
        code = currency_code or session.get("currency", "INR")
        return format_currency(value, code)

    @app.context_processor
    def inject_globals():
        currency_code = session.get("currency", "INR")
        user_name = session.get("user_name", "")
        initials = "".join(part[0].upper() for part in user_name.split()[:2]) or "U"
        return {
            "app_name": "SpendSmart",
            "active_currency": currency_code,
            "currency_symbol": get_currency_symbol(currency_code),
            "active_theme": session.get("theme", "light"),
            "user_initials": initials,
            "current_month": current_month_str(),
        }

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("error.html", code=404, message="The page you requested was not found."), 404

    @app.errorhandler(500)
    def server_error(_err):
        return render_template("error.html", code=500, message="An unexpected server error occurred."), 500

    with app.app_context():
        try:
            init_db()
        except Exception as exc:
            app.logger.warning(
                "Could not initialize PostgreSQL database automatically on startup: %s", exc
            )

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "True").lower() in ("1", "true", "yes")
    app.run(host="127.0.0.1", port=port, debug=debug)
