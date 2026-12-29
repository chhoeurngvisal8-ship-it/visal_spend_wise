"""Currency conversion and display. Stored records are never changed by these."""
from decimal import ROUND_HALF_UP, Decimal


def convert(amount, source, target, khr_per_usd):
    """Convert between USD and KHR using the user's own exchange rate."""
    amount = Decimal(amount)
    if source == target:
        return amount
    if source == "USD":
        return amount * khr_per_usd
    return amount / khr_per_usd


def to_base(amount, currency, user):
    return convert(amount, currency, user.base_currency, user.khr_per_usd)


def round_money(amount, currency):
    places = Decimal("1") if currency == "KHR" else Decimal("0.01")
    return Decimal(amount).quantize(places, rounding=ROUND_HALF_UP)


def format_money(amount, currency):
    value = round_money(amount, currency)
    sign = "\u2212" if value < 0 else ""
    if currency == "KHR":
        return f"{sign}{abs(value):,.0f}\u00a0\u17db"
    return f"{sign}${abs(value):,.2f}"
