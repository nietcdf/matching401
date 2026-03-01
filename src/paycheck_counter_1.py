from __future__ import annotations

import argparse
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


def count_future_biweekly_paychecks(last_known_paycheck: date) -> int:
    """Count future biweekly paychecks after the last known paycheck through year end."""
    return len(list_future_biweekly_paychecks(last_known_paycheck))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Count future biweekly paychecks after a last known paycheck date "
            "through the end of that year."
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
        help="Also print each future paycheck date.",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    last_known_paycheck = args.last_known_paycheck
    paydays = list_future_biweekly_paychecks(last_known_paycheck)
    end_of_year = date(last_known_paycheck.year, 12, 31)

    print(
        f"Future paychecks after {last_known_paycheck} through {end_of_year}: {len(paydays)}"
    )

    if args.show_dates:
        if paydays:
            for index, payday in enumerate(paydays):
                print(f"{index+1:<3} {payday.strftime(DATE_FMT)}")
        else:
            print("No future paychecks remain in this year.")


if __name__ == "__main__":
    main()