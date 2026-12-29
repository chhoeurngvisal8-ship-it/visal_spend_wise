"""Turns totals into plain lists that Chart.js can draw."""
from ..constants import category_info
from .dates import add_months
from .finance import total


def month_range(first, last):
    months = []
    while first <= last:
        months.append(first)
        first = add_months(first, 1)
    return months


def monthly_series(totals, kind, first, last, category=None):
    months = month_range(first, last)
    return {
        "labels": [f"{m:%b %Y}" for m in months],
        "values": [round(float(total(totals, kind, m, category)), 2) for m in months],
    }


def category_series(categories):
    return {
        "labels": [name for name, _, _ in categories],
        "values": [round(float(amount), 2) for _, amount, _ in categories],
        "slots": [category_info(name)["slot"] for name, _, _ in categories],
    }
