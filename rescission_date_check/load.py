import json
from decimal import Decimal
from typing import Any, Dict, List, Optional

from .model import AMOUNT_KEYS, FIRST_DAY, LAST_DAY, TYPES, Consumer, InputError, Loan, is_word, parse_date, parse_money

LOAN_KEYS = ("loan_id", "transaction_type", "principal_dwelling", "consummation_date", "material_disclosures_date", "consumers",
             "disclosed_expiration_date", "disbursement_date", "disbursed_to_escrow", "waiver_signed_by_all")
CONSUMER_KEYS = ("id", "notice_delivered_date", "copies", "electronic")


def need(obj: Any, keys: Any, where: str) -> Dict[str, Any]:
    if not isinstance(obj, dict):
        raise InputError("%s: expected an object" % where)
    for key in keys:
        if key not in obj:
            raise InputError("%s: missing key '%s'" % (where, key))
    return obj


def need_date(value: Any, where: str, nullable: bool = False) -> Any:
    if value is None and nullable:
        return None
    found = parse_date(value)
    if found is None or not FIRST_DAY <= found <= LAST_DAY:
        raise InputError("%s: not a date written as YYYY-MM-DD from %s to %s" % (where, FIRST_DAY.isoformat(), LAST_DAY.isoformat()))
    return found


def need_bool(value: Any, where: str) -> bool:
    if not isinstance(value, bool):
        raise InputError("%s: expected true or false" % where)
    return value


def load_consumer(index: int, raw: Any, where: str) -> Consumer:
    where = "%s.consumers[%d]" % (where, index)
    obj = need(raw, CONSUMER_KEYS, where)
    if not is_word(obj["id"]):
        raise InputError("%s.id: expected a short word with no spaces" % where)
    copies = obj["copies"]
    if isinstance(copies, bool) or not isinstance(copies, int) or copies < 0 or copies > 99:
        raise InputError("%s.copies: expected a whole number from 0 to 99" % where)
    return Consumer(obj["id"], need_date(obj["notice_delivered_date"], where + ".notice_delivered_date", True), copies, need_bool(obj["electronic"], where + ".electronic"))


def load_amounts(obj: Dict[str, Any], where: str) -> Dict[str, Decimal]:
    raw = need(obj.get("amounts"), AMOUNT_KEYS, where + ".amounts")
    found: Dict[str, Decimal] = {}
    for key in AMOUNT_KEYS:
        value = parse_money(raw[key])
        if value is None:
            raise InputError("%s.amounts.%s: expected a decimal string such as 49800.00" % (where, key))
        found[key] = value
    return found


def load_loan(index: int, raw: Any) -> Loan:
    where = "loans[%d]" % index
    obj = need(raw, LOAN_KEYS, where)
    if not is_word(obj["loan_id"]):
        raise InputError("%s.loan_id: expected a short word with no spaces" % where)
    kind = obj["transaction_type"]
    if not isinstance(kind, str) or kind not in TYPES:
        raise InputError("%s.transaction_type: expected one of %s" % (where, ", ".join(TYPES)))
    same, amounts = False, {}
    if kind == "refinance":
        same = need_bool(need(obj, ("same_creditor",), where)["same_creditor"], where + ".same_creditor")
        if same:
            amounts = load_amounts(obj, where)
    if not isinstance(obj["consumers"], list) or not obj["consumers"]:
        raise InputError("%s.consumers: expected a list with at least one consumer" % where)
    return Loan(obj["loan_id"], kind, need_bool(obj["principal_dwelling"], where + ".principal_dwelling"), same, amounts,
                need_date(obj["consummation_date"], where + ".consummation_date"), need_date(obj["material_disclosures_date"], where + ".material_disclosures_date", True),
                [load_consumer(i, c, where) for i, c in enumerate(obj["consumers"])], need_date(obj["disclosed_expiration_date"], where + ".disclosed_expiration_date", True),
                need_date(obj["disbursement_date"], where + ".disbursement_date", True), need_bool(obj["disbursed_to_escrow"], where + ".disbursed_to_escrow"),
                need_bool(obj["waiver_signed_by_all"], where + ".waiver_signed_by_all"))


def reject_constant(name: str) -> Any:
    raise ValueError(name)


def load_loans(text: str) -> List[Loan]:
    """Parse one file's text. Anything that is not the documented shape raises InputError."""
    try:
        doc = json.loads(text, parse_constant=reject_constant)
    except (ValueError, RecursionError):
        raise InputError("not valid JSON")
    obj = need(doc, ("loans",), "the file")
    if not isinstance(obj["loans"], list) or not obj["loans"]:
        raise InputError("loans: expected a list with at least one loan")
    return [load_loan(i, loan) for i, loan in enumerate(obj["loans"])]
