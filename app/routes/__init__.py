"""One file per section of the site."""


def register_blueprints(app):
    from . import analytics, auth, budgets, dashboard, goals, reports, settings, transactions

    for module in (auth, dashboard, transactions, budgets, analytics, goals, reports, settings):
        app.register_blueprint(module.bp)
