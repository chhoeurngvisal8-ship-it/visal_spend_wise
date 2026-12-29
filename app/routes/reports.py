"""Monthly financial reports: view, print or download."""
from flask import Blueprint, Response, render_template, request
from flask_login import current_user, login_required

from ..services.dates import parse_month
from ..services.reports import build_report, report_csv

bp = Blueprint("reports", __name__, url_prefix="/reports")


@bp.get("/")
@login_required
def index():
    month = parse_month(request.args.get("month"))
    return render_template("reports.html", month=month, report=build_report(current_user, month))


@bp.get("/download")
@login_required
def download():
    month = parse_month(request.args.get("month"))
    return Response(
        report_csv(current_user, build_report(current_user, month)),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=spendwise-{month:%Y-%m}.csv"},
    )
