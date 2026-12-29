"""Trends over several months."""
from flask import Blueprint, render_template, request
from flask_login import current_user, login_required

from ..constants import EXPENSE_CATEGORIES
from ..services import charts, finance
from ..services.dates import add_months, month_start, parse_month, today

bp = Blueprint("analytics", __name__, url_prefix="/analytics")

PERIODS = {3: "3 months", 6: "6 months", 12: "12 months"}


@bp.get("/")
@login_required
def index():
    count = request.args.get("months", 6, type=int)
    if count not in PERIODS:
        count = 6
    category = request.args.get("category", "")
    if category not in EXPENSE_CATEGORIES:
        category = ""
    last = parse_month(request.args.get("end")) if request.args.get("end") else month_start(today())
    first = add_months(last, 1 - count)

    totals = finance.monthly_totals(current_user, first, last)
    months = charts.month_range(first, last)
    rows = [
        {
            "month": m,
            "income": finance.total(totals, "income", m),
            "expenses": finance.total(totals, "expense", m),
            "category": finance.total(totals, "expense", m, category or None),
        }
        for m in months
    ]
    income = sum(r["income"] for r in rows)
    expenses = sum(r["expenses"] for r in rows)
    active_months = [r for r in rows if r["income"] or r["expenses"]]
    highest = max(rows, key=lambda r: r["expenses"])
    expense_categories = finance.by_category(totals, "expense")
    income_categories = finance.by_category(totals, "income")

    return render_template(
        "analytics.html",
        periods=PERIODS,
        count=count,
        category=category,
        all_categories=EXPENSE_CATEGORIES,
        first=first,
        last=last,
        rows=rows,
        income=income,
        expenses=expenses,
        average=expenses / len(active_months) if active_months else 0,
        highest=highest if highest["expenses"] else None,
        kept_percent=float((income - expenses) / income * 100) if income else None,
        expense_categories=expense_categories,
        income_categories=income_categories,
        chart_data={
            "currency": current_user.base_currency,
            "income": charts.monthly_series(totals, "income", first, last),
            "expenses": charts.monthly_series(totals, "expense", first, last),
            "trend": charts.monthly_series(totals, "expense", first, last, category or None),
            "categories": charts.category_series(expense_categories),
        },
    )
