"""Date helpers. A month is represented by its first day."""
import calendar
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

from flask import current_app


def today():
    return datetime.now(ZoneInfo(current_app.config["APP_TIMEZONE"])).date()


def month_start(day):
    return day.replace(day=1)


def add_months(month, count):
    index = month.year * 12 + month.month - 1 + count
    return date(index // 12, index % 12 + 1, 1)


def days_in_month(month):
    return calendar.monthrange(month.year, month.month)[1]


def parse_month(text):
    """Turn '2026-12' into a date. Anything invalid becomes the current month."""
    if re.fullmatch(r"20\d{2}-(0[1-9]|1[0-2])", text or "", re.ASCII):
        return date(int(text[:4]), int(text[5:]), 1)
    return month_start(today())
