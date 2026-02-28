You can treat this as a **taxable-income targeting problem**: pick a 401(k) deferral rate so your **year-end taxable income** lands near the top of a desired bracket, while also capturing the employer match.

Below is a practical way to calculate it (and a simple formula you can plug into a spreadsheet).

---

## 1) Decide what you’re trying to “hit”

Usually you target one of these:

* **Taxable income target** (top of a bracket):
  `Taxable income = (AGI) − (standard/itemized deductions)`
* Or **MAGI target** (for NIIT/IRMAA/credits).
  (401(k) deferrals reduce wages and typically reduce MAGI too.)

Let:

* **T** = your target **taxable income** for the year (top of bracket you want to stay under)
* **D** = your deductions (standard or itemized)
* Then your target **AGI** is:
  **AGI_target = T + D**

---

## 2) Model your wages with a raise during the year

Assume:

* Current annual base salary = **S**
* Raise happens after fraction **f** of the year (e.g., halfway → f = 0.5)
* Raise amount = **m** (e.g., 3% raise → m = 0.03)

Then your **expected wages** for the year are approximately:

**W = S × [ f + (1 − f) × (1 + m) ]**
= **S × [ 1 + (1 − f) m ]**

Example: raise 4% halfway (m=0.04, f=0.5) → W = S × (1 + 0.5×0.04) = S × 1.02.

(If you know the exact raise date and pay periods, you can do this per-paycheck, but this gets you very close.)

---

## 3) Add other income (and adjustments)

Let:

* **O** = other income that adds to AGI (interest, dividends, spouse wages, pension, taxable SS portion, etc.)
* **A** = “above-the-line” deductions (HSA contributions via payroll, deductible IRA, etc.) excluding your 401(k)

AGI is approximately:

**AGI ≈ (W − C401k) + O − A**

Where **C401k** is your **employee** pre-tax 401(k) contribution for the year.

So to hit your AGI target:

**C401k_needed = W + O − A − AGI_target**

And since AGI_target = T + D:

**C401k_needed = W + O − A − (T + D)**

Clamp it to reality:

* Minimum: at least enough to get the full match (see below)
* Maximum: cannot exceed the annual 401(k) employee deferral limit (and cannot exceed your wages)

---

## 4) Make sure you at least capture the match

Let:

* Employer match rate = **n** (e.g., 50% match → n = 0.50)
* Match applies up to **k% of pay** (common, like “50% match up to 6% of pay”)

Then the **minimum employee deferral rate** to get full match is:

**r_match = k%** (not n)

Because you must contribute at least k% of pay to receive the max match.

Annual employee dollars to maximize match:

**C_match = k × W**  (k as a decimal, e.g. 0.06)

Your final chosen contribution should be:

**C401k = max(C_match, C401k_needed)**, but capped at the IRS limit.

> Note: The employer match **does not change your taxable income** (it’s not included in your W-2 wages). It matters for “how much to contribute for free money,” not for hitting a tax bracket.

---

## 5) Convert annual $ to a per-paycheck deferral rate

If you have **P** paychecks remaining in the year and each paycheck has gross pay **gᵢ** (often constant), then:

* If constant gross per paycheck **g**:

  * **per-check contribution = C401k / P**
  * **deferral % = (C401k / P) / g**

If your pay changes after the raise, do it in two blocks:

* Before raise: P1 checks at g1
* After raise: P2 checks at g2 = g1(1+m)

Pick a single deferral % r and estimate:
**Annual contrib ≈ r × (P1 g1 + P2 g2) = r × W**
So:
**r ≈ C401k / W**

(Then round up/down and adjust later.)

---

## 6) Two real-world gotchas (important)

1. **“True-up” match:**
   Some employers match each paycheck. If you max out early, you can miss match later **unless** they do a year-end true-up. Check your plan.
2. **Tax bracket isn’t based only on your wages:**
   Spouse income, RSUs/bonuses, dividends/cap gains, and Roth conversions all change the “right” deferral rate.

---

## If you give me 8 numbers, I’ll compute your exact % for this year

* Current salary **S**
* Raise **m** and when it starts (month or fraction f)
* Pay frequency (26/24/12) and how many checks left
* Filing status (MFJ?) and the bracket you want to stay under
* Expected deductions (standard or itemized)
* Other income **O** and other pre-tax deductions **A** (HSA, etc.)
* Match formula (e.g., “100% up to 4%”)

…and I’ll return: **(1) annual $ to contribute, (2) deferral % per paycheck now, (3) deferral % after raise (optional), (4) whether you’re at risk of missing match without a true-up.**


# A runnable Python script that follows the logic from earlier:

* estimate **year-end wages with a raise during the year**
* compute the **employee 401(k) dollars needed** to land near a target taxable-income bracket
* make sure you contribute **at least enough to get the full employer match**
* check whether you risk **hitting the IRS limit early**
* translate the annual contribution into a **deferral rate**


### What the script is doing

It uses the same formulas from before:

* **Expected wages with raise**
  [
  W = S \times [1 + (1-f)m]
  ]

* **Target AGI**
  [
  AGI_{target} = T + D
  ]

* **Employee 401(k) contribution needed**
  [
  C_{401k} = W + O - A - AGI_{target}
  ]

Then it compares that against the **minimum contribution needed to get the full employer match** and picks the larger one.

### Important note

In the script, `employee_irs_limit=23000` is a **placeholder**. If you want to use this for an actual year, replace it with the correct IRS employee deferral limit for that year, and add any catch-up amount if applicable.

### A few practical details

* The script assumes **pre-tax** 401(k) contributions reduce AGI.
* It does **not** separately model bonuses, Social Security taxation, or itemized-deduction phase behavior.
* The `risk_of_missing_match_without_true_up` flag is only a **basic warning**, not a full payroll simulation.

### Good next upgrade

A strong next step is to add:

* **bonus pay**
* **different pre-raise and post-raise paycheck amounts**
* **exact per-paycheck simulation**
* **federal bracket tables** so you can enter “22% bracket top” instead of a taxable-income number

If you want, I can turn this into a more polished CLI tool with arguments like:

```bash
python k401_target.py --salary 120000 --raise 0.04 --raise-fraction 0.5 \
  --target-taxable 94300 --deductions 30000 --other-income 8000 \
  --match-rate 0.5 --match-cap 0.06 --paychecks 26
```

[1]: https://chatgpt.com/c/699e84bb-c1a8-832b-9133-c45b7daa1698 "Roth Conversion Limits"
[2]: https://chatgpt.com/c/6962c37b-9768-832f-b2cf-f615aef8269b "States with Senior Property Tax Exemptions"

# Estimation of 401 contribution

* estimate **year-end wages with a raise during the year**
* compute the **employee 401(k) dollars needed** to land near a target taxable-income bracket
* make sure you contribute **at least enough to get the full employer match**
* check whether you risk **hitting the IRS limit early**
* translate the annual contribution into a **deferral rate**

```python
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


if __name__ == "__main__":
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
```

### What the script is doing

It uses the same formulas from before:

* **Expected wages with raise**
  [
  W = S \times [1 + (1-f)m]
  ]

* **Target AGI**
  [
  AGI_{target} = T + D
  ]

* **Employee 401(k) contribution needed**
  [
  C_{401k} = W + O - A - AGI_{target}
  ]

Then it compares that against the **minimum contribution needed to get the full employer match** and picks the larger one.

### Important note

In the script, `employee_irs_limit=23000` is a **placeholder**. If you want to use this for an actual year, replace it with the correct IRS employee deferral limit for that year, and add any catch-up amount if applicable.

### A few practical details

* The script assumes **pre-tax** 401(k) contributions reduce AGI.
* It does **not** separately model bonuses, Social Security taxation, or itemized-deduction phase behavior.
* The `risk_of_missing_match_without_true_up` flag is only a **basic warning**, not a full payroll simulation.

### Good next upgrade

A strong next step is to add:

* **bonus pay**
* **different pre-raise and post-raise paycheck amounts**
* **exact per-paycheck simulation**
* **federal bracket tables** so you can enter “22% bracket top” instead of a taxable-income number

If you want, I can turn this into a more polished CLI tool with arguments like:

```bash
python k401_target.py --salary 120000 --raise 0.04 --raise-fraction 0.5 \
  --target-taxable 94300 --deductions 30000 --other-income 8000 \
  --match-rate 0.5 --match-cap 0.06 --paychecks 26
```

[1]: https://chatgpt.com/c/699e84bb-c1a8-832b-9133-c45b7daa1698 "Roth Conversion Limits"
[2]: https://chatgpt.com/c/6962c37b-9768-832f-b2cf-f615aef8269b "States with Senior Property Tax Exemptions"
