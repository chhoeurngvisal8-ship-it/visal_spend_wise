"""Add, edit, delete, search and filter income and expenses."""
from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func, or_, select

from ..constants import CURRENCIES, EXPENSE_CATEGORIES, INCOME_CATEGORIES
from ..extensions import db
from ..forms import TransactionForm
from ..models import Transaction
from ..services.currency import to_base
from ..services.dates import today
from ..services.records import get_owned_or_404

bp = Blueprint("transactions", __name__, url_prefix="/transactions")

PER_PAGE = 20
SORTS = {
    "newest": (Transaction.date.desc(), Transaction.id.desc()),
    "oldest": (Transaction.date.asc(), Transaction.id.asc()),
}


def _date_arg(name):
    try:
        return date.fromisoformat(request.args.get(name, ""))
    except ValueError:
        return None


def _read_filters():
    """Read filters from the address bar and ignore anything invalid."""
    args = request.args
    kind = args.get("kind") if args.get("kind") in ("income", "expense") else ""
    category = args.get("category", "")
    if category not in EXPENSE_CATEGORIES and category not in INCOME_CATEGORIES:
        category = ""
    return {
        "q": args.get("q", "").strip()[:80],
        "kind": kind,
        "category": category,
        "currency": args.get("currency") if args.get("currency") in CURRENCIES else "",
        "start": _date_arg("start"),
        "end": _date_arg("end"),
        "sort": args.get("sort") if args.get("sort") in SORTS else "newest",
    }


def _conditions(filters):
    conditions = [Transaction.user_id == current_user.id]
    if filters["q"]:
        conditions.append(
            or_(
                Transaction.description.icontains(filters["q"], autoescape=True),
                Transaction.category.icontains(filters["q"], autoescape=True),
            )
        )
    for name in ("kind", "category", "currency"):
        if filters[name]:
            conditions.append(getattr(Transaction, name) == filters[name])
    if filters["start"]:
        conditions.append(Transaction.date >= filters["start"])
    if filters["end"]:
        conditions.append(Transaction.date <= filters["end"])
    return conditions


@bp.get("/")
@login_required
def index():
    filters = _read_filters()
    conditions = _conditions(filters)
    page = db.paginate(
        select(Transaction).where(*conditions).order_by(*SORTS[filters["sort"]]),
        page=max(request.args.get("page", 1, type=int), 1),
        per_page=PER_PAGE,
        max_per_page=PER_PAGE,
        error_out=False,
    )
    sums = {"income": 0, "expense": 0}
    rows = db.session.execute(
        select(Transaction.kind, Transaction.currency, func.sum(Transaction.amount))
        .where(*conditions)
        .group_by(Transaction.kind, Transaction.currency)
    )
    for kind, currency, amount in rows:
        sums[kind] += to_base(amount, currency, current_user)

    # Used by the page links so they keep the current filters.
    active = {k: str(v) for k, v in filters.items() if v and not (k == "sort" and v == "newest")}
    return render_template(
        "transactions/index.html",
        page=page,
        filters=filters,
        active=active,
        sums=sums,
        expense_categories=EXPENSE_CATEGORIES,
        income_categories=INCOME_CATEGORIES,
    )


@bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    form = TransactionForm()
    if request.method == "GET":
        form.kind.data = "income" if request.args.get("kind") == "income" else "expense"
        form.currency.data = current_user.base_currency
        form.date.data = today()
        form.category.data = next(
            iter(INCOME_CATEGORIES if form.kind.data == "income" else EXPENSE_CATEGORIES)
        )
    if form.validate_on_submit():
        record = Transaction(user_id=current_user.id)
        form.populate_obj(record)
        db.session.add(record)
        db.session.commit()
        flash(f"{record.kind.capitalize()} added.", "success")
        if request.form.get("again"):
            return redirect(url_for("transactions.create", kind=record.kind))
        return redirect(url_for("transactions.index"))
    return render_template("transactions/form.html", form=form, record=None)


@bp.route("/<int:record_id>/edit", methods=["GET", "POST"])
@login_required
def edit(record_id):
    record = get_owned_or_404(Transaction, record_id)
    form = TransactionForm(obj=record)
    if form.validate_on_submit():
        form.populate_obj(record)
        db.session.commit()
        flash("Changes saved.", "success")
        return redirect(url_for("transactions.index"))
    return render_template("transactions/form.html", form=form, record=record)


@bp.post("/<int:record_id>/delete")
@login_required
def delete(record_id):
    db.session.delete(get_owned_or_404(Transaction, record_id))
    db.session.commit()
    flash("Transaction deleted.", "success")
    return redirect(url_for("transactions.index"))
