"""Builds the monthly report shown on screen and in the CSV download."""
import csv
import io

from sqlalchemy import select

from ..extensions import db
from ..models import SavingsContribution, Transaction
from . import finance
from .currency import round_money, to_base
from .dates import add_months


def build_report(user, month):
    previous = add_months(month, -1)
    totals = finance.monthly_totals(user, previous, month)

    def summary(for_month):
        income = finance.total(totals, "income", for_month)
        expenses = finance.total(totals, "expense", for_month)
        return {
            "Income": income,
            "Expenses": expenses,
            "Balance": income - expenses,
            "Added to savings": finance.saved_total(user, for_month),
        }

    now, before = summary(month), summary(previous)
    in_month = lambda model: (  # noqa: E731
        select(model)
        .where(
            model.user_id == user.id, model.date >= month, model.date < add_months(month, 1)
        )
        .order_by(model.date, model.id)
    )
    budget = finance.budget_overview(user, month, totals)
    limits = {s.budget.category: s for s in budget["categories"]}
    return {
        "month": month,
        "previous": previous,
        "summary": [(name, now[name], before[name], now[name] - before[name]) for name in now],
        "expenses": finance.by_category(totals, "expense", month),
        "income": finance.by_category(totals, "income", month),
        "budget": budget,
        "limits": limits,
        "transactions": db.session.scalars(in_month(Transaction)).all(),
        "contributions": db.session.scalars(in_month(SavingsContribution)).all(),
    }


def _safe(text):
    """Stop spreadsheet apps from running typed text as a formula."""
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def report_csv(user, report):
    """The transactions and contributions of a month, original and converted."""
    out = io.StringIO()
    writer = csv.writer(out)
    base = user.base_currency
    writer.writerow(
        ["Date", "Type", "Category", "Description", "Amount", "Currency", f"Amount in {base}"]
    )

    def row(record, kind, category, text):
        converted = round_money(to_base(record.amount, record.currency, user), base)
        original = round_money(record.amount, record.currency)
        writer.writerow(
            [record.date, kind, category, _safe(text), original, record.currency, converted]
        )

    for t in report["transactions"]:
        row(t, t.kind.capitalize(), t.category, t.description)
    for c in report["contributions"]:
        row(c, "Savings", _safe(c.goal.name), c.note)
    return "\ufeff" + out.getvalue()  # the marker makes Excel read Khmer text correctly
