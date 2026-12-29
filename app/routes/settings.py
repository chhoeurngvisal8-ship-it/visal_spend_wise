"""Profile, currency, theme, password and account removal."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from ..extensions import db, limiter
from ..forms import DeleteAccountForm, MoneySettingsForm, PasswordForm, ProfileForm

bp = Blueprint("settings", __name__, url_prefix="/settings")


def _page(**submitted):
    """Show the page. The form that was just sent keeps its values and errors."""
    # formdata=None stops the other forms from reading the submitted values.
    forms = {
        "profile": ProfileForm(formdata=None, obj=current_user),
        "money": MoneySettingsForm(formdata=None, obj=current_user),
        "password": PasswordForm(formdata=None),
        "remove": DeleteAccountForm(formdata=None),
    }
    forms.update(submitted)
    return render_template("settings.html", **forms)


def _saved(message):
    flash(message, "success")
    return redirect(url_for("settings.index"))


@bp.get("/")
@login_required
def index():
    return _page()


@bp.post("/profile")
@login_required
def profile():
    form = ProfileForm()
    if form.validate_on_submit():
        form.populate_obj(current_user)
        try:
            db.session.commit()
            return _saved("Profile saved.")
        except IntegrityError:
            db.session.rollback()
            form.email.errors = ["Another account already uses this email."]
    return _page(profile=form)


@bp.post("/money")
@login_required
def money():
    form = MoneySettingsForm()
    if form.validate_on_submit():
        form.populate_obj(current_user)
        db.session.commit()
        return _saved("Currency and alerts saved.")
    return _page(money=form)


@bp.post("/theme")
@login_required
def theme():
    choice = request.form.get("theme")
    if choice not in ("dark", "light"):
        abort(400)
    current_user.theme = choice
    db.session.commit()
    return "", 204


@bp.post("/password")
@login_required
@limiter.limit("10 per minute")
def password():
    form = PasswordForm()
    if form.validate_on_submit():
        user = current_user._get_current_object()
        user.set_password(form.new_password.data)
        db.session.commit()
        login_user(user)  # keep this device signed in, sign out the others
        return _saved("Password changed. Other devices were logged out.")
    return _page(password=form)


@bp.post("/delete-account")
@login_required
@limiter.limit("10 per minute")
def delete_account():
    form = DeleteAccountForm()
    if form.validate_on_submit():
        user = current_user._get_current_object()
        logout_user()
        db.session.delete(user)
        db.session.commit()
        flash("Your account and all its records were deleted.", "success")
        return redirect(url_for("auth.login"))
    return _page(remove=form)
