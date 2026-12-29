"""Savings goals and the money added to them."""
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..forms import ContributionForm, GoalForm
from ..models import SavingsContribution, SavingsGoal
from ..services import finance
from ..services.dates import today
from ..services.records import get_owned_or_404

bp = Blueprint("goals", __name__, url_prefix="/goals")


def _to_goal(goal_id):
    return redirect(url_for("goals.detail", goal_id=goal_id))


@bp.get("/")
@login_required
def index():
    return render_template(
        "goals/index.html",
        goals=finance.goal_statuses(current_user),
        saved=finance.saved_total(current_user),
    )


def _fill_goal(form, goal):
    goal.name = form.name.data
    goal.target_amount = form.amount.data
    goal.currency = form.currency.data
    goal.target_date = form.target_date.data


@bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    form = GoalForm()
    if request.method == "GET":
        form.currency.data = current_user.base_currency
    if form.validate_on_submit():
        goal = SavingsGoal(user_id=current_user.id)
        _fill_goal(form, goal)
        db.session.add(goal)
        db.session.commit()
        flash("Goal created. Add your first contribution.", "success")
        return _to_goal(goal.id)
    return render_template("goals/form.html", form=form, goal=None)


@bp.route("/<int:goal_id>/edit", methods=["GET", "POST"])
@login_required
def edit(goal_id):
    goal = get_owned_or_404(SavingsGoal, goal_id)
    form = GoalForm(obj=goal, amount=goal.target_amount)
    if form.validate_on_submit():
        _fill_goal(form, goal)
        db.session.commit()
        flash("Changes saved.", "success")
        return _to_goal(goal.id)
    return render_template("goals/form.html", form=form, goal=goal)


@bp.post("/<int:goal_id>/delete")
@login_required
def delete(goal_id):
    db.session.delete(get_owned_or_404(SavingsGoal, goal_id))
    db.session.commit()
    flash("Goal deleted.", "success")
    return redirect(url_for("goals.index"))


@bp.route("/<int:goal_id>", methods=["GET", "POST"])
@login_required
def detail(goal_id):
    """Shows a goal and its history. Sending the form adds a contribution."""
    goal = get_owned_or_404(SavingsGoal, goal_id)
    form = ContributionForm()
    if request.method == "GET":
        form.currency.data = goal.currency
        form.date.data = today()
    if form.validate_on_submit():
        contribution = SavingsContribution(user_id=current_user.id, goal_id=goal.id)
        form.populate_obj(contribution)
        db.session.add(contribution)
        db.session.commit()
        flash("Contribution added.", "success")
        return _to_goal(goal.id)
    return render_template(
        "goals/detail.html", status=finance.goal_status(goal, current_user), form=form
    )


@bp.route("/contributions/<int:contribution_id>/edit", methods=["GET", "POST"])
@login_required
def edit_contribution(contribution_id):
    contribution = get_owned_or_404(SavingsContribution, contribution_id)
    form = ContributionForm(obj=contribution)
    if form.validate_on_submit():
        form.populate_obj(contribution)
        db.session.commit()
        flash("Changes saved.", "success")
        return _to_goal(contribution.goal_id)
    return render_template("goals/contribution_form.html", form=form, contribution=contribution)


@bp.post("/contributions/<int:contribution_id>/delete")
@login_required
def delete_contribution(contribution_id):
    contribution = get_owned_or_404(SavingsContribution, contribution_id)
    goal_id = contribution.goal_id
    db.session.delete(contribution)
    db.session.commit()
    flash("Contribution deleted.", "success")
    return _to_goal(goal_id)
