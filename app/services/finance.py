"""All the maths behind the dashboard, analytics, budgets, goals and reports.

Totals are added up per currency in the database, then converted to the user's
main currency with their current exchange rate.
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import extract, func, select

from ..constants import OVERALL
from ..extensions import db
from ..models import Budget, SavingsContribution, SavingsGoal, Transaction
from .currency import convert, round_money, to_base
from .dates import add_months, days_in_month, month_start, today

ZERO = Decimal(0)


# ---------- Income and expenses ----------

@dataclass
class Total:
    month: date
    kind: str
    category: str
    amount: Decimal  # in the user's main currency


def monthly_totals(user, first_month, last_month):
    """Totals per month, kind and category for the months given (inclusive)."""
    year, month = extract("year", Transaction.date), extract("month", Transaction.date)
    group = (year, month, Transaction.kind, Transaction.category, Transaction.currency)
    rows = db.session.execute(
        select(*group, func.sum(Transaction.amount))
        .where(
            Transaction.user_id == user.id,
            Transaction.date >= first_month,
            Transaction.date < add_months(last_month, 1),
        )
        .group_by(*group)
    )
    return [
        Total(date(int(y), int(m), 1), kind, category, to_base(amount, currency, user))
        for y, m, kind, category, currency, amount in rows
    ]


def total(totals, kind, month=None, category=None):
    return sum(
        (
            t.amount
            for t in totals
            if t.kind == kind
            and (month is None or t.month == month)
            and (category is None or t.category == category)
        ),
        ZERO,
    )


def by_category(totals, kind, month=None):
    """[(category, amount, percent of total)], largest first."""
    sums = defaultdict(lambda: ZERO)
    for t in totals:
        if t.kind == kind and (month is None or t.month == month):
            sums[t.category] += t.amount
    whole = sum(sums.values(), ZERO)
    ranked = sorted(sums.items(), key=lambda item: item[1], reverse=True)
    return [(name, amount, float(amount / whole * 100)) for name, amount in ranked]


def all_time_balance(user):
    rows = db.session.execute(
        select(Transaction.kind, Transaction.currency, func.sum(Transaction.amount))
        .where(Transaction.user_id == user.id)
        .group_by(Transaction.kind, Transaction.currency)
    )
    return sum(
        (to_base(a, c, user) * (1 if kind == "income" else -1) for kind, c, a in rows), ZERO
    )


def saved_total(user, month=None):
    """Money put into savings goals, in one month or in total."""
    query = select(SavingsContribution.currency, func.sum(SavingsContribution.amount)).where(
        SavingsContribution.user_id == user.id
    )
    if month:
        query = query.where(
            SavingsContribution.date >= month, SavingsContribution.date < add_months(month, 1)
        )
    rows = db.session.execute(query.group_by(SavingsContribution.currency))
    return sum((to_base(a, c, user) for c, a in rows), ZERO)


# ---------- Budgets ----------

@dataclass
class BudgetStatus:
    budget: Budget
    limit: Decimal
    spent: Decimal
    percent: float
    level: str  # "ok", "warning" or "over"

    @property
    def remaining(self):
        return self.limit - self.spent


def _budget_status(budget, spent, user):
    limit = to_base(budget.amount, budget.currency, user)
    percent = float(spent / limit * 100)
    # Compare rounded money so tiny conversion differences never raise an alert.
    over = round_money(spent, user.base_currency) > round_money(limit, user.base_currency)
    level = "over" if over else "warning" if percent >= user.alert_percent else "ok"
    return BudgetStatus(budget, limit, spent, percent, level)


def budget_overview(user, month, totals=None):
    """Every budget for a month plus what is left to spend."""
    if totals is None:
        totals = monthly_totals(user, month, month)
    budgets = db.session.scalars(
        select(Budget).where(Budget.user_id == user.id, Budget.month == month)
    ).all()

    overall, categories = None, []
    for budget in budgets:
        if budget.category == OVERALL:
            overall = _budget_status(budget, total(totals, "expense", month), user)
        else:
            spent = total(totals, "expense", month, budget.category)
            categories.append(_budget_status(budget, spent, user))
    categories.sort(key=lambda s: s.percent, reverse=True)

    # The overall limit decides what is left. Without one, add up the categories.
    if overall:
        limit, spent = overall.limit, overall.spent
    else:
        limit = sum((s.limit for s in categories), ZERO)
        spent = sum((s.spent for s in categories), ZERO)

    everything = ([overall] if overall else []) + categories
    return {
        "overall": overall,
        "categories": categories,
        "all": everything,
        "alerts": [s for s in everything if s.level != "ok"],
        "limit": limit,
        "spent": spent,
        "remaining": limit - spent,
        "percent": float(spent / limit * 100) if limit else 0,
        "pace": month_pace(month),
    }


def month_pace(month):
    """How far through the month we are, in percent. None unless it is this month."""
    now = today()
    if month_start(now) != month:
        return None
    return round(now.day / days_in_month(month) * 100, 1)


# ---------- Savings goals ----------

@dataclass
class GoalStatus:
    goal: SavingsGoal
    saved: Decimal  # in the goal's own currency
    percent: float
    monthly_needed: Decimal | None

    @property
    def remaining(self):
        return max(self.goal.target_amount - self.saved, ZERO)

    @property
    def reached(self):
        return round_money(self.remaining, self.goal.currency) == 0


def goal_status(goal, user):
    saved = sum(
        (convert(c.amount, c.currency, goal.currency, user.khr_per_usd) for c in goal.contributions),
        ZERO,
    )
    status = GoalStatus(goal, saved, float(saved / goal.target_amount * 100), None)
    now = today()
    if goal.target_date and goal.target_date > now and not status.reached:
        months = (goal.target_date.year - now.year) * 12 + goal.target_date.month - now.month
        status.monthly_needed = status.remaining / max(months, 1)
    return status


def goal_statuses(user):
    goals = db.session.scalars(
        select(SavingsGoal).where(SavingsGoal.user_id == user.id).order_by(SavingsGoal.id)
    )
    # Goals still in progress come first.
    return sorted((goal_status(g, user) for g in goals), key=lambda s: s.reached)
