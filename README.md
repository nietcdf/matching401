It becomes a **joint tax target with two separate plan constraints**.

For a married couple filing jointly:

* **tax brackets are joint**
* **taxable income target is joint**
* but each person’s **401(k) deferral limit is separate**
* and each person’s **employer match formula is separate**

So instead of solving for one employee contribution amount, you solve for:

* **C1** = spouse 1 pre-tax 401(k) contribution
* **C2** = spouse 2 pre-tax 401(k) contribution

with the combined tax equation:

[
AGI \approx (W1 - C1) + (W2 - C2) + O - A
]

So the target becomes:

[
C1 + C2 = W1 + W2 + O - A - AGI_{target}
]

where:

* **W1, W2** = each spouse’s expected annual wages
* **O** = other income
* **A** = other above-the-line deductions
* **AGI_target = target taxable income + deductions**

---

## What changes conceptually

### Before

You had one number to solve for:

[
C_{401k}
]

### Now

You solve for a **combined required contribution**:

[
C_{total} = C1 + C2
]

Then you must decide **how to split that total between the two spouses**.

---

## The main constraints now

Each spouse has their own:

* employee deferral limit
* catch-up eligibility
* payroll schedule
* amount already contributed
* employer match formula
* true-up / no true-up behavior

So the split must satisfy:

[
0 \le C1 \le L1
]

[
0 \le C2 \le L2
]

and

[
C1 + C2 = C_{total}
]

as closely as possible.

---

## Best practical strategy

Usually the best order is:

### 1. First capture the full employer match for both people

Contribute at least enough for each spouse to get the full match.

That gives a minimum:

[
C_{min} = C1_{match} + C2_{match}
]

### 2. Then allocate any additional needed contribution

If you need more pre-tax contributions to hit the tax target, add extra deferrals to one or both spouses until:

[
C1 + C2 \approx C_{total}
]

### 3. Respect each spouse’s remaining room

If one spouse cannot contribute enough because they are near their own limit, the other spouse may need to contribute more.

---

## A good default allocation rule

A simple rule is:

1. **Maximize both matches first**
2. Then allocate additional contribution to the spouse with:

   * more remaining 401(k) room
   * lower risk of missing match from front-loading
   * easier payroll flexibility
3. If both are similar, split proportionally by remaining wages

---

## Updated formulas

### Combined wages

[
W_{total} = W1 + W2
]

### Combined employee contribution needed

[
C_{total} = W1 + W2 + O - A - AGI_{target}
]

Then clamp:

[
C_{total} \ge 0
]

### Match minimums

For spouse 1:
[
C1_{match} = k1 \cdot W1
]

For spouse 2:
[
C2_{match} = k2 \cdot W2
]

where:

* **k1** = spouse 1 employee contribution rate needed for full match
* **k2** = spouse 2 employee contribution rate needed for full match

Minimum combined contribution to fully capture both matches:

[
C_{min} = C1_{match} + C2_{match}
]

Recommended combined contribution:

[
C_{recommended} = \max(C_{total}, C_{min})
]

Then split across spouses subject to their own remaining limits.

---

## Example

Assume:

* spouse 1 wages: **$120,000**
* spouse 2 wages: **$80,000**
* target AGI requires total pre-tax contribution of **$24,000**
* spouse 1 needs **$7,200** to get full match
* spouse 2 needs **$4,800** to get full match

Then:

* combined match minimum = **$12,000**
* target total = **$24,000**

So you need another **$12,000** beyond the match minimum.

Possible split:

* spouse 1: $12,000
* spouse 2: $12,000

or:

* spouse 1: $15,000
* spouse 2: $9,000

or any other split that:

* reaches about $24,000 total
* does not exceed either spouse’s individual limit
* does not create match loss from front-loading

---

## How the script should change

Instead of one input block, you would want:

### Spouse 1

* `--salary1`
* `--raise-percent1`
* `--raise-fraction1`
* `--employee-limit1`
* `--catch-up-limit1`
* `--contributed-so-far1`
* `--match-rate1`
* `--match-cap1`
* `--paychecks-per-year1`
* `--paychecks-remaining1`
* `--true-up1`

### Spouse 2

* `--salary2`
* `--raise-percent2`
* `--raise-fraction2`
* `--employee-limit2`
* `--catch-up-limit2`
* `--contributed-so-far2`
* `--match-rate2`
* `--match-cap2`
* `--paychecks-per-year2`
* `--paychecks-remaining2`
* `--true-up2`

### Shared household inputs

* `--target-taxable` or `--top-bracket-rate`
* `--deductions`
* `--other-income`
* `--other-above-line-deductions`
* `--filing-status mfj`
* `--tax-year`

---

## Recommended output

The script should report:

* combined household target contribution
* spouse 1 recommended annual contribution
* spouse 2 recommended annual contribution
* spouse 1 per-paycheck amount and deferral rate
* spouse 2 per-paycheck amount and deferral rate
* whether either spouse risks missing match
* whether the household target cannot be met because both plans are already near limits

---

## The key insight

With two 401(k)s:

* the **tax target is household-level**
* the **contribution constraints are person-level**

So this becomes a **small allocation problem**, not just a single-rate calculation.

## Two spouse version

#

```python
python3 k401_target_two_spouse.py \
  --target-taxable 160000 \
  --deductions 30000 \
  --other-income 8000 \
  --salary1 120000 \
  --raise-percent1 0.04 \
  --raise-fraction1 0.5 \
  --employee-limit1 24500 \
  --catch-up-limit1 8000 \
  --contributed-so-far1 5000 \
  --paychecks-remaining1 12 \
  --match-rate1 0.5 \
  --match-cap1 0.06 \
  --salary2 90000 \
  --raise-percent2 0.03 \
  --raise-fraction2 0.5 \
  --employee-limit2 24500 \
  --catch-up-limit2 0 \
  --contributed-so-far2 3000 \
  --paychecks-remaining2 12 \
  --match-rate2 1.0 \
  --match-cap2 0.04
  ```

  ### Targeting a 22% bracket

  ```python
  python3 k401_target_two_spouse.py \
  --top-bracket-rate 0.22 \
  --tax-year 2026 \
  --bracket-buffer 3000 \
  --deductions 30000 \
  --other-income 8000 \
  --salary1 120000 \
  --raise-percent1 0.04 \
  --raise-fraction1 0.5 \
  --employee-limit1 24500 \
  --catch-up-limit1 8000 \
  --contributed-so-far1 5000 \
  --paychecks-remaining1 12 \
  --match-rate1 0.5 \
  --match-cap1 0.06 \
  --salary2 90000 \
  --raise-percent2 0.03 \
  --raise-fraction2 0.5 \
  --employee-limit2 24500 \
  --catch-up-limit2 0 \
  --contributed-so-far2 3000 \
  --paychecks-remaining2 12 \
  --match-rate2 1.0 \
  --match-cap2 0.04
  ```


  ### allocation_strategy proportional

  ```bash
  python k401_target_two_spouse.py \
  --top-bracket-rate 0.22 \
  --tax-year 2026 \
  --bracket-buffer 3000 \
  --allocation-strategy proportional_room \
  --deductions 30000 \
  --other-income 8000 \
  --salary1 120000 \
  --employee-limit1 24500 \
  --catch-up-limit1 8000 \
  --contributed-so-far1 5000 \
  --paychecks-remaining1 12 \
  --match-rate1 0.5 \
  --match-cap1 0.06 \
  --salary2 90000 \
  --employee-limit2 24500 \
  --catch-up-limit2 0 \
  --contributed-so-far2 3000 \
  --paychecks-remaining2 12 \
  --match-rate2 1.0 \
  --match-cap2 0.04
  ```



  # TODO add remote to host the project
  https://github.com/nietcdf/retirement.git