from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date, datetime, timedelta


DATE_FMT = "%Y-%m-%d"


def parse_date(value: str) -> date:
    """Parse a date in YYYY-MM-DD format."""
    try:
        return datetime.strptime(value.strip(), DATE_FMT).date()
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Invalid date '{value}'. Expected format: YYYY-MM-DD"
        ) from exc


def list_future_biweekly_paychecks(last_known_paycheck: date) -> list[date]:
    """
    Return all biweekly paycheck dates after the last known paycheck
    through Dec 31 of the same year.

    The last known paycheck date is not included.
    """
    end_of_year = date(last_known_paycheck.year, 12, 31)
    next_paycheck = last_known_paycheck + timedelta(days=14)

    paydays: list[date] = []
    current = next_paycheck
    while current <= end_of_year:
        paydays.append(current)
        current += timedelta(days=14)

    return paydays


def list_employer_contribution_paychecks(last_known_paycheck: date) -> list[date]:
    """
    Return the paycheck dates that receive employer contributions.

    Rule:
    - Contributions apply only to the first 2 paychecks in each month.
    """
    paydays = list_future_biweekly_paychecks(last_known_paycheck)

    paydays_by_month: dict[tuple[int, int], list[date]] = defaultdict(list)
    for payday in paydays:
        paydays_by_month[(payday.year, payday.month)].append(payday)

    contribution_paydays: list[date] = []

    for year_month in sorted(paydays_by_month):
        monthly_paydays = sorted(paydays_by_month[year_month])
        contribution_paydays.extend(monthly_paydays[:2])

    return contribution_paydays


def count_employer_contributions(last_known_paycheck: date) -> int:
    """Count future employer contributions through year-end."""
    return len(list_employer_contribution_paychecks(last_known_paycheck))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Count future employer contributions through the end of the year, "
            "assuming biweekly paychecks and contributions only on the first "
            "2 paychecks of each month."
        )
    )
    parser.add_argument(
        "last_known_paycheck",
        type=parse_date,
        help="Last known paycheck date (YYYY-MM-DD). This date is not included.",
    )
    parser.add_argument(
        "--show-dates",
        action="store_true",
        help="Also print the paycheck dates that receive employer contributions.",
    )
    parser.add_argument(
        "--show-all-paychecks",
        action="store_true",
        help="Also print all future paycheck dates through year-end.",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    last_known_paycheck = args.last_known_paycheck
    end_of_year = date(last_known_paycheck.year, 12, 31)

    all_paydays = list_future_biweekly_paychecks(last_known_paycheck)
    contribution_paydays = list_employer_contribution_paychecks(last_known_paycheck)

    print(
        f"Future paychecks after {last_known_paycheck} through {end_of_year}: {len(all_paydays)}"
    )
    print(
        f"Employer contributions through {end_of_year}: {len(contribution_paydays)}"
    )

    if args.show-all-paychecks:
        print("\nAll future paychecks:")
        if all_paydays:
            for index, payday in enumerate(all_paydays):
                print(f"{index + 1:<3} {payday.strftime(DATE_FMT)}")
        else:
            print("No future paychecks remain in this year.")

    if args.show_dates:
        print("\nPaychecks with employer contributions:")
        if contribution_paydays:
            for index, payday in enumerate(contribution_paydays):
                print(f"{index + 1:<3} {payday.strftime(DATE_FMT)}")
        else:
            print("No employer contributions remain in this year.")


if __name__ == "__main__":
    main()
