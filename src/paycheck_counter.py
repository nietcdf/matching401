from __future__ import annotations

from datetime import date, datetime, timedelta
import argparse


def parse_date(value: str) -> date:
    """Parse a date in YYYY-MM-DD format."""
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Invalid date '{value}'. Use YYYY-MM-DD."
        ) from exc


def count_biweekly_paychecks_between(start_date: date, paycheck_anchor: date) -> int:
    """
    Count the number of biweekly paychecks from start_date through Dec 31
    of the same year, inclusive.

    Args:
        start_date: The date from which to start counting.
        paycheck_anchor: A known paycheck date on the biweekly schedule.

    Returns:
        Number of paychecks occurring on or after start_date and on or before Dec 31.
    """
    end_of_year = date(start_date.year, 12, 31)

    if paycheck_anchor.year > start_date.year:
        raise ValueError("paycheck_anchor must not be after the target year starts.")

    # Find the first paycheck on or after start_date.
    days_diff = (start_date - paycheck_anchor).days

    if days_diff <= 0:
        first_paycheck = paycheck_anchor
    else:
        remainder = days_diff % 14
        days_to_add = 0 if remainder == 0 else 14 - remainder
        first_paycheck = start_date + timedelta(days=days_to_add)

    if first_paycheck > end_of_year:
        return 0

    # Count paychecks every 14 days until end_of_year.
    count = 0
    current = first_paycheck
    while current <= end_of_year:
        count += 1
        current += timedelta(days=14)

    return count


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Count biweekly paychecks between a given date and the end of the year."
    )
    parser.add_argument(
        "start_date",
        type=parse_date,
        help="Date from which to start counting paychecks (YYYY-MM-DD).",
    )
    parser.add_argument(
        "paycheck_anchor",
        type=parse_date,
        help="A known paycheck date in the same biweekly cycle (YYYY-MM-DD).",
    )

    args = parser.parse_args()

    result = count_biweekly_paychecks_between(args.start_date, args.paycheck_anchor)
    print(result)


if __name__ == "__main__":
    main()