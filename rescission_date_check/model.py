from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, NamedTuple, Optional

MAX_FILE_BYTES = 1000000
CHECKS = ("exemption", "expiration-date", "notice-delivery", "disbursement-timing")
TYPES = ("refinance", "home_equity", "purchase", "construction", "added_security_interest")
AMOUNT_KEYS = ("new_amount_financed", "unpaid_principal", "earned_unpaid_finance_charge", "refinance_costs")
FIRST_DAY = date(2021, 1, 1)
LAST_DAY = date(2035, 12, 31)
DIGITS = "0123456789"
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


class InputError(Exception):
    """The run exits 2 with one stderr line."""


class Finding(NamedTuple):
    file: str
    loan_id: str
    check: str
    severity: str
    message: str


class Consumer(NamedTuple):
    cid: str
    notice: Optional[date]
    copies: int
    electronic: bool


class Loan(NamedTuple):
    loan_id: str
    kind: str
    principal: bool
    same_creditor: bool
    amounts: Dict[str, Decimal]
    consummation: date
    disclosures: Optional[date]
    consumers: List[Consumer]
    disclosed: Optional[date]
    disbursed: Optional[date]
    escrow: bool
    waiver: bool


def parse_date(text: Any) -> Optional[date]:
    """An ISO date written exactly as YYYY-MM-DD, or None. Python versions differ on other spellings, so only this one is read."""
    if not isinstance(text, str) or len(text) != 10 or text[4] != "-" or text[7] != "-":
        return None
    parts = (text[0:4], text[5:7], text[8:10])
    if not all(c in DIGITS for part in parts for c in part):
        return None
    try:
        return date(int(parts[0]), int(parts[1]), int(parts[2]))
    except ValueError:
        return None


def parse_money(text: Any) -> Optional[Decimal]:
    """A decimal string such as 49800.00: digits with at most one full stop and at most two decimals, no sign, no exponent."""
    if not isinstance(text, str) or text == "" or len(text) > 15:
        return None
    whole, dot, frac = text.partition(".")
    if whole == "" or not all(c in DIGITS for c in whole) or len(frac) > 2 or not all(c in DIGITS for c in frac):
        return None
    if dot and frac == "":
        return None
    return Decimal(text)


def is_word(value: Any) -> bool:
    """A non-empty printable string with no space, safe to print on one output line."""
    return isinstance(value, str) and value != "" and value.isprintable() and " " not in value and len(value) <= 64


def shown(day: date) -> str:
    return "%s %s" % (WEEKDAYS[day.weekday()], day.isoformat())
