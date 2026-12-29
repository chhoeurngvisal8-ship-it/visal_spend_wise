"""Safe access to records that belong to the signed-in user."""
from flask import abort
from flask_login import current_user
from sqlalchemy import select

from ..extensions import db


def get_owned_or_404(model, record_id):
    """Load a record, or show "not found" if it is missing or someone else's."""
    record = db.session.scalar(
        select(model).where(model.id == record_id, model.user_id == current_user.id)
    )
    if record is None:
        abort(404)
    return record
