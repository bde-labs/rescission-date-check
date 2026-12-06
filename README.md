# rescission-date-check

Compute the real last day to cancel on a made-up refinance or home-equity closing timeline and flag every break of the Regulation Z three-day rescission rule.

[![Checks](https://github.com/bde-labs/rescission-date-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/rescission-date-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/rescission-date-check rescission-date-check timeline.json

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/rescission-date-check
rescission-date-check timeline.json

# Or clone the repository and run the module on the bundled synthetic samples
git clone https://github.com/bde-labs/rescission-date-check.git && cd rescission-date-check
python3 -B -m rescission_date_check samples/memorial-day.json
python3 -B -m rescission_date_check samples/valid-refi.json
bash check
```

Output of `python3 -B -m rescission_date_check samples/memorial-day.json` (exit code 1):

```text
samples/memorial-day.json:RS-1002 expiration-date error: the notice prints Tue 2026-05-26 but the last day to cancel is Wed 2026-05-27
samples/memorial-day.json:RS-1002 disbursement-timing error: money went out on 2026-05-27, on or before the last day to cancel, Wed 2026-05-27
files: 1, loans: 1, errors: 2, warnings: 0
```

An offline checker for made-up refinance and home-equity closing timelines. A timeline is a JSON file that says when each loan closed, when each owner received the "right to cancel" notice and the key loan disclosures, what cancel-by date the notice printed, and when the money went out. The checker works out the real last day to cancel and lists each place the timeline breaks the federal three-day cancel rule (Truth in Lending, Regulation Z, 12 CFR 1026.23), with the loan ID and a plain reason. It only reads the files you name: no network, nothing is written or fixed. No holiday library is used; holidays are computed from rules in the code.

**This is an engineering demo on made-up data. It is not legal advice and not a compliance review. A clean run does not mean a closing complies.** State law, investor overlays, open-end (1026.15) rescission and the "reasonably satisfied" waiting time are not checked. Delivery dates are inputs: no mailbox presumption is applied. Every loan, person and date in the samples is invented.

## Run

```
python3 -B -m rescission_date_check [--json] FILE...
bash check
```

Each file is JSON: `{"loans": [ ... ]}`. Output is one line per finding, `<file>:<loan_id> <check-id> <severity>: <message>`, then a summary line. Exit 1 if any finding is an `error`, 0 otherwise, and 2 (nothing on stdout) for an unreadable, empty, oversized or invalid file, a usage error, any date outside 2021-01-01 to 2035-12-31, or a computed last day outside that range.

## The calendar

For this rule a "specific business day" (12 CFR 1026.2(a)(6)) is every calendar day except Sundays and the legal public holidays of 5 U.S.C. 6103(a), on their **actual** dates: Jan 1, the third Monday of January, the third Monday of February, the last Monday of May, Jun 19, Jul 4, the first Monday of September, the second Monday of October, Nov 11, the fourth Thursday of November and Dec 25. **Saturdays count.** When a holiday falls on a weekend, the weekday on which offices close instead is **still a business day** (comment 2(a)(6)-2); many general-purpose holiday calendars get this wrong by default. Inauguration Day is not a holiday here. Juneteenth counts only when the period starts on or after 2021-06-18 (CFPB interpretive rule, 86 FR 44267). The period starts on the latest of the consummation date, the material disclosures date and every consumer's notice date, and ends at midnight of the third business day after that day. The latest date across all consumers is used because one owner's rescission binds all.

## Checks

- `exemption` (1026.23(f)): a loan not on the principal dwelling is not rescindable; a purchase or construction loan on the principal dwelling is exempt; a same-creditor refinance is exempt when the new advance (new amount financed minus unpaid principal, earned unpaid finance charge and refinance costs) is zero or less, and otherwise rescindable to the extent of the new advance (a warning). Exempt loans skip the other checks.
- `expiration-date` (1026.23(a)(3), (b)(1)(v)): a blank or too-early printed cancel-by date is an `error`; a later one is a `warning`, because a longer period is allowed.
- `notice-delivery` (1026.23(b)(1)): each consumer needs a notice date and two paper copies (one electronic copy); missing material disclosures are an `error`. With any of these, an `info` line gives the outer date, three years after consummation (an earlier transfer or sale of the property ends the right sooner).
- `disbursement-timing` (1026.23(c), (e)): money must not go out on or before the later of the computed and the printed last day, or before the period has started, unless it went into escrow or every owner signed a waiver (an `info`; the bona fide emergency is not judged).

Not covered: HELOC rescission (1026.15), TRID waiting periods, finance-charge tolerances, form wording, state rules, writing or fixing notices.

Sources: 12 CFR 1026.23, 12 CFR 1026.2(a)(6) and the official interpretations, 5 U.S.C. 6103 and 86 FR 44267.


## Contributing

Bug reports and rule corrections are welcome. Open an issue at https://github.com/bde-labs/rescission-date-check/issues, or start a
thread at https://github.com/bde-labs/rescission-date-check/discussions. Run `bash check` before you send a change; it must exit 0.
