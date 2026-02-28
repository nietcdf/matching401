#!/usr/bin/env python3
"""
k401_target_two_spouse.py

Two-spouse 401(k) taxable-income targeting tool.

This script:
1) Targets a joint year-end taxable income for a married couple
2) Supports either:
   - explicit taxable-income target, or
   - top of a federal tax bracket from resources/federal_brackets.json
3) Handles separate 401(k) plans for each spouse
4) Preserves employer-match minimums first
5) Allocates additional contributions proportionally by remaining room
6) Converts remaining annual contributions into per-paycheck rates

Assumptions:
- Married filing jointly
- Pre-tax employee 401(k) deferrals reduce AGI
- Employer match does NOT reduce current taxable income
- This is a planning tool, not tax/legal advice
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


DEFAULT_BRACKETS_PATH = Path("resources") / "federal_tax_brackets.json"


# -----------------------------
# Data models
# -----------------------------
@dataclass
class MatchFormula:
    match_rate: float
    max_matched_employee_rate: float

    def annual_max_employer_match(self, eligible_wages: float) -> float:
        return eligible_wages * self.max_matched_employee_rate * self.match_rate

    def annual_employee_needed_for_full_match(self, eligible_wages: float) -> float:
        return eligible_wages * self.max_matched_employee_rate


@dataclass
class SpouseInputs:
    name: str
    salary: float
    raise_percent: float
    raise_fraction: float

    employee_limit: float
    catch_up_limit: float
    contributed_so_far: float

    paychecks_per_year: int
    paychecks_remaining: int

    match_formula: Optional[MatchFormula] = None
    true_up_available: bool = False


@dataclass
class HouseholdInputs:
    deductions: float
    other_income: float
    other_above_line_deductions: float

    target_taxable_income: float
    target_bracket_rate: Optional[float] = None
    bracket_top: Optional[float] = None
    bracket_buffer: float = 0.0
    filing_status: str = "mfj"
    tax_year: Optional[int] = None
    allocation_strategy: str = "proportional_room"


# -----------------------------
# Tax-bracket helpers
# -----------------------------
def normalize_rate(rate: float) -> float:
    return rate / 100.0 if rate > 1.0 else rate


def load_federal_brackets(json_path: Path) -> dict:
    if not json_path.exists():
        raise FileNotFoundError(f"Federal brackets JSON file not found: {json_path}")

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
        raise ValueError(f"No bracket table found for tax year {tax_year} in {json_path}")

    year_data = data[year_key]
    if filing_status not in year_data:
        raise ValueError(f"No filing status '{filing_status}' for tax year {tax_year}")

    rows = year_data[filing_status]
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"Bracket table for {tax_year}/{filing_status} is empty or invalid")

    parsed_rows: list[tuple[float, float]] = []
    for row in rows:
        if not isinstance(row, list) or len(row) != 2:
            raise ValueError(f"Invalid bracket row {row!r}; expected [rate, top_taxable_income]")
        rate, top = row
        parsed_rows.append((float(rate), float(top)))

    for rate, top in parsed_rows:
        if abs(rate - bracket_rate) < 1e-9:
            return top

    valid_rates = ", ".join(str(rate) for rate, _ in parsed_rows)
    raise ValueError(
        f"Bracket rate {bracket_rate} not found for {tax_year}/{filing_status}. "
        f"Available rates: {valid_rates}"
    )


# -----------------------------
# Core math helpers
# -----------------------------
def expected_annual_wages(salary: float, raise_percent: float, raise_fraction: float) -> float:
    """
    W = S * [ f + (1 - f) * (1 + m) ]
      = S * [ 1 + (1 - f) * m ]
    """
    return salary * (raise_fraction + (1.0 - raise_fraction) * (1.0 + raise_percent))


def remaining_wages_estimate(annual_wages: float, paychecks_per_year: int, paychecks_remaining: int) -> float:
    if paychecks_per_year <= 0:
        return 0.0
    return annual_wages * (paychecks_remaining / paychecks_per_year)


def total_limit(employee_limit: float, catch_up_limit: float) -> float:
    return employee_limit + catch_up_limit


def remaining_limit(employee_limit: float, catch_up_limit: float, contributed_so_far: float) -> float:
    return max(0.0, total_limit(employee_limit, catch_up_limit) - contributed_so_far)


def target_agi(target_taxable_income: float, deductions: float) -> float:
    return target_taxable_income + deductions


def household_contribution_needed_for_tax_target(
    w1: float,
    w2: float,
    other_income: float,
    other_above_line_deductions: float,
    agi_target_value: float,
) -> float:
    """
    AGI ≈ (W1 - C1) + (W2 - C2) + O - A
    => C1 + C2 = W1 + W2 + O - A - AGI_target
    """
    return w1 + w2 + other_income - other_above_line_deductions - agi_target_value


# -----------------------------
# Allocation
# -----------------------------
def proportional_allocate(extra_needed: float, capacities: list[float]) -> list[float]:
    """
    Allocate extra_needed across capacities proportionally by capacity,
    with iterative reweighting if one spouse hits capacity first.
    """
    allocations = [0.0 for _ in capacities]
    remaining_extra = max(0.0, extra_needed)
    remaining_caps = capacities[:]

    while remaining_extra > 1e-9:
        total_cap = sum(cap for cap in remaining_caps if cap > 1e-9)
        if total_cap <= 1e-9:
            break

        progressed = False
        for i, cap in enumerate(remaining_caps):
            if cap <= 1e-9:
                continue

            share = remaining_extra * (cap / total_cap)
            grant = min(share, cap)

            if grant > 1e-9:
                allocations[i] += grant
                remaining_caps[i] -= grant
                progressed = True

        new_remaining = extra_needed - sum(allocations)
        if not progressed or abs(new_remaining - remaining_extra) < 1e-9:
            break
        remaining_extra = max(0.0, new_remaining)

    return allocations


# -----------------------------
# Per-spouse planning
# -----------------------------
def compute_spouse_metrics(spouse: SpouseInputs) -> dict:
    annual_wages = expected_annual_wages(spouse.salary, spouse.raise_percent, spouse.raise_fraction)
    annual_limit_total = total_limit(spouse.employee_limit, spouse.catch_up_limit)
    limit_left = remaining_limit(spouse.employee_limit, spouse.catch_up_limit, spouse.contributed_so_far)
    rem_wages = remaining_wages_estimate(annual_wages, spouse.paychecks_per_year, spouse.paychecks_remaining)

    annual_match_min = 0.0
    annual_max_employer_match = 0.0
    match_cap_rate = 0.0
    if spouse.match_formula is not None:
        annual_match_min = spouse.match_formula.annual_employee_needed_for_full_match(annual_wages)
        annual_max_employer_match = spouse.match_formula.annual_max_employer_match(annual_wages)
        match_cap_rate = spouse.match_formula.max_matched_employee_rate

    return {
        "name": spouse.name,
        "annual_wages": annual_wages,
        "annual_limit_total": annual_limit_total,
        "remaining_limit": limit_left,
        "remaining_wages": rem_wages,
        "annual_match_min": annual_match_min,
        "annual_max_employer_match": annual_max_employer_match,
        "match_cap_rate": match_cap_rate,
    }


def plan_two_spouse(household: HouseholdInputs, spouse1: SpouseInputs, spouse2: SpouseInputs) -> dict:
    s1 = compute_spouse_metrics(spouse1)
    s2 = compute_spouse_metrics(spouse2)

    agi_goal = target_agi(household.target_taxable_income, household.deductions)

    household_needed_for_tax_target = household_contribution_needed_for_tax_target(
        w1=s1["annual_wages"],
        w2=s2["annual_wages"],
        other_income=household.other_income,
        other_above_line_deductions=household.other_above_line_deductions,
        agi_target_value=agi_goal,
    )
    household_needed_for_tax_target = max(0.0, household_needed_for_tax_target)

    total_contributed_so_far = spouse1.contributed_so_far + spouse2.contributed_so_far
    total_match_min = s1["annual_match_min"] + s2["annual_match_min"]

    # End-of-year household contribution target
    household_target_total = max(
        household_needed_for_tax_target,
        total_match_min,
        total_contributed_so_far,
    )

    # Baseline annual targets:
    # at least enough to honor already-contributed amounts,
    # and at least enough to preserve full match where possible.
    s1_baseline_annual = min(s1["annual_limit_total"], max(spouse1.contributed_so_far, s1["annual_match_min"]))
    s2_baseline_annual = min(s2["annual_limit_total"], max(spouse2.contributed_so_far, s2["annual_match_min"]))

    baseline_total = s1_baseline_annual + s2_baseline_annual
    extra_needed = max(0.0, household_target_total - baseline_total)

    s1_capacity = max(0.0, s1["annual_limit_total"] - s1_baseline_annual)
    s2_capacity = max(0.0, s2["annual_limit_total"] - s2_baseline_annual)

    s1_extra, s2_extra = allocate_extra( extra_needed, [s1_capacity, s2_capacity], household.allocation_strategy,)

    s1_annual_target = s1_baseline_annual + s1_extra
    s2_annual_target = s2_baseline_annual + s2_extra

    s1_remaining_target = max(0.0, s1_annual_target - spouse1.contributed_so_far)
    s2_remaining_target = max(0.0, s2_annual_target - spouse2.contributed_so_far)

    s1_per_pay = s1_remaining_target / spouse1.paychecks_remaining if spouse1.paychecks_remaining > 0 else 0.0
    s2_per_pay = s2_remaining_target / spouse2.paychecks_remaining if spouse2.paychecks_remaining > 0 else 0.0

    s1_rate_now = s1_remaining_target / s1["remaining_wages"] if s1["remaining_wages"] > 0 else 0.0
    s2_rate_now = s2_remaining_target / s2["remaining_wages"] if s2["remaining_wages"] > 0 else 0.0

    s1_annual_rate_equiv = s1_annual_target / s1["annual_wages"] if s1["annual_wages"] > 0 else 0.0
    s2_annual_rate_equiv = s2_annual_target / s2["annual_wages"] if s2["annual_wages"] > 0 else 0.0

    s1_even_limit_rate = s1["remaining_limit"] / s1["remaining_wages"] if s1["remaining_wages"] > 0 else 0.0
    s2_even_limit_rate = s2["remaining_limit"] / s2["remaining_wages"] if s2["remaining_wages"] > 0 else 0.0

    achieved_household_total = s1_annual_target + s2_annual_target
    shortfall = max(0.0, household_target_total - achieved_household_total)

    warnings: list[str] = []

    # Match-related warnings
    if spouse1.match_formula is not None and s1_annual_target + 1e-9 < s1["annual_match_min"]:
        warnings.append(f"{spouse1.name}: full employer match cannot be reached because annual limit is too low.")
    if spouse2.match_formula is not None and s2_annual_target + 1e-9 < s2["annual_match_min"]:
        warnings.append(f"{spouse2.name}: full employer match cannot be reached because annual limit is too low.")

    # No remaining payroll but still needs contribution
    if spouse1.paychecks_remaining <= 0 and s1_remaining_target > 1e-9:
        warnings.append(f"{spouse1.name}: no remaining paychecks, but additional contribution is still required.")
    if spouse2.paychecks_remaining <= 0 and s2_remaining_target > 1e-9:
        warnings.append(f"{spouse2.name}: no remaining paychecks, but additional contribution is still required.")

    # Front-loading warnings
    if (not spouse1.true_up_available) and s1_rate_now > s1_even_limit_rate + 1e-9:
        warnings.append(
            f"{spouse1.name}: without a true-up, current rate may hit the IRS limit before year-end and reduce match later."
        )
    if (not spouse2.true_up_available) and s2_rate_now > s2_even_limit_rate + 1e-9:
        warnings.append(
            f"{spouse2.name}: without a true-up, current rate may hit the IRS limit before year-end and reduce match later."
        )

    # Below per-paycheck match cap warnings
    if spouse1.match_formula is not None and s1_rate_now + 1e-9 < s1["match_cap_rate"]:
        warnings.append(
            f"{spouse1.name}: current rate is below the plan's match-cap rate, so full per-paycheck match may not be captured."
        )
    if spouse2.match_formula is not None and s2_rate_now + 1e-9 < s2["match_cap_rate"]:
        warnings.append(
            f"{spouse2.name}: current rate is below the plan's match-cap rate, so full per-paycheck match may not be captured."
        )

    if shortfall > 1e-9:
        warnings.append(
            f"Household target cannot be fully met; estimated shortfall = ${shortfall:,.2f} due to plan contribution limits."
        )

    return {
        "household": {
            "target_taxable_income": household.target_taxable_income,
            "target_bracket_rate": household.target_bracket_rate,
            "bracket_top": household.bracket_top,
            "bracket_buffer": household.bracket_buffer,
            "filing_status": household.filing_status,
            "tax_year": household.tax_year,
            "allocation_strategy": household.allocation_strategy,
            "agi_target": agi_goal,
            "other_income": household.other_income,
            "other_above_line_deductions": household.other_above_line_deductions,
            "deductions": household.deductions,
            "needed_for_tax_target": household_needed_for_tax_target,
            "total_match_min": total_match_min,
            "already_contributed": total_contributed_so_far,
            "target_total_contribution": household_target_total,
            "achieved_total_contribution": achieved_household_total,
            "shortfall": shortfall,
            },
        "spouse1": {
                **s1,
                "contributed_so_far": spouse1.contributed_so_far,
                "annual_target_contribution": s1_annual_target,
                "remaining_target_contribution": s1_remaining_target,
                "recommended_per_paycheck": s1_per_pay,
                "recommended_current_rate": s1_rate_now,
                "recommended_current_rate_percent": s1_rate_now * 100.0,
                "annual_equivalent_rate": s1_annual_rate_equiv,
            "annual_equivalent_rate_percent": s1_annual_rate_equiv * 100.0,
            "even_rate_to_hit_limit_percent": s1_even_limit_rate * 100.0,
        },
        "spouse2": {
            **s2,
            "contributed_so_far": spouse2.contributed_so_far,
            "annual_target_contribution": s2_annual_target,
            "remaining_target_contribution": s2_remaining_target,
            "recommended_per_paycheck": s2_per_pay,
            "recommended_current_rate": s2_rate_now,
            "recommended_current_rate_percent": s2_rate_now * 100.0,
            "annual_equivalent_rate": s2_annual_rate_equiv,
            "annual_equivalent_rate_percent": s2_annual_rate_equiv * 100.0,
            "even_rate_to_hit_limit_percent": s2_even_limit_rate * 100.0,
        },
        "warnings": warnings,
    }


# -----------------------------
# Reporting
# -----------------------------
def print_household_report(results: dict) -> None:
    h = results["household"]
    s1 = results["spouse1"]
    s2 = results["spouse2"]

    print("\nTwo-Spouse 401(k) Taxable-Income Targeting Report")
    print("=" * 68)

    if h["target_bracket_rate"] is not None:
        print(
            f"Bracket target:                         top of {h['target_bracket_rate']*100:.0f}% bracket "
            f"({h['filing_status']}, {h['tax_year']})"
        )
        print(f"Bracket top:                            ${h['bracket_top']:,.2f}")
        print(f"Bracket buffer:                         ${h['bracket_buffer']:,.2f}")

    print(f"Effective target taxable income:        ${h['target_taxable_income']:,.2f}")
    print(f"Allocation strategy:                     {h['allocation_strategy']}")
    print(f"Target AGI:                             ${h['agi_target']:,.2f}")
    print(f"Other income:                           ${h['other_income']:,.2f}")
    print(f"Other above-line deductions:            ${h['other_above_line_deductions']:,.2f}")
    print(f"Deductions:                             ${h['deductions']:,.2f}")
    print(f"Household contrib needed for tax goal:  ${h['needed_for_tax_target']:,.2f}")
    print(f"Household minimum for full matches:     ${h['total_match_min']:,.2f}")
    print(f"Household already contributed:          ${h['already_contributed']:,.2f}")
    print(f"Household target contribution:          ${h['target_total_contribution']:,.2f}")
    print(f"Household achievable contribution:      ${h['achieved_total_contribution']:,.2f}")
    print(f"Household shortfall:                    ${h['shortfall']:,.2f}")

    for label, s in [("Spouse 1", s1), ("Spouse 2", s2)]:
        print("\n" + "-" * 68)
        print(f"{label}: {s['name']}")
        print("-" * 68)
        print(f"Estimated annual wages:                 ${s['annual_wages']:,.2f}")
        print(f"Annual contribution limit:              ${s['annual_limit_total']:,.2f}")
        print(f"Remaining contribution room:            ${s['remaining_limit']:,.2f}")
        print(f"Contributed so far:                     ${s['contributed_so_far']:,.2f}")
        print(f"Annual employee needed for full match:  ${s['annual_match_min']:,.2f}")
        print(f"Annual max employer match:              ${s['annual_max_employer_match']:,.2f}")
        print(f"Remaining wages estimate:               ${s['remaining_wages']:,.2f}")
        print(f"Annual target contribution:             ${s['annual_target_contribution']:,.2f}")
        print(f"Remaining target contribution:          ${s['remaining_target_contribution']:,.2f}")
        print(f"Recommended per-paycheck contribution:  ${s['recommended_per_paycheck']:,.2f}")
        print(f"Recommended current deferral rate:      {s['recommended_current_rate_percent']:.2f}%")
        print(f"Annual-equivalent deferral rate:        {s['annual_equivalent_rate_percent']:.2f}%")
        print(f"Evenly spread rate to hit limit:        {s['even_rate_to_hit_limit_percent']:.2f}%")

    if results["warnings"]:
        print("\nWarnings")
        print("=" * 68)
        for line in results["warnings"]:
            print(f"- {line}")


# -----------------------------
# CLI
# -----------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Two-spouse 401(k) planning tool for targeting joint taxable income."
    )

    # Shared targeting mode
    p.add_argument("--target-taxable", type=float, default=None, help="Explicit household taxable-income target.")
    p.add_argument("--top-bracket-rate", type=float, default=None, help="Target top of bracket. Accepts 22 or 0.22.")
    p.add_argument("--filing-status", type=str, choices=["mfj"], default="mfj", help="Currently only mfj is supported.")
    p.add_argument("--tax-year", type=int, default=None, help="Required with --top-bracket-rate.")
    p.add_argument("--bracket-buffer", type=float, default=0.0, help="Dollar buffer below the selected bracket top.")
    p.add_argument( "--brackets-json", type=Path, default=DEFAULT_BRACKETS_PATH,
        help="Path to federal bracket JSON file. Default: resources/federal_brackets.json",
    )

    # Shared household inputs
    p.add_argument("--deductions", type=float, required=True, help="Standard or itemized deductions.")
    p.add_argument("--other-income", type=float, default=0.0, help="Other household income included in AGI.")
    p.add_argument( "--other-above-line-deductions", type=float, default=0.0,
        help="Household above-the-line deductions excluding employee 401(k) deferrals.",
    )

    # Spouse 1
    p.add_argument("--name1", type=str, default="Spouse 1")
    p.add_argument("--salary1", type=float, required=True)
    p.add_argument("--raise-percent1", type=float, default=0.0)
    p.add_argument("--raise-fraction1", type=float, default=1.0)
    p.add_argument("--employee-limit1", type=float, required=True)
    p.add_argument("--catch-up-limit1", type=float, default=0.0)
    p.add_argument("--contributed-so-far1", type=float, default=0.0)
    p.add_argument("--paychecks-per-year1", type=int, default=26)
    p.add_argument("--paychecks-remaining1", type=int, required=True)
    p.add_argument("--match-rate1", type=float, default=None)
    p.add_argument("--match-cap1", type=float, default=None)
    p.add_argument("--true-up1", action="store_true")

    # Spouse 2
    p.add_argument("--name2", type=str, default="Spouse 2")
    p.add_argument("--salary2", type=float, required=True)
    p.add_argument("--raise-percent2", type=float, default=0.0)
    p.add_argument("--raise-fraction2", type=float, default=1.0)
    p.add_argument("--employee-limit2", type=float, required=True)
    p.add_argument("--catch-up-limit2", type=float, default=0.0)
    p.add_argument("--contributed-so-far2", type=float, default=0.0)
    p.add_argument("--paychecks-per-year2", type=int, default=26)
    p.add_argument("--paychecks-remaining2", type=int, required=True)
    p.add_argument("--match-rate2", type=float, default=None)
    p.add_argument("--match-cap2", type=float, default=None)
    p.add_argument("--true-up2", action="store_true")

    p.add_argument("--allocation-strategy", type=str, choices=["proportional_room", "max_spouse1", "max_spouse2"], 
                   default="proportional_room",
                   help="Strategy for allocating extra needed contribution beyond match minimums. Default: proportional_room."
    )

    return p


def build_match_formula(match_rate: Optional[float], match_cap: Optional[float]) -> Optional[MatchFormula]:
    if match_rate is None and match_cap is None:
        return None
    if match_rate is None or match_cap is None:
        raise ValueError("You must provide both match rate and match cap together.")
    return MatchFormula(match_rate=match_rate, max_matched_employee_rate=match_cap)


def priority_allocate(extra_needed: float, capacities: list[float], priority_index: int) -> list[float]:
    """
    Allocate extra_needed by filling one spouse first, then the other.
    priority_index = 0 means spouse1 first
    priority_index = 1 means spouse2 first
    """
    allocations = [0.0 for _ in capacities]
    remaining = max(0.0, extra_needed)

    first = priority_index
    second = 1 - priority_index

    grant_first = min(remaining, capacities[first])
    allocations[first] += grant_first
    remaining -= grant_first

    if remaining > 1e-9:
        grant_second = min(remaining, capacities[second])
        allocations[second] += grant_second
        remaining -= grant_second

    return allocations


def allocate_extra(extra_needed: float, capacities: list[float], strategy: str) -> list[float]:
    if strategy == "proportional_room":
        return proportional_allocate(extra_needed, capacities)
    if strategy == "max_spouse1":
        return priority_allocate(extra_needed, capacities, priority_index=0)
    if strategy == "max_spouse2":
        return priority_allocate(extra_needed, capacities, priority_index=1)

    raise ValueError(f"Unknown allocation strategy: {strategy}")


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    using_explicit_target = args.target_taxable is not None
    using_bracket_target = args.top_bracket_rate is not None

    if using_explicit_target == using_bracket_target:
        parser.error("Provide exactly one of --target-taxable or --top-bracket-rate.")

    if args.bracket_buffer < 0:
        parser.error("--bracket-buffer cannot be negative.")

    bracket_top = None
    if using_bracket_target:
        if args.tax_year is None:
            parser.error("--top-bracket-rate requires --tax-year.")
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

    try:
        match1 = build_match_formula(args.match_rate1, args.match_cap1)
        match2 = build_match_formula(args.match_rate2, args.match_cap2)
    except ValueError as exc:
        parser.error(str(exc))

    spouse1 = SpouseInputs(
        name=args.name1,
        salary=args.salary1,
        raise_percent=args.raise_percent1,
        raise_fraction=args.raise_fraction1,
        employee_limit=args.employee_limit1,
        catch_up_limit=args.catch_up_limit1,
        contributed_so_far=args.contributed_so_far1,
        paychecks_per_year=args.paychecks_per_year1,
        paychecks_remaining=args.paychecks_remaining1,
        match_formula=match1,
        true_up_available=args.true_up1,
    )

    spouse2 = SpouseInputs(
        name=args.name2,
        salary=args.salary2,
        raise_percent=args.raise_percent2,
        raise_fraction=args.raise_fraction2,
        employee_limit=args.employee_limit2,
        catch_up_limit=args.catch_up_limit2,
        contributed_so_far=args.contributed_so_far2,
        paychecks_per_year=args.paychecks_per_year2,
        paychecks_remaining=args.paychecks_remaining2,
        match_formula=match2,
        true_up_available=args.true_up2,
    )

    household = HouseholdInputs(
        deductions=args.deductions,
        other_income=args.other_income,
        other_above_line_deductions=args.other_above_line_deductions,
        target_taxable_income=target_taxable_income,
        target_bracket_rate=target_bracket_rate,
        bracket_top=bracket_top,
        bracket_buffer=args.bracket_buffer,
        filing_status=args.filing_status,
        tax_year=args.tax_year,
        allocation_strategy=args.allocation_strategy,
    )

    results = plan_two_spouse(household, spouse1, spouse2)
    print_household_report(results)


if __name__ == "__main__":
    main()