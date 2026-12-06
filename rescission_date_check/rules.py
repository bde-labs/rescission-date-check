from datetime import date
from decimal import Decimal
from typing import List, Optional, Tuple

from .days import expiry, three_years
from .model import InputError, Loan, shown

Row = Tuple[str, str, str]


def new_advance(loan: Loan) -> Decimal:
    a = loan.amounts
    return a["new_amount_financed"] - (a["unpaid_principal"] + a["earned_unpaid_finance_charge"] + a["refinance_costs"])


def exemption_rows(loan: Loan) -> Tuple[List[Row], bool]:
    """The rows for the exemption check and whether checks 2 to 4 still run."""
    if not loan.principal:
        return [("exemption", "info", "not rescindable: the loan is not on the consumer's principal dwelling")], False
    if loan.kind in ("purchase", "construction"):
        return [("exemption", "info", "exempt residential mortgage transaction (%s of the principal dwelling)" % loan.kind)], False
    if loan.kind == "refinance" and loan.same_creditor:
        advance = new_advance(loan)
        if advance <= 0:
            return [("exemption", "info", "exempt: same-creditor refinance with no new advance")], False
        return [("exemption", "warning", "rescindable to the extent of the new advance $%s" % advance.quantize(Decimal("0.01")))], True
    return [], True


def start_day(loan: Loan) -> Optional[date]:
    """The day the cancel period starts: the latest of consummation, the disclosures and every notice, or None if one is missing."""
    days = [loan.consummation] + [c.notice for c in loan.consumers]
    if loan.kind != "added_security_interest":
        days.append(loan.disclosures)
    if any(d is None for d in days):
        return None
    return max(d for d in days if d is not None)


def expiration_rows(loan: Loan, computed: Optional[date]) -> List[Row]:
    if computed is None:
        return []
    last = "the last day to cancel is %s" % shown(computed)
    if loan.disclosed is None:
        return [("expiration-date", "error", "the notice prints no cancel-by date; %s" % last)]
    printed = "the notice prints %s" % shown(loan.disclosed)
    if loan.disclosed < computed:
        return [("expiration-date", "error", "%s but %s" % (printed, last))]
    if loan.disclosed > computed:
        return [("expiration-date", "warning", "%s, later than needed; %s (a longer period is allowed)" % (printed, last))]
    return [("expiration-date", "info", "the printed cancel-by date matches the computed last day, %s" % shown(computed))]


def delivery_rows(loan: Loan) -> List[Row]:
    rows: List[Row] = []
    for c in loan.consumers:
        needed = 1 if c.electronic else 2
        if c.notice is None:
            rows.append(("notice-delivery", "error", "consumer %s has no notice_delivered_date" % c.cid))
        if c.copies < needed:
            rows.append(("notice-delivery", "error", "consumer %s has copies=%d (%s); %d required" % (c.cid, c.copies, "electronic" if c.electronic else "paper", needed)))
    if loan.kind != "added_security_interest" and loan.disclosures is None:
        rows.append(("notice-delivery", "error", "material_disclosures_date is missing"))
    if rows:
        rows.append(("notice-delivery", "info", "the right to cancel may last until %s, three years after consummation (an earlier transfer or sale of the property ends it sooner)" % three_years(loan.consummation).isoformat()))
    return rows


def disbursement_rows(loan: Loan, computed: Optional[date]) -> List[Row]:
    if loan.disbursed is None:
        return []
    paid = loan.disbursed.isoformat()
    if computed is None:
        problem = "money went out on %s but the cancel period never started (a notice or the disclosures are missing)" % paid
    else:
        limit = computed if loan.disclosed is None else max(computed, loan.disclosed)
        if loan.disbursed > limit:
            return []
        problem = "money went out on %s, on or before the last day to cancel, %s" % (paid, shown(limit))
    if loan.escrow:
        return [("disbursement-timing", "info", "%s; it went into escrow, which is allowed" % problem)]
    if loan.waiver:
        return [("disbursement-timing", "info", "%s; waiver present, the bona fide emergency is not judged" % problem)]
    return [("disbursement-timing", "error", problem)]


def check_loan(loan: Loan) -> List[Row]:
    rows, runs = exemption_rows(loan)
    if not runs:
        return rows
    start = start_day(loan)
    try:
        computed = expiry(start) if start is not None else None
    except InputError as problem:
        raise InputError("%s: %s" % (loan.loan_id, problem))
    return rows + expiration_rows(loan, computed) + delivery_rows(loan) + disbursement_rows(loan, computed)
