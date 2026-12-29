"""Run with:  python -m pytest"""
from datetime import timedelta
from decimal import Decimal

import pytest

from app import create_app
from app.extensions import db
from app.models import Budget, SavingsContribution, SavingsGoal, Transaction, User
from app.services import finance
from app.services.currency import convert, format_money
from app.services.dates import add_months, month_start, today
from config import Config, TestConfig


@pytest.fixture
def now(app):
    with app.app_context():
        return today()


def add(client, day, **changes):
    data = {
        "kind": "expense",
        "amount": "10",
        "currency": "USD",
        "category": "Food & drinks",
        "date": day.isoformat(),
        "description": "",
    }
    return client.post("/transactions/new", data={**data, **changes})


def one(app, model):
    with app.app_context():
        return db.session.scalars(db.select(model)).one()


def count(app, model):
    with app.app_context():
        return db.session.scalar(db.select(db.func.count()).select_from(model))


# ---------- Accounts ----------

def test_pages_need_login(app):
    for path in ("/", "/transactions/", "/budgets/", "/analytics/", "/goals/", "/reports/",
                 "/reports/download", "/settings/"):
        response = app.test_client().get(path)
        assert response.status_code == 302 and "/login" in response.location


def test_every_page_opens_when_empty(dara):
    for path in ("/", "/transactions/", "/transactions/new", "/budgets/", "/budgets/new",
                 "/analytics/", "/goals/", "/goals/new", "/reports/", "/settings/"):
        assert dara.get(path).status_code == 200, path


def test_password_is_hashed_and_login_works(app, dara):
    user = one(app, User)
    assert "correct-horse" not in user.password_hash
    dara.post("/logout")
    assert dara.get("/").status_code == 302
    bad = dara.post("/login", data={"email": "dara@example.com", "password": "wrong"})
    assert b"wrong" in bad.data and bad.status_code == 200
    good = dara.post("/login", data={"email": "DARA@example.com", "password": "correct-horse"})
    assert good.location == "/"


@pytest.mark.parametrize("target,expected", [
    ("/budgets/", "/budgets/"), ("https://evil.example", "/"), ("//evil.example", "/"),
    ("/\\evil.example", "/"),
])
def test_login_only_redirects_inside_the_site(app, dara, target, expected):
    dara.post("/logout")
    response = dara.post(
        "/login", query_string={"next": target},
        data={"email": "dara@example.com", "password": "correct-horse"},
    )
    assert response.location == expected


def test_register_rejects_bad_input(app, dara):
    for changes in ({"email": "dara@example.com"}, {"email": "nope"}, {"password": "short"},
                    {"confirm": "different"}, {"name": "   "}):
        data = {"name": "x", "email": "x@example.com", "password": "long-enough",
                "confirm": "long-enough", **changes}
        assert app.test_client().post("/register", data=data).status_code == 200
    assert count(app, User) == 1


def test_changing_password_signs_out_other_devices(app, dara):
    other = app.test_client()
    other.post("/login", data={"email": "dara@example.com", "password": "correct-horse"})
    dara.post("/settings/password", data={
        "current_password": "correct-horse", "new_password": "new-password", "confirm": "new-password"})
    assert dara.get("/").status_code == 200
    assert other.get("/").status_code == 302


def test_forms_need_a_csrf_token():
    config = TestConfig()
    config.WTF_CSRF_ENABLED = True
    client = create_app(config).test_client()
    assert client.post("/login", data={"email": "a@b.co", "password": "x"}).status_code == 400



def test_login_attempts_are_limited():
    config = TestConfig()
    config.RATELIMIT_ENABLED = True
    client = create_app(config).test_client()
    codes = [client.post("/login", data={"email": "a@b.co", "password": "x"}).status_code
             for _ in range(11)]
    assert codes[:10] == [200] * 10 and codes[10] == 429


# ---------- Transactions ----------

def test_transaction_add_edit_delete(app, dara, now):
    add(dara, now, amount="1,250.50", description="Rent")
    t = one(app, Transaction)
    assert (t.amount, t.currency, t.description) == (Decimal("1250.50"), "USD", "Rent")
    assert b'value="1250.5' in dara.get(f"/transactions/{t.id}/edit").data
    dara.post(f"/transactions/{t.id}/edit", data={
        "kind": "income", "amount": "80000", "currency": "KHR", "category": "Salary",
        "date": now.isoformat(), "description": "Pay"})
    t = one(app, Transaction)
    assert (t.kind, t.amount, t.currency) == ("income", 80000, "KHR")
    dara.post(f"/transactions/{t.id}/delete")
    assert count(app, Transaction) == 0


@pytest.mark.parametrize("changes", [
    {"amount": "0"}, {"amount": "-5"}, {"amount": "abc"}, {"amount": ""}, {"amount": "NaN"},
    {"amount": "Infinity"}, {"amount": "1.234"}, {"amount": "1e30"},
    {"amount": "100.5", "currency": "KHR"}, {"currency": "EUR"}, {"kind": "gift"},
    {"category": "Salary"}, {"category": "Unknown"}, {"date": "not-a-date"},
    {"date": "2999-01-01"}, {"description": "x" * 121},
])
def test_invalid_transactions_are_refused(app, dara, now, changes):
    assert add(dara, now, **changes).status_code == 200
    assert count(app, Transaction) == 0


def test_search_and_filters(dara, now):
    add(dara, now, description="Iced coffee")
    add(dara, now - timedelta(days=40), description="100% cotton shirt", category="Shopping")
    add(dara, now, kind="income", category="Salary", description="Pay", currency="KHR", amount="400000")

    def shown(**query):
        page = dara.get("/transactions/", query_string=query).get_data(as_text=True)
        return [name for name in ("Iced coffee", "100% cotton shirt", "Pay") if f"<span>{name}</span>" in page]

    assert len(shown()) == 3
    assert shown(q="COFFEE") == ["Iced coffee"]
    assert shown(q="%") == ["100% cotton shirt"]
    assert shown(kind="income") == ["Pay"]
    assert shown(currency="KHR") == ["Pay"]
    assert shown(category="Shopping") == ["100% cotton shirt"]
    assert shown(end=(now - timedelta(days=30)).isoformat()) == ["100% cotton shirt"]
    assert shown(start=now.isoformat(), kind="expense") == ["Iced coffee"]
    assert dara.get("/transactions/?page=abc&start=x&kind=y").status_code == 200
    assert dara.get("/transactions/?page=99").status_code == 200


def test_typed_html_is_escaped(dara, now):
    add(dara, now, description="<script>alert(1)</script>")
    for path in ("/", "/transactions/", "/reports/"):
        assert b"<script>alert(1)" not in dara.get(path).data


# ---------- Currency ----------

def test_conversion_and_display():
    assert convert(10, "USD", "KHR", Decimal(4100)) == 41000
    assert convert(41000, "KHR", "USD", Decimal(4100)) == 10
    assert format_money(Decimal("-1234.5"), "USD") == "\u2212$1,234.50"
    assert format_money(Decimal("41000"), "KHR") == "41,000\u00a0\u17db"
    assert format_money(Decimal("-0.001"), "USD") == "$0.00"


def test_changing_the_rate_never_changes_records(app, dara, now):
    add(dara, now, amount="41000", currency="KHR")
    add(dara, now, amount="5")
    assert "$15.00" in dara.get("/").get_data(as_text=True)
    dara.post("/settings/money", data={
        "base_currency": "KHR", "khr_per_usd": "4000", "alert_percent": "80"})
    assert "61,000\u00a0\u17db" in dara.get("/").get_data(as_text=True)
    with app.app_context():
        stored = {(t.amount, t.currency) for t in db.session.scalars(db.select(Transaction))}
    assert stored == {(41000, "KHR"), (5, "USD")}


# ---------- Budgets ----------

def test_budget_levels_and_remaining(app, dara, now):
    month = f"{now:%Y-%m}"
    dara.post(f"/budgets/new?month={month}", data={"category": "Food & drinks", "amount": "100", "currency": "USD"})
    for amount, level, left in (("50", "ok", 50), ("30", "warning", 20), ("20", "warning", 0), ("1", "over", -1)):
        add(dara, now, amount=amount)
        with app.app_context():
            user = db.session.scalar(db.select(User))
            overview = finance.budget_overview(user, month_start(now))
        assert (overview["categories"][0].level, overview["remaining"]) == (level, left)
    assert "over its" in dara.get("/").get_data(as_text=True)

    # An overall limit takes over the "remaining" figure.
    dara.post(f"/budgets/new?month={month}", data={"category": "All spending", "amount": "500", "currency": "USD"})
    add(dara, now, amount="99", category="Shopping")
    with app.app_context():
        user = db.session.scalar(db.select(User))
        assert finance.budget_overview(user, month_start(now))["remaining"] == 300


def test_budget_duplicates_edit_copy_delete(app, dara, now):
    month = month_start(now)
    last = add_months(month, -1)
    food = {"category": "Food & drinks", "amount": "100", "currency": "USD"}
    dara.post(f"/budgets/new?month={last:%Y-%m}", data=food)
    again = dara.post(f"/budgets/new?month={last:%Y-%m}", data=food)
    assert b"already has a limit" in again.data and count(app, Budget) == 1

    dara.post(f"/budgets/copy?month={month:%Y-%m}")
    dara.post(f"/budgets/copy?month={month:%Y-%m}")
    assert count(app, Budget) == 2

    dara.post(f"/budgets/new?month={month:%Y-%m}", data={**food, "category": "Health"})
    with app.app_context():
        health = db.session.scalar(db.select(Budget).where(Budget.category == "Health")).id
    clash = dara.post(f"/budgets/{health}/edit", data=food)
    assert b"already has a limit" in clash.data
    dara.post(f"/budgets/{health}/edit", data={**food, "category": "Health", "amount": "70"})
    with app.app_context():
        assert db.session.get(Budget, health).amount == 70
    dara.post(f"/budgets/{health}/delete")
    assert count(app, Budget) == 2


# ---------- Savings ----------

def test_goal_and_contributions(app, dara, now):
    dara.post("/goals/new", data={"name": "Laptop", "amount": "100", "currency": "USD",
                                  "target_date": (now + timedelta(days=100)).isoformat()})
    goal = one(app, SavingsGoal).id
    pay = {"date": now.isoformat(), "note": "Tips"}
    dara.post(f"/goals/{goal}", data={**pay, "amount": "20", "currency": "USD"})
    dara.post(f"/goals/{goal}", data={**pay, "amount": "82000", "currency": "KHR"})
    page = dara.get(f"/goals/{goal}").get_data(as_text=True)
    assert "$40.00" in page and "40%" in page and "a month to finish" in page

    with app.app_context():
        first = db.session.scalar(db.select(SavingsContribution.id).order_by(SavingsContribution.id))
    dara.post(f"/goals/contributions/{first}/edit", data={**pay, "amount": "80", "currency": "USD"})
    assert "Goal reached" in dara.get(f"/goals/{goal}").get_data(as_text=True)
    dara.post(f"/goals/contributions/{first}/delete")
    assert count(app, SavingsContribution) == 1
    dara.post(f"/goals/{goal}/edit", data={"name": "Phone", "amount": "50", "currency": "USD"})
    assert one(app, SavingsGoal).name == "Phone"
    dara.post(f"/goals/{goal}/delete")
    assert count(app, SavingsGoal) == count(app, SavingsContribution) == 0


# ---------- Reports and analytics ----------

def test_report_and_csv(dara, now):
    add(dara, now, amount="41000", currency="KHR", description="=HYPERLINK(1)")
    add(dara, now, kind="income", category="Salary", amount="300")
    page = dara.get("/reports/").get_data(as_text=True)
    assert "$10.00" in page and "$290.00" in page
    response = dara.get("/reports/download")
    text = response.get_data(as_text=True)
    assert response.mimetype == "text/csv"
    assert "'=HYPERLINK(1),41000,KHR,10.00" in text


def test_analytics_periods(dara, now):
    add(dara, now, amount="12")
    add(dara, month_start(now) - timedelta(days=1), amount="30", category="Health")
    page = dara.get("/analytics/?months=3").get_data(as_text=True)
    assert "$21.00" in page  # average of the two months with records
    assert dara.get("/analytics/?months=12&category=Health&end=2025-01").status_code == 200
    assert dara.get("/analytics/?months=x&end=zzz&category=q").status_code == 200


# ---------- Privacy between accounts ----------

def test_users_cannot_touch_each_others_records(app, dara, sophea, now):
    add(dara, now, description="Private lunch")
    dara.post("/budgets/new", data={"category": "Health", "amount": "50", "currency": "USD"})
    dara.post("/goals/new", data={"name": "Secret trip", "amount": "100", "currency": "USD"})
    goal = one(app, SavingsGoal).id
    dara.post(f"/goals/{goal}", data={"amount": "5", "currency": "USD", "date": now.isoformat()})
    t, b, c = one(app, Transaction).id, one(app, Budget).id, one(app, SavingsContribution).id

    for path in (f"/transactions/{t}/edit", f"/budgets/{b}/edit", f"/goals/{goal}",
                 f"/goals/{goal}/edit", f"/goals/contributions/{c}/edit"):
        assert sophea.get(path).status_code == 404
        assert sophea.post(path, data={"amount": "1", "currency": "USD"}).status_code == 404
    for path in (f"/transactions/{t}/delete", f"/budgets/{b}/delete", f"/goals/{goal}/delete",
                 f"/goals/contributions/{c}/delete"):
        assert sophea.post(path).status_code == 404
    for path in ("/", "/transactions/", "/budgets/", "/goals/", "/reports/", "/reports/download"):
        page = sophea.get(path).data
        assert b"Private lunch" not in page and b"Secret trip" not in page
    assert count(app, Transaction) == count(app, Budget) == count(app, SavingsContribution) == 1


def test_delete_account_removes_only_own_data(app, dara, sophea, now):
    add(dara, now)
    add(sophea, now, description="Stays")
    assert dara.post("/settings/delete-account", data={"current_password": "wrong"}).status_code == 200
    assert count(app, User) == 2
    dara.post("/settings/delete-account", data={"current_password": "correct-horse"})
    assert one(app, Transaction).description == "Stays"
    assert one(app, User).name == "sophea"


def test_unknown_page_shows_friendly_error(dara):
    response = dara.get("/nothing-here")
    assert response.status_code == 404 and b"Page not found" in response.data


# ---------- Running on temporary servers such as Vercel ----------

def _config_with(monkeypatch, **env):
    for name in ("SECRET_KEY", "DATABASE_URL", "POSTGRES_URL"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr("config.ON_VERCEL", True)
    return Config()


def test_vercel_without_settings_shows_setup_page(monkeypatch):
    page = create_app(_config_with(monkeypatch)).test_client().get("/login")
    assert page.status_code == 503
    assert b"SECRET_KEY and DATABASE_URL" in page.data


def test_vercel_uses_postgres_and_secure_cookies(monkeypatch):
    config = _config_with(monkeypatch, SECRET_KEY="x", DATABASE_URL="postgres://u:p@host/db")
    assert config.SQLALCHEMY_DATABASE_URI == "postgresql+psycopg://u:p@host/db"
    assert config.SESSION_COOKIE_SECURE and config.BEHIND_PROXY and not config.MISSING_SETTINGS
    config = _config_with(monkeypatch, SECRET_KEY="x", DATABASE_URL="sqlite:////tmp/a.db")
    assert config.MISSING_SETTINGS == ["DATABASE_URL"]
