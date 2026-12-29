"""The month at a glance."""
from flask import Blueprint, render_template, request
from flask_login import current_user, login_required
from sqlalchemy import select

from ..extensions import db
from ..models import Transaction
from ..services import charts, finance
from ..services.dates import add_months, parse_month

bp = Blueprint("dashboard", __name__)


@bp.get("/")
@login_required
def index():
    month = parse_month(request.args.get("month"))
    first = add_months(month, -5)
    totals = finance.monthly_totals(current_user, first, month)
    income = finance.total(totals, "income", month)
    expenses = finance.total(totals, "expense", month)

    recent = db.session.scalars(
        select(Transaction)
        .where(
            Transaction.user_id == current_user.id,
            Transaction.date >= month,
            Transaction.date < add_months(month, 1),
        )
        .order_by(Transaction.date.desc(), Transaction.id.desc())
        .limit(6)
    ).all()
    categories = finance.by_category(totals, "expense", month)

    return render_template(
        "dashboard.html",
        month=month,
        income=income,
        expenses=expenses,
        balance=income - expenses,
        all_time_balance=finance.all_time_balance(current_user),
        saved=finance.saved_total(current_user, month),
        saved_all_time=finance.saved_total(current_user),
        budget=finance.budget_overview(current_user, month, totals),
        recent=recent,
        categories=categories,
        has_history=any(t.kind == "expense" for t in totals),
        chart_data={
            "currency": current_user.base_currency,
            "spending": charts.monthly_series(totals, "expense", first, month),
            "categories": charts.category_series(categories),
        },
    )
