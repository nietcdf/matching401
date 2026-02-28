#!/usr/bin/env python3
"""
k401_target.py

Calculate a 401(k) employee contribution / deferral rate that:
1) Targets a desired year-end taxable income
2) Captures the full employer match when possible
3) Accounts for a raise during the year
4) Supports mid-year planning with contributions already made
5) Can target either:
   - an explicit taxable income, or
   - the top of a named federal tax bracket read from JSON

Expected JSON path:
    resources/federal_brackets.json
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


DEFAULT_BRACKETS_PATH = Path("resources") / "federal_brackets.json"


@dataclass
class MatchFormula:
    match_rate: float
    max_matched_employee_rate: float

    def max_employer_match_dollars(self, eligible_wages: float) -> float:
        return eligible_wages * self.max_matched_employee_rate * self.match_rate

    def min_employee_contribution_for_full_match(self, eligible_wages: float) -> float:
        return eligible_wages * self.max_matched_employee_rate


@dataclass
class TaxTargetInputs:
    current_annual_salary: float
    raise_percent: float
    fraction_of_year_before_raise: float

    target_taxable_income: float
    deductions: float
    other_income: float = 0.0
    other_above_line_deductions: float = 0.0

    employee_irs_limit: float = 24500.0
    catch_up_limit: float = 0.0

    paychecks_per_year: int = 26
    paychecks_remaining: Optional[int] = None
    employee_contributed_so_far: float = 0.0

    match_formula: Optional[MatchFormula] = None
    true_up_available: bool = False

    target_bracket_rate: Optional[float] = None
    filing_status: Optional[str] = None
    tax_year: Optional[int] = None
    bracket_buffer: float = 0.0
    bracket_top: Optional[float] = None


def expected_annual_wages(current_salary: float, raise_percent: float, fraction_before_raise: float) -> float:
    """
    W = S * [ f + (1 - f) * (1 + m) ]
      = S * [ 1 + (1 - f) * m ]
    """
    f = fraction_before_raise
    m = raise_percent
    return current_salary * (f + (1.0 - f) * (1.0 + m))


def target_agi(target_taxable_income: float, deductions: float) -> float:
    return target_taxable_income + deductions


def employee_contribution_needed(
    annual_wages: float,
    other_income: float,
    other_above_line_deductions: float,
    agi_target: float,
) -> float:
    """
    Approximation:
      AGI ≈ (W - C401k) + O - A

    Solve for C401k:
      C401k_needed = W + O - A - AGI_target
    """
    return annual_wages + other_income - other_above_line_deductions - agi_target


def remaining_wages_estimate(
    annual_wages: float,
    paychecks_per_year: int,
    paychecks_remaining: Optional[int],
) -> float:
    if paychecks_remaining is None:
        return annual_wages
    return annual_wages * (paychecks_remaining / paychecks_per_year)


def remaining_limit(employee_irs_limit: float, catch_up_limit: float, contributed_so_far: float) -> float:
    total_limit = employee_irs_limit + catch_up_limit
    return max(0.0, total_limit - contributed_so_far)


def annual_deferral_rate(employee_contribution: float, annual_wages: float) -> float:
    if annual_wages <= 0:
        return 0.0
    return employee_contribution / annual_wages


def current_deferral_rate(employee_contribution_remaining: float, remaining_wages: float) -> float:
    if remaining_wages <= 0:
        return 0.0
    return employee_contribution_remaining / remaining_wages


def per_paycheck_contribution(employee_contribution_remaining: float, paychecks_remaining: int) -> float:
    if paychecks_remaining <= 0:
        return 0.0
    return employee_contribution_remaining / paychecks_remaining


def normalize_rate(rate: float) -> float:
    """
    Allows user to pass 22 or 0.22.
    """
    if rate > 1.0:
        return rate / 100.0
    return rate


def load_federal_brackets(json_path: Path) -> dict:
    if not json_path.exists():
        raise FileNotFoundError(
            f"Federal brackets JSON file not found: {json_path}"
        )

    with json_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict):
        raise ValueError("Federal brackets JSON root must be an object.")

    return data


def resolve_top_bracket_taxable_income(
    json_path: Path,
    tax_year: int,
    filing_status: str,
    bracket_rate: float,
) -> float:
    bracket_rate = normalize_rate(bracket_rate)
    filing_status = filing_status.lower()

    data = load_federal_brackets(json_path)

    year_key = str(tax_year)
    if year_key not in data:
        raise ValueError(
            f"No bracket table loaded for tax_year={tax_year} in {json_path}"
        )

    year_data = data[year_key]
    if filing_status not in year_data:
        raise ValueError(
            f"No filing status '{filing_status}' for tax_year={tax_year} in {json_path}"
        )

    rows = year_data[filing_status]
    if not isinstance(rows, list) or not rows:
        raise ValueError(
            f"Bracket table for tax_year={tax_year}, filing_status={filing_status} is empty or invalid."
        )

    parsed_rows: list[tuple[float, float]] = []
    for row in rows:
        if not isinstance(row, list) or len(row) != 2:
            raise ValueError(
                f"Invalid bracket row {row!r}. Each row must be [rate, top_taxable_income]."
            )
        rate, top = row
        parsed_rows.append((float(rate), float(top)))

    for rate, top in parsed_rows:
        if abs(rate - bracket_rate) < 1e-9:
            return top

    valid_rates = ", ".join(str(rate) for rate, _ in parsed_rows)
    raise ValueError(
        f"Bracket rate {bracket_rate} not found for tax_year={tax_year}, "
        f"filing_status={filing_status}. Available rates: {valid_rates}"
    )


def calculate_plan(inputs: TaxTargetInputs) -> dict:
    annual_wages = expected_annual_wages(
        inputs.current_annual_salary,
        inputs.raise_percent,
        inputs.fraction_of_year_before_raise,
    )

    agi_goal = target_agi(inputs.target_taxable_income, inputs.deductions)

    needed_for_tax_target = employee_contribution_needed(
        annual_wages=annual_wages,
        other_income=inputs.other_income,
        other_above_line_deductions=inputs.other_above_line_deductions,
        agi_target=agi_goal,
    )
    needed_for_tax_target = max(0.0, needed_for_tax_target)

    min_for_full_match = 0.0
    max_employer_match = 0.0
    match_cap_rate = 0.0

    if inputs.match_formula is not None:
        min_for_full_match = inputs.match_formula.min_employee_contribution_for_full_match(annual_wages)
        max_employer_match = inputs.match_formula.max_employer_match_dollars(annual_wages)
        match_cap_rate = inputs.match_formula.max_matched_employee_rate

    recommended_annual_employee_contribution = max(needed_for_tax_target, min_for_full_match)

    limit_left = remaining_limit(
        employee_irs_limit=inputs.employee_irs_limit,
        catch_up_limit=inputs.catch_up_limit,
        contributed_so_far=inputs.employee_contributed_so_far,
    )

    recommended_remaining_employee_contribution = min(
        recommended_annual_employee_contribution - inputs.employee_contributed_so_far,
        limit_left,
    )
    recommended_remaining_employee_contribution = max(0.0, recommended_remaining_employee_contribution)

    paychecks_remaining = inputs.paychecks_remaining or inputs.paychecks_per_year
    remaining_wages = remaining_wages_estimate(
        annual_wages=annual_wages,
        paychecks_per_year=inputs.paychecks_per_year,
        paychecks_remaining=paychecks_remaining,
    )

    recommended_current_rate = current_deferral_rate(
        recommended_remaining_employee_contribution,
        remaining_wages,
    )

    annual_rate_equivalent = annual_deferral_rate(
        inputs.employee_contributed_so_far + recommended_remaining_employee_contribution,
        annual_wages,
    )

    recommended_per_paycheck = per_paycheck_contribution(
        recommended_remaining_employee_contribution,
        paychecks_remaining,
    )

    evenly_spread_rate_to_hit_limit = current_deferral_rate(limit_left, remaining_wages)
    might_hit_limit_early = recommended_current_rate > evenly_spread_rate_to_hit_limit if remaining_wages > 0 else False

    warning_lines = []
    if inputs.match_formula is not None and recommended_current_rate < match_cap_rate:
        warning_lines.append(
            "Recommended current deferral rate is below the plan's match-cap rate, "
            "so you may not receive the full employer match on each paycheck."
        )

    if not inputs.true_up_available and might_hit_limit_early:
        warning_lines.append(
            "Without a true-up, this rate could cause you to hit the IRS limit before year-end "
            "and miss some employer match on later paychecks."
        )

    if recommended_remaining_employee_contribution >= limit_left and limit_left > 0:
        warning_lines.append(
            "Your target requires using all remaining IRS contribution room."
        )

    return {
        "annual_wages_estimate": annual_wages,
        "target_bracket_rate": inputs.target_bracket_rate,
        "filing_status": inputs.filing_status,
        "tax_year": inputs.tax_year,
        "bracket_top": inputs.bracket_top,
        "bracket_buffer": inputs.bracket_buffer,
        "target_taxable_income": inputs.target_taxable_income,
        "agi_target": agi_goal,
        "needed_for_tax_target": needed_for_tax_target,
        "min_employee_contribution_for_full_match": min_for_full_match,
        "max_employer_match_dollars": max_employer_match,
        "recommended_remaining_employee_contribution": recommended_remaining_employee_contribution,
        "recommended_current_deferral_rate": recommended_current_rate,
        "recommended_current_deferral_rate_percent": recommended_current_rate * 100.0,
        "annual_deferral_rate_equivalent": annual_rate_equivalent,
        "annual_deferral_rate_equivalent_percent": annual_rate_equivalent * 100.0,
        "recommended_per_paycheck_contribution": recommended_per_paycheck,
        "remaining_irs_room": limit_left,
        "remaining_wages_estimate": remaining_wages,
        "evenly_spread_rate_to_hit_limit_percent": evenly_spread_rate_to_hit_limit * 100.0,
        "warning_lines": warning_lines,
    }


def print_report(results: dict) -> None:
    print("\n401(k) Taxable-Income Targeting Report")
    print("-" * 55)

    if results["target_bracket_rate"] is not None:
        print(
            f"Target: top of bracket                  {results['target_bracket_rate']*100:.0f}% "
            f"({results['filing_status']}, {results['tax_year']})"
        )
        print(f"Bracket top:                            ${results['bracket_top']:,.2f}")
        print(f"Bracket buffer:                         ${results['bracket_buffer']:,.2f}")
        print(f"Effective target taxable income:        ${results['target_taxable_income']:,.2f}")
    else:
        print(f"Target taxable income:                  ${results['target_taxable_income']:,.2f}")

    print(f"Estimated annual wages:                 ${results['annual_wages_estimate']:,.2f}")
    print(f"Target AGI:                             ${results['agi_target']:,.2f}")
    print(f"Needed for tax target:                  ${results['needed_for_tax_target']:,.2f}")
    print(f"Min for full employer match:            ${results['min_employee_contribution_for_full_match']:,.2f}")
    print(f"Max employer match dollars:             ${results['max_employer_match_dollars']:,.2f}")
    print(f"Remaining IRS room:                     ${results['remaining_irs_room']:,.2f}")
    print(f"Remaining wages estimate:               ${results['remaining_wages_estimate']:,.2f}")
    print(f"Recommended remaining contribution:     ${results['recommended_remaining_employee_contribution']:,.2f}")
    print(f"Recommended per-paycheck contribution:  ${results['recommended_per_paycheck_contribution']:,.2f}")
    print(f"Recommended current deferral rate:      {results['recommended_current_deferral_rate_percent']:.2f}%")
    print(f"Annual-equivalent deferral rate:        {results['annual_deferral_rate_equivalent_percent']:.2f}%")
    print(f"Evenly spread rate to hit IRS limit:    {results['evenly_spread_rate_to_hit_limit_percent']:.2f}%")

    if results["warning_lines"]:
        print("\nWarnings")
        print("-" * 55)
        for line in results["warning_lines"]:
            print(f"- {line}")



def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Target a year-end taxable income using pre-tax 401(k) contributions while considering employer match."
    )

    parser.add_argument("--salary", type=float, required=True, help="Current annual salary.")
    parser.add_argument("--raise-percent", type=float, default=0.0, help="Raise as decimal, e.g. 0.04 for 4%%.")
    parser.add_argument("--raise-fraction", type=float, default=1.0, help="Fraction of year before raise occurs, e.g. 0.5.")

    parser.add_argument("--target-taxable", type=float, default=None, help="Desired taxable income target.")
    parser.add_argument("--top-bracket-rate", type=float, default=None, help="Target the top of a federal bracket. Accepts 22 or 0.22.")
    parser.add_argument("--filing-status", type=str, choices=["single", "mfj", "mfs", "hoh"], default=None)
    parser.add_argument("--tax-year", type=int, default=None)

    parser.add_argument( "--brackets-json", type=Path, default=DEFAULT_BRACKETS_PATH,
        help="Path to the federal bracket JSON file. Default: resources/federal_brackets.json",
    )

    parser.add_argument("--deductions", type=float, required=True, help="Standard or itemized deductions.")
    parser.add_argument("--other-income", type=float, default=0.0, help="Other income included in AGI.")
    parser.add_argument( "--other-above-line-deductions", type=float, default=0.0,
        help="Other above-the-line deductions excluding employee 401(k).",
    )

    parser.add_argument("--employee-limit", type=float, required=True, help="IRS employee deferral limit.")
    parser.add_argument("--catch-up-limit", type=float, default=0.0, help="Catch-up limit if applicable.")

    parser.add_argument("--paychecks-per-year", type=int, default=26, help="Total paychecks per year.")
    parser.add_argument("--paychecks-remaining", type=int, default=None, help="Remaining paychecks in the year.")
    parser.add_argument("--contributed-so-far", type=float, default=0.0, help="Employee 401(k) contributions already made this year.")

    parser.add_argument("--match-rate", type=float, default=None, help="Employer match rate as decimal, e.g. 0.5.")
    parser.add_argument("--match-cap", type=float, default=None, help="Max employee contribution rate eligible for match, e.g. 0.06.")

    parser.add_argument("--true-up", action="store_true", help="Set if the plan provides a true-up match.")

    parser.add_argument( "--bracket-buffer", type=float, default=0.0, help="Dollar buffer below the top of the selected bracket. Used only with --top-bracket-rate.",)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    using_explicit_target = args.target_taxable is not None
    using_bracket_target = args.top_bracket_rate is not None

    if using_explicit_target == using_bracket_target:
        parser.error("Provide exactly one of --target-taxable or --top-bracket-rate.")


    if using_bracket_target:
        if args.filing_status is None or args.tax_year is None:
            parser.error("--top-bracket-rate requires both --filing-status and --tax-year.")
        
        if  args.bracket_buffer < 0:
            parser.error("--bracket-buffer cannot be negative.")    

        bracket_top = resolve_top_bracket_taxable_income(
            json_path=args.brackets_json,
            tax_year=args.tax_year,
            filing_status=args.filing_status,
            bracket_rate=args.top_bracket_rate,
        )

        target_taxable_income = bracket_top - args.bracket_buffer
        if target_taxable_income < 0:
            parser.error("--bracket-buffer is too large; target taxable income became negative.")

        target_bracket_rate = normalize_rate(args.top_bracket_rate)
    else:
        if args.bracket_buffer != 0:
            parser.error("--bracket-buffer can only be used with --top-bracket-rate.")

        target_taxable_income = args.target_taxable
        target_bracket_rate = None

    match_formula = None
    if args.match_rate is not None or args.match_cap is not None:
        if args.match_rate is None or args.match_cap is None:
            parser.error("You must provide both --match-rate and --match-cap, or neither.")
        match_formula = MatchFormula(
            match_rate=args.match_rate,
            max_matched_employee_rate=args.match_cap,
        )

    inputs = TaxTargetInputs(
        current_annual_salary=args.salary,
        raise_percent=args.raise_percent,
        fraction_of_year_before_raise=args.raise_fraction,
        target_taxable_income=target_taxable_income,
        deductions=args.deductions,
        other_income=args.other_income,
        other_above_line_deductions=args.other_above_line_deductions,
        employee_irs_limit=args.employee_limit,
        catch_up_limit=args.catch_up_limit,
        paychecks_per_year=args.paychecks_per_year,
        paychecks_remaining=args.paychecks_remaining,
        employee_contributed_so_far=args.contributed_so_far,
        match_formula=match_formula,
        true_up_available=args.true_up,
        target_bracket_rate=target_bracket_rate,
        filing_status=args.filing_status,
        tax_year=args.tax_year,
        bracket_buffer=args.bracket_buffer,
        bracket_top=bracket_top if using_bracket_target else None,
    )

    results = calculate_plan(inputs)
    print_report(results)


if __name__ == "__main__":
    main()