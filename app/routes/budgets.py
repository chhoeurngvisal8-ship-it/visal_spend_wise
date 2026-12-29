"""Monthly spending limits."""
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..constants import EXPENSE_CATEGORIES, OVERALL
from ..extensions import db
from ..forms import BudgetForm
from ..models import Budget
from ..services import finance
from ..services.dates import add_months, parse_month
from ..services.records import get_owned_or_404

bp = Blueprint("budgets", __name__, url_prefix="/budgets")

DUPLICATE = "This month already has a limit for that. Edit the existing one."


def _budgets_for(month):
    return db.session.scalars(
        select(Budget).where(Budget.user_id == current_user.id, Budget.month == month)
    ).all()


def _back(month):
    return redirect(url_for("budgets.index", month=f"{month:%Y-%m}"))


def _save(form, budget):
    """Save the form into the budget. Returns False if the category is taken."""
    form.populate_obj(budget)
    db.session.add(budget)
    try:
        db.session.commit()
        return True
    except IntegrityError:
        db.session.rollback()
        form.category.errors = [DUPLICATE]
        return False


@bp.get("/")
@login_required
def index():
    month = parse_month(request.args.get("month"))
    totals = finance.monthly_totals(current_user, month, month)
    overview = finance.budget_overview(current_user, month, totals)
    budgeted = {s.budget.category for s in overview["categories"]}
    return render_template(
        "budgets/index.html",
        month=month,
        budget=overview,
        unbudgeted=[c for c in finance.by_category(totals, "expense") if c[0] not in budgeted],
        can_copy=not overview["all"] and bool(_budgets_for(add_months(month, -1))),
    )


@bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    month = parse_month(request.args.get("month"))
    used = {b.category for b in _budgets_for(month)}
    form = BudgetForm()
    if request.method == "GET":
        form.currency.data = current_user.base_currency
        wanted = request.args.get("category")
        free = [c for c in [OVERALL, *EXPENSE_CATEGORIES] if c not in used]
        if not free:
            flash("Every category already has a limit this month. Edit one instead.", "info")
            return _back(month)
        form.category.data = wanted if wanted in free else free[0]
    if form.validate_on_submit():
        if form.category.data in used:
            form.category.errors = [DUPLICATE]
        elif _save(form, Budget(user_id=current_user.id, month=month)):
            flash("Budget added.", "success")
            return _back(month)
    return render_template("budgets/form.html", form=form, month=month, budget=None)


@bp.route("/<int:budget_id>/edit", methods=["GET", "POST"])
@login_required
def edit(budget_id):
    budget = get_owned_or_404(Budget, budget_id)
    month = budget.month
    form = BudgetForm(obj=budget)
    if form.validate_on_submit() and _save(form, budget):
        flash("Changes saved.", "success")
        return _back(month)
    return render_template("budgets/form.html", form=form, month=month, budget=budget)


@bp.post("/<int:budget_id>/delete")
@login_required
def delete(budget_id):
    budget = get_owned_or_404(Budget, budget_id)
    month = budget.month
    db.session.delete(budget)
    db.session.commit()
    flash("Budget deleted.", "success")
    return _back(month)


@bp.post("/copy")
@login_required
def copy_previous():
    """Copy last month's limits into this month, skipping any already set."""
    month = parse_month(request.args.get("month"))
    used = {b.category for b in _budgets_for(month)}
    source = [b for b in _budgets_for(add_months(month, -1)) if b.category not in used]
    for old in source:
        db.session.add(
            Budget(
                user_id=current_user.id,
                month=month,
                category=old.category,
                amount=old.amount,
                currency=old.currency,
            )
        )
    try:
        db.session.commit()
    except IntegrityError:  # the button was pressed twice
        db.session.rollback()
    if source:
        flash("Last month's budgets copied.", "success")
    else:
        flash("There was nothing to copy.", "info")
    return _back(month)
