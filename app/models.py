"""Database tables. Every financial record belongs to a user."""
from datetime import datetime, timezone
from decimal import Decimal

from flask_login import UserMixin
from sqlalchemy import CheckConstraint, Index, UniqueConstraint
from sqlalchemy.types import BigInteger, TypeDecorator
from werkzeug.security import check_password_hash, generate_password_hash

from .constants import DEFAULT_KHR_PER_USD
from .extensions import db, login_manager


class Money(TypeDecorator):
    """Stores money as whole hundredths, so totals never pick up rounding errors.

    Python code always sees a Decimal such as Decimal("12.50").
    """

    impl = BigInteger
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else int((Decimal(value) * 100).to_integral_value())

    def process_result_value(self, value, dialect):
        return None if value is None else Decimal(value) / 100


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _owner():
    return db.mapped_column(
        db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )


def _currency_check(name):
    return CheckConstraint("currency IN ('USD', 'KHR')", name=name)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(254), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    # Changes with the password, which signs out every other device.
    session_version = db.Column(db.Integer, nullable=False, default=1)
    base_currency = db.Column(db.String(3), nullable=False, default="USD")
    khr_per_usd = db.Column(Money, nullable=False, default=Decimal(DEFAULT_KHR_PER_USD))
    alert_percent = db.Column(db.Integer, nullable=False, default=80)
    theme = db.Column(db.String(5), nullable=False, default="dark")
    created_at = db.Column(db.DateTime, nullable=False, default=_now)

    transactions = db.relationship("Transaction", cascade="all, delete-orphan", passive_deletes=True)
    budgets = db.relationship("Budget", cascade="all, delete-orphan", passive_deletes=True)
    goals = db.relationship("SavingsGoal", cascade="all, delete-orphan", passive_deletes=True)

    def get_id(self):
        return f"{self.id}:{self.session_version}"

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
        self.session_version = (self.session_version or 0) + 1

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


@login_manager.user_loader
def load_user(session_id):
    user_id, _, version = session_id.partition(":")
    if not user_id.isdigit():
        return None
    user = db.session.get(User, int(user_id))
    return user if user and str(user.session_version) == version else None


class Transaction(db.Model):
    """One income or expense, kept in the currency it was entered in."""

    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("kind IN ('income', 'expense')", name="ck_transaction_kind"),
        CheckConstraint("amount > 0", name="ck_transaction_amount"),
        _currency_check("ck_transaction_currency"),
        Index("ix_transactions_user_date", "user_id", "date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = _owner()
    kind = db.Column(db.String(7), nullable=False)
    category = db.Column(db.String(40), nullable=False)
    description = db.Column(db.String(120), nullable=False, default="")
    amount = db.Column(Money, nullable=False)
    currency = db.Column(db.String(3), nullable=False)
    date = db.Column(db.Date, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=_now)


class Budget(db.Model):
    """A spending limit for one category (or all spending) in one month."""

    __tablename__ = "budgets"
    __table_args__ = (
        UniqueConstraint("user_id", "month", "category", name="uq_budget_month_category"),
        CheckConstraint("amount > 0", name="ck_budget_amount"),
        _currency_check("ck_budget_currency"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = _owner()
    month = db.Column(db.Date, nullable=False)  # always the first day of the month
    category = db.Column(db.String(40), nullable=False)
    amount = db.Column(Money, nullable=False)
    currency = db.Column(db.String(3), nullable=False)


class SavingsGoal(db.Model):
    __tablename__ = "savings_goals"
    __table_args__ = (
        CheckConstraint("target_amount > 0", name="ck_goal_amount"),
        _currency_check("ck_goal_currency"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = _owner()
    name = db.Column(db.String(80), nullable=False)
    target_amount = db.Column(Money, nullable=False)
    currency = db.Column(db.String(3), nullable=False)
    target_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, nullable=False, default=_now)

    contributions = db.relationship(
        "SavingsContribution",
        back_populates="goal",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="(SavingsContribution.date.desc(), SavingsContribution.id.desc())",
    )


class SavingsContribution(db.Model):
    __tablename__ = "savings_contributions"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_contribution_amount"),
        _currency_check("ck_contribution_currency"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = _owner()
    goal_id = db.Column(
        db.ForeignKey("savings_goals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    amount = db.Column(Money, nullable=False)
    currency = db.Column(db.String(3), nullable=False)
    date = db.Column(db.Date, nullable=False)
    note = db.Column(db.String(120), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=_now)

    goal = db.relationship("SavingsGoal", back_populates="contributions")
