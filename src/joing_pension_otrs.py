from __future__ import annotations

import argparse
from dataclasses import dataclass


MONTHS_PER_YEAR = 12


@dataclass
class PensionInputs:
    member_only_monthly: float
    joint_monthly: float
    survivor_percent: float
    member_years: float
    spouse_years: float
    annual_discount_rate: float = 0.0
    annual_cola_rate: float = 0.0


@dataclass
class PensionResult:
    total_nominal_member_only: float
    total_nominal_joint: float
    pv_member_only: float
    pv_joint: float
    survivor_monthly_after_death: float
    survivor_years_after_member_death: float
    recommendation_nominal: str
    recommendation_pv: str


def monthly_discount_rate(annual_rate: float) -> float:
    return (1.0 + annual_rate) ** (1.0 / 12.0) - 1.0


def monthly_growth_rate(annual_rate: float) -> float:
    return (1.0 + annual_rate) ** (1.0 / 12.0) - 1.0


def present_value_of_growing_annuity(
    monthly_payment: float,
    number_of_months: int,
    annual_discount_rate: float,
    annual_growth_rate: float = 0.0,
    defer_months: int = 0,
) -> float:
    """
    Present value of monthly payments that may grow monthly and may be deferred.

    PV = sum_{t=1..N} payment_t / (1+r)^(defer_months + t)
    where payment_t grows at growth rate g.
    """
    if number_of_months <= 0 or monthly_payment <= 0:
        return 0.0

    r = monthly_discount_rate(annual_discount_rate)
    g = monthly_growth_rate(annual_growth_rate)

    pv = 0.0
    payment = monthly_payment

    for month_index in range(1, number_of_months + 1):
        total_month_index = defer_months + month_index
        pv += payment / ((1.0 + r) ** total_month_index)
        payment *= (1.0 + g)

    return pv


def nominal_value_of_growing_annuity(
    monthly_payment: float,
    number_of_months: int,
    annual_growth_rate: float = 0.0,
) -> float:
    """Nominal sum of all future monthly payments."""
    if number_of_months <= 0 or monthly_payment <= 0:
        return 0.0

    g = monthly_growth_rate(annual_growth_rate)

    total = 0.0
    payment = monthly_payment
    for _ in range(number_of_months):
        total += payment
        payment *= (1.0 + g)

    return total


def calculate_pension_options(inputs: PensionInputs) -> PensionResult:
    member_months = max(0, round(inputs.member_years * MONTHS_PER_YEAR))
    spouse_months = max(0, round(inputs.spouse_years * MONTHS_PER_YEAR))
    survivor_months = max(0, spouse_months - member_months)

    survivor_monthly_after_death = inputs.joint_monthly * inputs.survivor_percent

    total_nominal_member_only = nominal_value_of_growing_annuity(
        monthly_payment=inputs.member_only_monthly,
        number_of_months=member_months,
        annual_growth_rate=inputs.annual_cola_rate,
    )

    total_nominal_joint_member_phase = nominal_value_of_growing_annuity(
        monthly_payment=inputs.joint_monthly,
        number_of_months=member_months,
        annual_growth_rate=inputs.annual_cola_rate,
    )

    if member_months > 0:
        survivor_start_payment = inputs.joint_monthly * (
            (1.0 + monthly_growth_rate(inputs.annual_cola_rate)) ** member_months
        ) * inputs.survivor_percent
    else:
        survivor_start_payment = survivor_monthly_after_death

    total_nominal_joint_survivor_phase = nominal_value_of_growing_annuity(
        monthly_payment=survivor_start_payment,
        number_of_months=survivor_months,
        annual_growth_rate=inputs.annual_cola_rate,
    )

    total_nominal_joint = (
        total_nominal_joint_member_phase + total_nominal_joint_survivor_phase
    )

    pv_member_only = present_value_of_growing_annuity(
        monthly_payment=inputs.member_only_monthly,
        number_of_months=member_months,
        annual_discount_rate=inputs.annual_discount_rate,
        annual_growth_rate=inputs.annual_cola_rate,
    )

    pv_joint_member_phase = present_value_of_growing_annuity(
        monthly_payment=inputs.joint_monthly,
        number_of_months=member_months,
        annual_discount_rate=inputs.annual_discount_rate,
        annual_growth_rate=inputs.annual_cola_rate,
    )

    pv_joint_survivor_phase = present_value_of_growing_annuity(
        monthly_payment=survivor_start_payment,
        number_of_months=survivor_months,
        annual_discount_rate=inputs.annual_discount_rate,
        annual_growth_rate=inputs.annual_cola_rate,
        defer_months=member_months,
    )

    pv_joint = pv_joint_member_phase + pv_joint_survivor_phase

    if total_nominal_member_only > total_nominal_joint:
        recommendation_nominal = "Member-only"
    elif total_nominal_joint > total_nominal_member_only:
        recommendation_nominal = "Joint-and-survivor"
    else:
        recommendation_nominal = "Tie"

    if pv_member_only > pv_joint:
        recommendation_pv = "Member-only"
    elif pv_joint > pv_member_only:
        recommendation_pv = "Joint-and-survivor"
    else:
        recommendation_pv = "Tie"

    return PensionResult(
        total_nominal_member_only=total_nominal_member_only,
        total_nominal_joint=total_nominal_joint,
        pv_member_only=pv_member_only,
        pv_joint=pv_joint,
        survivor_monthly_after_death=survivor_monthly_after_death,
        survivor_years_after_member_death=max(0.0, inputs.spouse_years - inputs.member_years),
        recommendation_nominal=recommendation_nominal,
        recommendation_pv=recommendation_pv,
    )


def positive_float(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"Invalid numeric value: {value}") from exc

    if parsed < 0:
        raise argparse.ArgumentTypeError("Value must be >= 0.")
    return parsed


def percent_0_to_1(value: str) -> float:
    parsed = positive_float(value)
    if parsed > 1:
        raise argparse.ArgumentTypeError("Percent must be between 0 and 1, e.g. 0.5 or 1.0.")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Compare member-only vs joint-and-survivor pension options."
    )
    parser.add_argument("--n", required=True, type=positive_float,
                        help="Member-only monthly pension amount.")
    parser.add_argument("--m", required=True, type=positive_float,
                        help="Joint-and-survivor monthly pension amount while member is alive.")
    parser.add_argument("--survivor-percent", required=True, type=percent_0_to_1,
                        help="Survivor continuation percentage as decimal, e.g. 0.5, 0.75, 1.0.")
    parser.add_argument("--member-years", required=True, type=positive_float,
                        help="Expected years member receives the pension.")
    parser.add_argument("--spouse-years", required=True, type=positive_float,
                        help="Expected years spouse is alive from now.")
    parser.add_argument("--discount-rate", default=0.0, type=positive_float,
                        help="Annual discount rate as decimal, e.g. 0.03 for 3%%.")
    parser.add_argument("--cola-rate", default=0.0, type=positive_float,
                        help="Annual COLA / inflation growth rate as decimal, e.g. 0.02 for 2%%.")
    return parser


def format_currency(value: float) -> str:
    return f"${value:,.2f}"


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    inputs = PensionInputs(
        member_only_monthly=args.n,
        joint_monthly=args.m,
        survivor_percent=args.survivor_percent,
        member_years=args.member_years,
        spouse_years=args.spouse_years,
        annual_discount_rate=args.discount_rate,
        annual_cola_rate=args.cola_rate,
    )

    result = calculate_pension_options(inputs)

    print("PENSION OPTION COMPARISON")
    print("-" * 32)
    print(f"Member-only monthly amount (n):      {format_currency(inputs.member_only_monthly)}")
    print(f"Joint monthly amount (m):            {format_currency(inputs.joint_monthly)}")
    print(f"Survivor percentage:                 {inputs.survivor_percent:.0%}")
    print(f"Survivor monthly after death:        {format_currency(result.survivor_monthly_after_death)}")
    print(f"Member expected years:               {inputs.member_years:.2f}")
    print(f"Spouse expected years:               {inputs.spouse_years:.2f}")
    print(f"Survivor years after member death:   {result.survivor_years_after_member_death:.2f}")
    print(f"Discount rate:                       {inputs.annual_discount_rate:.2%}")
    print(f"COLA / growth rate:                  {inputs.annual_cola_rate:.2%}")
    print()

    print("RESULTS")
    print("-" * 32)
    print(f"Nominal value - Member-only:         {format_currency(result.total_nominal_member_only)}")
    print(f"Nominal value - Joint-survivor:      {format_currency(result.total_nominal_joint)}")
    print(f"Present value - Member-only:         {format_currency(result.pv_member_only)}")
    print(f"Present value - Joint-survivor:      {format_currency(result.pv_joint)}")
    print()
    print(f"Better by nominal total:             {result.recommendation_nominal}")
    print(f"Better by present value:             {result.recommendation_pv}")


if __name__ == "__main__":
    main()