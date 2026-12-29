"""Fixed lists used across the app. Add or rename categories here."""

CURRENCIES = {"USD": "US dollar (USD)", "KHR": "Cambodian riel (KHR)"}
DEFAULT_KHR_PER_USD = 4100

# name: (icon from Bootstrap Icons, chart colour slot 1-8, or 0 for gray)
# Each category keeps its own colour in every chart.
EXPENSE_CATEGORIES = {
    "Food & drinks": ("cup-hot", 2),
    "Housing": ("house", 1),
    "Transport": ("scooter", 4),
    "Bills & utilities": ("lightning-charge", 3),
    "Shopping": ("bag", 5),
    "Health": ("heart-pulse", 6),
    "Education": ("book", 7),
    "Entertainment": ("controller", 8),
    "Other": ("three-dots", 0),
}
INCOME_CATEGORIES = {
    "Salary": ("briefcase", 1),
    "Freelance": ("laptop", 2),
    "Business": ("shop", 3),
    "Allowance": ("wallet2", 4),
    "Gifts": ("gift", 5),
    "Investments": ("graph-up-arrow", 6),
    "Other income": ("three-dots", 0),
}
# Stored in Budget.category for the limit that covers all spending in a month.
OVERALL = "All spending"


def categories_for(kind):
    return INCOME_CATEGORIES if kind == "income" else EXPENSE_CATEGORIES


def category_info(name):
    icon, slot = EXPENSE_CATEGORIES.get(name) or INCOME_CATEGORIES.get(name) or ("wallet2", 0)
    return {"icon": icon, "slot": slot}
