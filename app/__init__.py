"""Application factory: builds and configures the SpendWise app."""
from flask import Flask, render_template, request
from flask_login import current_user
from flask_wtf.csrf import CSRFError
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError, ProgrammingError
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config

from . import constants
from .extensions import csrf, db, limiter, login_manager
from .services.currency import convert, format_money, to_base
from .services.dates import add_months, today


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(connection, _record):
    """SQLite ignores foreign keys unless asked to enforce them."""
    if type(connection).__module__.startswith("sqlite3"):
        connection.execute("PRAGMA foreign_keys=ON")


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_object(config or Config())
    if app.config["MISSING_SETTINGS"]:
        return _setup_needed(app)
    if app.config["BEHIND_PROXY"]:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    from .routes import register_blueprints

    register_blueprints(app)
    _register_template_helpers(app)
    _register_error_handlers(app)
    _register_security_headers(app)

    with app.app_context():
        _create_tables()
    return app


def _create_tables():
    try:
        db.create_all()
    except (IntegrityError, ProgrammingError):
        # Two servers started at the same moment and both tried to create them.
        db.create_all()


def _setup_needed(app):
    """Explain what is missing instead of losing people's records without warning."""
    missing = app.config["MISSING_SETTINGS"]

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def setup_page(path):
        return render_template("errors/setup.html", missing=missing), 503

    return app


def _register_template_helpers(app):
    app.jinja_env.filters["money"] = format_money
    app.jinja_env.filters["day"] = lambda d: f"{d.day} {d:%b %Y}"
    app.jinja_env.filters["month"] = lambda d: f"{d:%B %Y}"
    app.jinja_env.filters["ym"] = lambda d: f"{d:%Y-%m}"

    @app.context_processor
    def shared_values():
        theme = "dark"
        if current_user.is_authenticated:
            theme = current_user.theme
        elif request.cookies.get("theme") == "light":
            theme = "light"
        return {
            "theme": theme,
            "today": today(),
            "add_months": add_months,
            "convert": convert,
            "to_base": to_base,
            "category_info": constants.category_info,
            "CURRENCIES": constants.CURRENCIES,
        }


def _register_error_handlers(app):
    messages = {
        403: ("You can't open this page", "Your account doesn't have access to it."),
        404: ("Page not found", "The link may be old, or the record was deleted."),
        405: ("That action isn't available here", "Go back and use the buttons on the page."),
        413: ("That was too much data", "Shorten what you entered and try again."),
        429: ("Too many attempts", "Wait a minute, then try again."),
        500: ("Something broke on our side", "Your last change was not saved. Try it again."),
    }

    def show(code, title, text):
        return render_template("errors/error.html", code=code, title=title, text=text), code

    for code, (title, text) in messages.items():
        def handler(_error, code=code, title=title, text=text):
            if code == 500:
                db.session.rollback()
            return show(code, title, text)

        app.register_error_handler(code, handler)

    @app.errorhandler(CSRFError)
    def csrf_error(_error):
        return show(400, "This form expired", "Go back, reload the page and send it again.")


def _register_security_headers(app):
    @app.after_request
    def add_headers(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        if request.endpoint != "static":
            # Financial pages should not stay in shared browser caches.
            response.headers["Cache-Control"] = "no-store"
        return response
