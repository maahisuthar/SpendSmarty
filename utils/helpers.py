import re
import calendar
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from flask import session
from database.db import get_db

CURRENCY_SYMBOLS = {
    "INR": "₹",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "JPY": "¥",
}

PAYMENT_METHODS = [
    "UPI",
    "Cash",
    "Debit Card",
    "Credit Card",
    "Bank Transfer",
    "Net Banking",
    "Wallet",
    "Other",
]

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
MONTH_REGEX = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def get_currency_symbol(currency_code="INR"):
    """Return display symbol for a currency code."""
    return CURRENCY_SYMBOLS.get((currency_code or "INR").upper(), "₹")


def _format_indian_number(integer_part):
    """Format an integer string using Indian numbering system (e.g. 12,34,567)."""
    if len(integer_part) <= 3:
        return integer_part
    last_three = integer_part[-3:]
    rest = integer_part[:-3]
    groups = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    groups.reverse()
    return ",".join(groups) + "," + last_three


def format_currency(amount, currency_code="INR"):
    """Format numeric amount with the user's currency symbol."""
    try:
        value = float(amount or 0)
    except (TypeError, ValueError):
        value = 0.0

    symbol = get_currency_symbol(currency_code)
    negative = value < 0
    abs_val = abs(value)
    decimals = 0 if (currency_code or "").upper() == "JPY" else 2
    formatted = f"{abs_val:.{decimals}f}"

    if "." in formatted:
        int_part, dec_part = formatted.split(".")
        dec_suffix = f".{dec_part}"
    else:
        int_part = formatted
        dec_suffix = ""

    if (currency_code or "INR").upper() == "INR":
        grouped = _format_indian_number(int_part)
    else:
        grouped = f"{int(int_part):,}"

    prefix = "-" if negative else ""
    return f"{prefix}{symbol}{grouped}{dec_suffix}"


def current_month_str():
    """Return current year-month as YYYY-MM."""
    return date.today().strftime("%Y-%m")


def parse_month_year(value):
    """Validate YYYY-MM string or return current month."""
    if value and MONTH_REGEX.match(value.strip()):
        return value.strip()
    return current_month_str()


def month_bounds(month_year):
    """Return (start_date, end_date) ISO strings for a YYYY-MM string."""
    year, month = map(int, month_year.split("-"))
    last_day = calendar.monthrange(year, month)[1]
    start = date(year, month, 1).isoformat()
    end = date(year, month, last_day).isoformat()
    return start, end


def month_label(month_year):
    """Convert YYYY-MM to human-readable e.g. 'December 2026'."""
    year, month = map(int, month_year.split("-"))
    return date(year, month, 1).strftime("%B %Y")


def recent_months(month_year, count=6):
    """Return list of `count` YYYY-MM strings ending at `month_year`."""
    year, month = map(int, month_year.split("-"))
    months = []
    for _ in range(count):
        months.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    months.reverse()
    return months


def is_valid_email(email):
    """Check if email matches basic valid structure."""
    return bool(email and EMAIL_REGEX.match(email.strip()))


def parse_amount(raw_value, allow_zero=False):
    """Parse monetary amount safely; returns Decimal or None if invalid."""
    try:
        val = Decimal(str(raw_value).strip())
    except (InvalidOperation, AttributeError, ValueError):
        return None
    if allow_zero:
        if val < 0:
            return None
    elif val <= 0:
        return None
    return val.quantize(Decimal("0.01"))


def parse_date(raw_date):
    """Parse YYYY-MM-DD string into a date object, or None if invalid."""
    if not raw_date:
        return None
    try:
        return datetime.strptime(str(raw_date).strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def get_current_user():
    """Fetch currently logged-in user row from PostgreSQL, or None."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    db = get_db()
    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, full_name, email, currency, theme_preference, created_at
            FROM users
            WHERE id = %s
            """,
            (user_id,),
        )
        return cursor.fetchone()
