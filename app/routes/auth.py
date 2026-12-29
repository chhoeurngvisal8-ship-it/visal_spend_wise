"""Register, log in and log out."""
from urllib.parse import urlsplit

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db, limiter, login_manager
from ..forms import LoginForm, RegisterForm
from ..models import User

bp = Blueprint("auth", __name__)

login_manager.login_view = "auth.login"
login_manager.login_message = "Log in to continue."
login_manager.login_message_category = "info"

# Checked when an email is unknown, so both cases take the same time.
_DUMMY_HASH = generate_password_hash("no such account")


def _safe_next():
    """Only follow links back into this site after login."""
    target = request.args.get("next", "")
    parts = urlsplit(target)
    is_local = target.startswith("/") and not target.startswith("//") and "\\" not in target
    if is_local and not parts.netloc and not parts.scheme and target.isprintable():
        return target
    return url_for("dashboard.index")


@bp.route("/register", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    form = RegisterForm()
    if form.validate_on_submit():
        user = User(name=form.name.data, email=form.email.data)
        user.set_password(form.password.data)
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:  # the same email was registered a moment ago
            db.session.rollback()
            form.email.errors = ["An account with this email already exists. Log in instead."]
        else:
            login_user(user)
            flash("Your account is ready. Add your first transaction to get started.", "success")
            return redirect(url_for("dashboard.index"))
    return render_template("auth/register.html", form=form)


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    form = LoginForm()
    if form.validate_on_submit():
        user = db.session.scalar(select(User).where(User.email == form.email.data))
        password_ok = check_password_hash(
            user.password_hash if user else _DUMMY_HASH, form.password.data
        )
        if user and password_ok:
            login_user(user, remember=form.remember.data)
            return redirect(_safe_next())
        flash("The email or password is wrong.", "danger")
    return render_template("auth/login.html", form=form)


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    flash("You're logged out.", "success")
    return redirect(url_for("auth.login"))
