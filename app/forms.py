"""Forms and their server-side checks. The browser runs the same basic checks first."""
import re
from datetime import date
from decimal import Decimal

from flask_login import current_user
from flask_wtf import FlaskForm
from sqlalchemy import select
from wtforms import (
    BooleanField,
    DateField,
    DecimalField,
    IntegerField,
    PasswordField,
    RadioField,
    SelectField,
    StringField,
    ValidationError,
)
from wtforms.fields.choices import SelectChoice
from wtforms.validators import EqualTo, InputRequired, Length, NumberRange, Optional

from .constants import CURRENCIES, EXPENSE_CATEGORIES, INCOME_CATEGORIES, OVERALL, categories_for
from .extensions import db
from .models import User
from .services.dates import today

MAX_AMOUNT = Decimal("999999999999")


def _strip(value):
    return value.strip() if isinstance(value, str) else value


def _lower(value):
    return value.lower() if isinstance(value, str) else value


def valid_email(_form, field):
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s.]+", field.data or ""):
        raise ValidationError("Enter an email address like name@example.com.")


def valid_amount(form, field):
    """Positive, not absurdly large, and no more decimals than the currency has."""
    if field.data is None:
        return
    if not field.data.is_finite() or field.data <= 0:
        raise ValidationError("Enter an amount above zero.")
    if field.data > MAX_AMOUNT:
        raise ValidationError("That amount is too large.")
    decimals = max(0, -field.data.normalize().as_tuple().exponent)
    if form.currency.data == "KHR" and decimals > 0:
        raise ValidationError("Riel amounts can't have decimals.")
    if decimals > 2:
        raise ValidationError("Use at most two decimals.")


def not_in_future(_form, field):
    if field.data and field.data > today():
        raise ValidationError("The date can't be in the future.")
    if field.data and field.data < date(2000, 1, 1):
        raise ValidationError("Use a date from 2000 or later.")


def required(message):
    return InputRequired(message)


class AmountField(DecimalField):
    def process_formdata(self, valuelist):
        try:
            super().process_formdata([v.replace(",", "") for v in valuelist])
        except ValueError:
            raise ValueError("Enter a number, for example 12.50.") from None


def amount_field(label="Amount"):
    return AmountField(
        label, places=None, validators=[required("Enter an amount."), valid_amount]
    )


def currency_field():
    return SelectField("Currency", choices=list(CURRENCIES))


# ---------- Account ----------

def _new_password_field(label):
    return PasswordField(
        label,
        validators=[
            required("Choose a password."),
            Length(8, 128, "Use between 8 and 128 characters."),
        ],
    )


class RegisterForm(FlaskForm):
    name = StringField(
        "Name", filters=[_strip], validators=[required("Enter your name."), Length(1, 80)]
    )
    email = StringField(
        "Email",
        filters=[_strip, _lower],
        validators=[required("Enter your email."), Length(max=254), valid_email],
    )
    password = _new_password_field("Password")
    confirm = PasswordField(
        "Repeat password",
        validators=[
            required("Repeat the password."),
            EqualTo("password", "The passwords don't match."),
        ],
    )

    def validate_email(self, field):
        if db.session.scalar(select(User.id).where(User.email == field.data)):
            raise ValidationError("An account with this email already exists. Log in instead.")


class LoginForm(FlaskForm):
    email = StringField(
        "Email",
        filters=[_strip, _lower],
        validators=[required("Enter your email."), Length(max=254)],
    )
    password = PasswordField("Password", validators=[required("Enter your password."), Length(max=128)])
    remember = BooleanField("Keep me logged in")


class ProfileForm(FlaskForm):
    name = StringField(
        "Name", filters=[_strip], validators=[required("Enter your name."), Length(1, 80)]
    )
    email = StringField(
        "Email",
        filters=[_strip, _lower],
        validators=[required("Enter your email."), Length(max=254), valid_email],
    )

    def validate_email(self, field):
        taken = select(User.id).where(User.email == field.data, User.id != current_user.id)
        if db.session.scalar(taken):
            raise ValidationError("Another account already uses this email.")


class _CurrentPasswordForm(FlaskForm):
    current_password = PasswordField(
        "Current password", validators=[required("Enter your current password."), Length(max=128)]
    )

    def validate_current_password(self, field):
        if not current_user.check_password(field.data):
            raise ValidationError("That isn't your current password.")


class PasswordForm(_CurrentPasswordForm):
    new_password = _new_password_field("New password")
    confirm = PasswordField(
        "Repeat new password",
        validators=[
            required("Repeat the new password."),
            EqualTo("new_password", "The passwords don't match."),
        ],
    )


class DeleteAccountForm(_CurrentPasswordForm):
    pass


class MoneySettingsForm(FlaskForm):
    base_currency = SelectField(
        "Main currency", choices=[SelectChoice(code, name) for code, name in CURRENCIES.items()]
    )
    khr_per_usd = DecimalField(
        "Riel for 1 US dollar",
        places=None,
        validators=[
            required("Enter an exchange rate."),
            NumberRange(100, 100000, "Enter a rate between 100 and 100,000."),
        ],
    )
    alert_percent = IntegerField(
        "Warn me when a budget reaches (%)",
        validators=[
            required("Enter a percentage."),
            NumberRange(10, 100, "Enter a percentage from 10 to 100."),
        ],
    )

    def validate_khr_per_usd(self, field):
        if field.data is not None and field.data != round(field.data, 2):
            raise ValidationError("Use at most two decimals.")


# ---------- Money records ----------

class TransactionForm(FlaskForm):
    kind = RadioField(
        "Type", choices=[SelectChoice("expense", "Expense"), SelectChoice("income", "Income")]
    )
    amount = amount_field()
    currency = currency_field()
    category = SelectField(
        "Category",
        choices=[SelectChoice(name, optgroup="Expense") for name in EXPENSE_CATEGORIES]
        + [SelectChoice(name, optgroup="Income") for name in INCOME_CATEGORIES],
    )
    date = DateField("Date", validators=[required("Choose a date."), not_in_future])
    description = StringField("Description (optional)", filters=[_strip], validators=[Length(max=120)])

    def validate_category(self, field):
        if self.kind.data and field.data not in categories_for(self.kind.data):
            raise ValidationError(f"Choose a category for {self.kind.data}.")


class BudgetForm(FlaskForm):
    category = SelectField("Limit for", choices=[OVERALL, *EXPENSE_CATEGORIES])
    amount = amount_field("Monthly limit")
    currency = currency_field()


class GoalForm(FlaskForm):
    name = StringField(
        "What are you saving for?",
        filters=[_strip],
        validators=[required("Give the goal a name."), Length(1, 80)],
    )
    amount = amount_field("Target amount")
    currency = currency_field()
    target_date = DateField("Target date (optional)", validators=[Optional()])

    def validate_target_date(self, field):
        # An existing goal may keep a date that has already passed.
        if field.data and field.data != field.object_data and field.data <= today():
            raise ValidationError("Choose a date after today.")


class ContributionForm(FlaskForm):
    amount = amount_field()
    currency = currency_field()
    date = DateField("Date", validators=[required("Choose a date."), not_in_future])
    note = StringField("Note (optional)", filters=[_strip], validators=[Length(max=120)])
