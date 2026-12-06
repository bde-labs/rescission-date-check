import io
import json
import os
import unittest
from datetime import date
from typing import Any, Dict, List, Optional, Tuple, Union

from rescission_date_check.cli import main
from rescission_date_check.days import expiry, holidays, three_years

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")
NL = chr(10)
Doc = Dict[str, Any]


def iso(text: str) -> date:
    return date(int(text[0:4]), int(text[5:7]), int(text[8:10]))


def consumer(cid: str = "C1", notice: Optional[str] = "2026-11-19", copies: int = 2, electronic: bool = False) -> Doc:
    return {"id": cid, "notice_delivered_date": notice, "copies": copies, "electronic": electronic}


def loan(**changes: Any) -> Doc:
    base: Doc = {"loan_id": "RS-1", "transaction_type": "refinance", "principal_dwelling": True, "same_creditor": False, "consummation_date": "2026-11-19",
                 "material_disclosures_date": "2026-11-19", "consumers": [consumer("C1"), consumer("C2")], "disclosed_expiration_date": "2026-11-23",
                 "disbursement_date": "2026-11-24", "disbursed_to_escrow": False, "waiver_signed_by_all": False}
    base.update(changes)
    return base


def amounts(costs: str = "1000.00") -> Doc:
    return {"new_amount_financed": "51000.00", "unpaid_principal": "49800.00", "earned_unpaid_finance_charge": "200.00", "refinance_costs": costs}


def run(source: Union[Doc, str, bytes], *flags: str) -> Tuple[int, str, str]:
    if isinstance(source, dict):
        source = json.dumps({"loans": [source]})
    data = source if isinstance(source, bytes) else source.encode("utf-8")
    out, err = io.StringIO(), io.StringIO()
    code = main(list(flags) + ["t.json"], out, err, lambda path: data)
    return code, out.getvalue(), err.getvalue()


def has(out: str, check: str, severity: str, fragment: str = "") -> bool:
    prefix = "t.json:RS-1 %s %s: " % (check, severity)
    return any(row.startswith(prefix) and fragment in row for row in out.split(NL))


def count(out: str, check: str, severity: Optional[str] = None) -> int:
    return sum(1 for row in out.split(NL) if row.startswith("t.json:RS-1 %s " % check) and (severity is None or (" %s: " % severity) in row))


def sample(name: str) -> Tuple[int, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main([os.path.join(SAMPLES, name)], out, err)
    return code, out.getvalue().replace(SAMPLES + os.sep, "")


def start_on(day: str, **changes: Any) -> Doc:
    """A loan whose period starts on the given day (consummation, disclosures and notices all on it)."""
    return loan(consummation_date=day, material_disclosures_date=day, consumers=[consumer("C1", day), consumer("C2", day)], **changes)


class RescissionDateCheckTests(unittest.TestCase):
    def assert_exit2(self, source: Union[Doc, str, bytes], fragment: str) -> None:
        code, out, err = run(source)
        self.assertEqual((code, out), (2, ""), out)
        self.assertTrue(err.startswith("error: t.json: ") and fragment in err and err.count(NL) == 1, err)

    def assert_expiry(self, cases: List[Tuple[str, str]]) -> None:
        for start, last in cases:
            self.assertEqual(expiry(iso(start)).isoformat(), last, start)

    def test_valid_refi_sample_exits_0_with_only_an_info_line(self) -> None:
        code, out = sample("valid-refi.json")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip().split(NL), ["valid-refi.json:RS-1001 expiration-date info: the printed cancel-by date matches the computed last day, Mon 2026-11-23",
                                                  "files: 1, loans: 1, errors: 0, warnings: 0"])

    def test_memorial_day_sample_exits_1_on_expiration_and_disbursement(self) -> None:
        code, out = sample("memorial-day.json")
        self.assertEqual(code, 1)
        self.assertIn("expiration-date error: the notice prints Tue 2026-05-26 but the last day to cancel is Wed 2026-05-27", out)
        self.assertIn("disbursement-timing error: money went out on 2026-05-27, on or before the last day to cancel, Wed 2026-05-27", out)

    def test_exempt_sample_exits_0_with_two_exemptions_and_one_warning(self) -> None:
        code, out = sample("exempt.json")
        self.assertEqual(code, 0)
        self.assertEqual(out.count("exemption info: "), 2, out)
        self.assertIn("exemption warning: rescindable to the extent of the new advance $600.00", out)

    def test_missing_notice_sample_exits_1(self) -> None:
        code, out = sample("missing-notice.json")
        self.assertEqual(code, 1)
        self.assertEqual(out.strip().split(NL)[-1], "files: 1, loans: 1, errors: 3, warnings: 0")

    def test_calendar_saturday_counts_and_sunday_does_not(self) -> None:
        self.assert_expiry([("2026-11-19", "2026-11-23"), ("2026-11-24", "2026-11-28")])

    def test_calendar_thanksgiving_is_skipped(self) -> None:
        self.assert_expiry([("2026-11-23", "2026-11-27"), ("2026-11-24", "2026-11-28")])

    def test_calendar_observed_holidays_still_count(self) -> None:
        self.assert_expiry([("2026-07-01", "2026-07-06"), ("2027-12-22", "2027-12-27"), ("2027-12-29", "2028-01-03"), ("2027-06-16", "2027-06-21")])

    def test_calendar_veterans_day_on_a_sunday(self) -> None:
        self.assert_expiry([("2029-11-08", "2029-11-12")])

    def test_calendar_juneteenth_2021_depends_on_the_start_day(self) -> None:
        self.assert_expiry([("2021-06-16", "2021-06-19"), ("2021-06-18", "2021-06-23")])

    def test_calendar_comment_examples(self) -> None:
        self.assert_expiry([("2029-06-01", "2029-06-05"), ("2029-06-04", "2029-06-07")])

    def test_calendar_memorial_day_is_skipped(self) -> None:
        self.assert_expiry([("2026-05-22", "2026-05-27")])

    def test_holidays_of_2026(self) -> None:
        self.assertEqual([d.isoformat() for d in holidays(2026)], ["2026-01-01", "2026-01-19", "2026-02-16", "2026-05-25", "2026-06-19", "2026-07-04",
                                                                    "2026-09-07", "2026-10-12", "2026-11-11", "2026-11-26", "2026-12-25"])

    def test_holidays_of_2027(self) -> None:
        self.assertEqual([d.isoformat() for d in holidays(2027)], ["2027-01-01", "2027-01-18", "2027-02-15", "2027-05-31", "2027-06-19", "2027-07-04",
                                                                    "2027-09-06", "2027-10-11", "2027-11-11", "2027-11-25", "2027-12-25"])

    def test_three_years_maps_february_29_to_february_28(self) -> None:
        self.assertEqual(three_years(date(2028, 2, 29)), date(2031, 2, 28))
        self.assertEqual(three_years(date(2026, 11, 19)), date(2029, 11, 19))

    def test_period_starts_on_the_latest_notice(self) -> None:
        late = loan(consumers=[consumer("C1", "2026-11-19"), consumer("C2", "2026-11-24")])
        code, out, _ = run(late)
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "expiration-date", "error", "last day to cancel is Sat 2026-11-28"), out)

    def test_null_disclosed_date_is_an_error(self) -> None:
        code, out, _ = run(loan(disclosed_expiration_date=None))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "expiration-date", "error", "prints no cancel-by date; the last day to cancel is Mon 2026-11-23"), out)

    def test_disclosed_date_one_day_later_is_only_a_warning(self) -> None:
        code, out, _ = run(loan(disclosed_expiration_date="2026-11-24", disbursement_date="2026-11-25"))
        self.assertEqual(code, 0, out)
        self.assertTrue(has(out, "expiration-date", "warning", "later than needed"), out)

    def test_disclosed_date_one_day_earlier_is_an_error(self) -> None:
        code, out, _ = run(loan(disclosed_expiration_date="2026-11-22"))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "expiration-date", "error", "prints Sun 2026-11-22"), out)

    def test_disbursement_the_day_after_the_expiry_passes(self) -> None:
        code, out, _ = run(loan())
        self.assertEqual((code, count(out, "disbursement-timing")), (0, 0), out)

    def test_disbursement_on_the_expiry_is_an_error(self) -> None:
        code, out, _ = run(loan(disbursement_date="2026-11-23"))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "disbursement-timing", "error", "on or before the last day to cancel, Mon 2026-11-23"), out)

    def test_disbursement_is_judged_against_the_later_disclosed_date(self) -> None:
        code, out, _ = run(loan(disclosed_expiration_date="2026-11-24", disbursement_date="2026-11-24"))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "disbursement-timing", "error", "Tue 2026-11-24"), out)

    def test_disbursement_on_the_expiry_into_escrow_is_only_info(self) -> None:
        code, out, _ = run(loan(disbursement_date="2026-11-23", disbursed_to_escrow=True))
        self.assertEqual(code, 0, out)
        self.assertTrue(has(out, "disbursement-timing", "info", "went into escrow"), out)

    def test_disbursement_on_the_expiry_with_a_waiver_is_only_info(self) -> None:
        code, out, _ = run(loan(disbursement_date="2026-11-23", waiver_signed_by_all=True))
        self.assertEqual(code, 0, out)
        self.assertTrue(has(out, "disbursement-timing", "info", "bona fide emergency is not judged"), out)

    def test_no_disbursement_date_gets_no_disbursement_finding(self) -> None:
        _, out, _ = run(loan(disbursement_date=None))
        self.assertEqual(count(out, "disbursement-timing"), 0, out)

    def test_one_paper_copy_is_an_error(self) -> None:
        code, out, _ = run(loan(consumers=[consumer("C1"), consumer("C2", copies=1)]))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "notice-delivery", "error", "consumer C2 has copies=1 (paper); 2 required"), out)

    def test_one_electronic_copy_passes(self) -> None:
        code, out, _ = run(loan(consumers=[consumer("C1"), consumer("C2", copies=1, electronic=True)]))
        self.assertEqual((code, count(out, "notice-delivery")), (0, 0), out)

    def test_zero_electronic_copies_is_an_error(self) -> None:
        code, out, _ = run(loan(consumers=[consumer("C1", copies=0, electronic=True)]))
        self.assertTrue(has(out, "notice-delivery", "error", "(electronic); 1 required") and code == 1, out)

    def test_missing_notice_is_an_error_with_the_three_year_date(self) -> None:
        code, out, _ = run(loan(consumers=[consumer("C1"), consumer("C2", notice=None)], disbursement_date=None))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "notice-delivery", "error", "consumer C2 has no notice_delivered_date"), out)
        self.assertTrue(has(out, "notice-delivery", "info", "may last until 2029-11-19"), out)
        self.assertEqual(count(out, "expiration-date"), 0, out)

    def test_money_out_before_the_period_started_is_an_error(self) -> None:
        code, out, _ = run(loan(consumers=[consumer("C1", notice=None)]))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "disbursement-timing", "error", "the cancel period never started"), out)

    def test_missing_material_disclosures_is_an_error(self) -> None:
        code, out, _ = run(loan(material_disclosures_date=None, disbursement_date=None))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "notice-delivery", "error", "material_disclosures_date is missing"), out)

    def test_added_security_interest_ignores_the_disclosures(self) -> None:
        code, out, _ = run(loan(transaction_type="added_security_interest", consummation_date="2026-11-20", material_disclosures_date=None,
                                consumers=[consumer("C1", "2026-11-23"), consumer("C2", "2026-11-23")], disclosed_expiration_date="2026-11-27", disbursement_date="2026-11-28"))
        self.assertEqual((code, count(out, "notice-delivery")), (0, 0), out)
        self.assertTrue(has(out, "expiration-date", "info", "Fri 2026-11-27"), out)

    def test_purchase_of_a_principal_dwelling_is_exempt_and_skips_the_other_checks(self) -> None:
        code, out, _ = run(loan(transaction_type="purchase", disclosed_expiration_date=None, disbursement_date="2026-11-19"))
        self.assertEqual(code, 0, out)
        self.assertTrue(has(out, "exemption", "info", "exempt residential mortgage transaction"), out)
        self.assertEqual(out.count(NL), 2, out)

    def test_construction_loan_is_exempt(self) -> None:
        self.assertTrue(has(run(loan(transaction_type="construction"))[1], "exemption", "info", "construction of the principal dwelling"))

    def test_loan_not_on_a_principal_dwelling_is_not_rescindable(self) -> None:
        code, out, _ = run(loan(principal_dwelling=False, disclosed_expiration_date=None))
        self.assertEqual(code, 0, out)
        self.assertTrue(has(out, "exemption", "info", "not rescindable"), out)

    def test_home_equity_loan_is_checked(self) -> None:
        code, out, _ = run(loan(transaction_type="home_equity", disclosed_expiration_date=None))
        self.assertEqual(code, 1, out)
        self.assertEqual(count(out, "exemption"), 0, out)

    def test_same_creditor_refinance_with_no_new_advance_is_exempt(self) -> None:
        code, out, _ = run(loan(same_creditor=True, amounts=amounts("1000.00"), disclosed_expiration_date=None))
        self.assertEqual(code, 0, out)
        self.assertTrue(has(out, "exemption", "info", "no new advance"), out)

    def test_same_creditor_refinance_with_a_new_advance_warns_and_is_checked(self) -> None:
        code, out, _ = run(loan(same_creditor=True, amounts=amounts("400.00"), disclosed_expiration_date=None))
        self.assertEqual(code, 1, out)
        self.assertTrue(has(out, "exemption", "warning", "new advance $600.00"), out)
        self.assertTrue(has(out, "expiration-date", "error"), out)

    def test_same_creditor_costs_above_the_amount_are_exempt(self) -> None:
        self.assertTrue(has(run(loan(same_creditor=True, amounts=amounts("2000.00")))[1], "exemption", "info", "no new advance"))

    def test_same_creditor_without_amounts_exits_2(self) -> None:
        self.assert_exit2(loan(same_creditor=True), "loans[0].amounts: expected an object")

    def test_bad_amount_exits_2(self) -> None:
        bad = amounts()
        bad["unpaid_principal"] = "-5"
        self.assert_exit2(loan(same_creditor=True, amounts=bad), "amounts.unpaid_principal: expected a decimal string")

    def test_amount_with_three_decimals_exits_2(self) -> None:
        bad = amounts()
        bad["refinance_costs"] = "1.234"
        self.assert_exit2(loan(same_creditor=True, amounts=bad), "amounts.refinance_costs")

    def test_invalid_json_exits_2(self) -> None:
        self.assert_exit2("{not json", "not valid JSON")

    def test_nan_exits_2(self) -> None:
        self.assert_exit2('{"loans": NaN}', "not valid JSON")

    def test_very_deep_nesting_exits_2(self) -> None:
        self.assert_exit2("[" * 200000, "not valid JSON")

    def test_missing_consummation_date_exits_2(self) -> None:
        bad = loan()
        del bad["consummation_date"]
        self.assert_exit2(bad, "loans[0]: missing key 'consummation_date'")

    def test_start_date_in_2036_exits_2(self) -> None:
        self.assert_exit2(loan(consummation_date="2036-01-02"), "consummation_date: not a date written as YYYY-MM-DD from 2021-01-01 to 2035-12-31")

    def test_last_day_to_cancel_in_2036_exits_2(self) -> None:
        self.assert_exit2(start_on("2035-12-30"), "RS-1: the last day to cancel, Thu 2036-01-03, is outside 2021-01-01 to 2035-12-31")

    def test_date_not_written_as_iso_exits_2(self) -> None:
        self.assert_exit2(loan(consummation_date="20261119"), "consummation_date: not a date")

    def test_impossible_date_exits_2(self) -> None:
        self.assert_exit2(loan(disbursement_date="2026-02-30"), "disbursement_date: not a date")

    def test_unknown_transaction_type_exits_2(self) -> None:
        self.assert_exit2(loan(transaction_type="swap"), "transaction_type: expected one of")

    def test_refinance_without_same_creditor_exits_2(self) -> None:
        bad = loan()
        del bad["same_creditor"]
        self.assert_exit2(bad, "loans[0]: missing key 'same_creditor'")

    def test_loan_id_with_a_space_exits_2(self) -> None:
        self.assert_exit2(loan(loan_id="RS 1"), "loan_id: expected a short word")

    def test_copies_that_is_true_exits_2(self) -> None:
        self.assert_exit2(loan(consumers=[consumer(copies=True)]), "copies: expected a whole number")

    def test_flag_that_is_not_true_or_false_exits_2(self) -> None:
        self.assert_exit2(loan(disbursed_to_escrow="no"), "disbursed_to_escrow: expected true or false")

    def test_empty_consumers_list_exits_2(self) -> None:
        self.assert_exit2(loan(consumers=[]), "consumers: expected a list with at least one consumer")

    def test_empty_loans_list_exits_2(self) -> None:
        self.assert_exit2('{"loans": []}', "at least one loan")

    def test_empty_file_exits_2(self) -> None:
        self.assert_exit2("  ", "the file is empty")

    def test_invalid_utf8_exits_2(self) -> None:
        self.assert_exit2(b"{" + bytes([255]) + b"}", "not valid UTF-8")

    def test_unreadable_file_exits_2(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        code = main(["no-such-file.json"], out, err)
        self.assertEqual((code, out.getvalue(), err.getvalue()), (2, "", "error: no-such-file.json: cannot read the file" + NL))

    def test_usage_errors_exit_2_with_one_stderr_line(self) -> None:
        for argv in ([], ["--json"], ["--nope", "a.json"], ["--json", "--json", "a.json"]):
            out, err = io.StringIO(), io.StringIO()
            code = main(argv, out, err, lambda path: b"")
            self.assertEqual((code, out.getvalue(), err.getvalue()), (2, "", "error: expected [--json] FILE..." + NL), argv)

    def test_json_output_has_summary_and_findings(self) -> None:
        code, out, _ = run(loan(disclosed_expiration_date=None), "--json")
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(sorted(data), ["findings", "summary"])
        self.assertEqual(data["summary"], "files: 1, loans: 1, errors: 1, warnings: 0")
        self.assertEqual(sorted(data["findings"][0]), ["check", "file", "loan_id", "message", "severity"])

    def test_two_files_are_both_counted_and_a_bad_second_file_exits_2(self) -> None:
        good = json.dumps({"loans": [loan(), loan(loan_id="RS-2")]}).encode("utf-8")
        files: Dict[str, bytes] = {"a.json": good, "b.json": good, "c.json": b"[]"}
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(main(["a.json", "b.json"], out, err, lambda path: files[path]), 0)
        self.assertEqual(out.getvalue().strip().split(NL)[-1], "files: 2, loans: 4, errors: 0, warnings: 0")
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(main(["a.json", "c.json"], out, err, lambda path: files[path]), 2)
        self.assertEqual((out.getvalue(), err.getvalue()), ("", "error: c.json: the file: expected an object" + NL))


if __name__ == "__main__":
    unittest.main()
