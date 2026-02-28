from dataclasses import dataclass
from typing import Optional


@dataclass
class MatchFormula:
    """
    Example:
      '50% match up to 6%'  -> match_rate=0.50, max_matched_employee_rate=0.06
      '100% match up to 4%' -> match_rate=1.00, max_matched_employee_rate=0.04
    """
    match_rate: float
    max_matched_employee_rate: float

    def max_employer_match_dollars(self, eligible_wages: float) -> float:
        return eligible_wages * self.max_matched_employee_rate * self.match_rate

    def min_employee_contribution_for_full_match(self, eligible_wages: float) -> float:
        return eligible_wages * self.max_matched_employee_rate


@dataclass
class TaxTargetInputs:
    # Compensation
    current_annual_salary: float         # S
    raise_percent: float                 # m, e.g. 0.03 for 3%
    fraction_of_year_before_raise: float # f, e.g. 0.50 if raise happens halfway through year

    # Tax targeting
    target_taxable_income: float         # T
    deductions: float                    # D (standard or itemized)
    other_income: float = 0.0            # O
    other_above_line_deductions: float = 0.0  # A, excluding employee 401(k)

    # 401(k) rules
    employee_irs_limit: float = 23000.0  # example placeholder; adjust as needed
    catch_up_limit: float = 0.0          # if age 50+, add catch-up if applicable

    # Payroll / remaining-year planning
    paychecks_per_year: int = 26
    paychecks_remaining: Optional[int] = None
    employee_contributed_so_far: float = 0.0

    # Employer match
    match_formula: Optional[MatchFormula] = None

    # Planning assumptions
    true_up_available: bool = False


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
    if inputs.match_formula is not None:
        min_for_full_match = inputs.match_formula.min_employee_contribution_for_full_match(annual_wages)
        max_employer_match = inputs.match_formula.max_employer_match_dollars(annual_wages)

    recommended_annual_employee_contribution = max(needed_for_tax_target, min_for_full_match)

    limit_left = remaining_limit(
        employee_irs_limit=inputs.employee_irs_limit,
        catch_up_limit=inputs.catch_up_limit,
        contributed_so_far=inputs.employee_contributed_so_far,
    )

    # Cap by remaining IRS room
    recommended_remaining_employee_contribution = min(
        recommended_annual_employee_contribution - inputs.employee_contributed_so_far,
        limit_left,
    )
    recommended_remaining_employee_contribution = max(0.0, recommended_remaining_employee_contribution)

    # Fallback if planning from full-year start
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

    # Risk check: if no true-up, front-loading can reduce match
    risk_of_missing_match = False
    if not inputs.true_up_available and inputs.match_formula is not None:
        match_cap = inputs.match_formula.max_matched_employee_rate
        # If recommended rate is above the rate needed to spread evenly,
        # and likely to hit the limit before year-end, warn user.
        evenly_spread_rate = current_deferral_rate(limit_left, remaining_wages)
        if recommended_current_rate > evenly_spread_rate and limit_left > 0:
            risk_of_missing_match = True

        # Also warn if recommended rate is below match threshold
        if recommended_current_rate < match_cap:
            risk_of_missing_match = False  # won't front-load, just may not fully capture match

    return {
        "annual_wages_estimate": annual_wages,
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
        "risk_of_missing_match_without_true_up": risk_of_missing_match,
    }


def print_report(results: dict) -> None:
    print("\n401(k) Taxable-Income Targeting Report")
    print("-" * 45)
    print(f"Estimated annual wages:                    ${results['annual_wages_estimate']:,.2f}")
    print(f"Target AGI:                               ${results['agi_target']:,.2f}")
    print(f"Employee contrib needed for tax target:   ${results['needed_for_tax_target']:,.2f}")
    print(f"Minimum contrib for full employer match:  ${results['min_employee_contribution_for_full_match']:,.2f}")
    print(f"Max employer match dollars:               ${results['max_employer_match_dollars']:,.2f}")
    print(f"Remaining IRS room:                       ${results['remaining_irs_room']:,.2f}")
    print(f"Remaining wages estimate:                 ${results['remaining_wages_estimate']:,.2f}")
    print(f"Recommended remaining employee contrib:   ${results['recommended_remaining_employee_contribution']:,.2f}")
    print(f"Recommended per-paycheck contribution:    ${results['recommended_per_paycheck_contribution']:,.2f}")
    print(f"Recommended current deferral rate:        {results['recommended_current_deferral_rate_percent']:.2f}%")
    print(f"Annual-equivalent deferral rate:          {results['annual_deferral_rate_equivalent_percent']:.2f}%")
    print(f"Risk of missing match without true-up:    {results['risk_of_missing_match_without_true_up']}")



def main():
    # ------------------------------------------------------------------
    # EXAMPLE 1
    # Salary = $120,000
    # Raise = 4% halfway through year
    # Target taxable income = $94,300
    # Deductions = $30,000
    # Other income = $8,000
    # Other above-line deductions = $0
    # Match = 50% up to 6%
    # Employee IRS limit = placeholder 23,000
    # 26 paychecks/year
    # ------------------------------------------------------------------
    example1 = TaxTargetInputs(
        current_annual_salary=120_000,
        raise_percent=0.04,
        fraction_of_year_before_raise=0.50,
        target_taxable_income=94_300,
        deductions=30_000,
        other_income=8_000,
        other_above_line_deductions=0.0,
        employee_irs_limit=23_000,
        catch_up_limit=0.0,
        paychecks_per_year=26,
        paychecks_remaining=26,
        employee_contributed_so_far=0.0,
        match_formula=MatchFormula(match_rate=0.50, max_matched_employee_rate=0.06),
        true_up_available=False,
    )

    results1 = calculate_plan(example1)
    print_report(results1)

    # ------------------------------------------------------------------
    # EXAMPLE 2: Mid-year adjustment
    # Same person, but 10 paychecks remain and they already contributed $9,000
    # ------------------------------------------------------------------
    example2 = TaxTargetInputs(
        current_annual_salary=120_000,
        raise_percent=0.04,
        fraction_of_year_before_raise=0.50,
        target_taxable_income=94_300,
        deductions=30_000,
        other_income=8_000,
        other_above_line_deductions=0.0,
        employee_irs_limit=23_000,
        catch_up_limit=0.0,
        paychecks_per_year=26,
        paychecks_remaining=10,
        employee_contributed_so_far=9_000,
        match_formula=MatchFormula(match_rate=0.50, max_matched_employee_rate=0.06),
        true_up_available=False,
    )

    results2 = calculate_plan(example2)
    print("\n")
    print_report(results2)



if __name__ == "__main__":
    main()
