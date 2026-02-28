import json
from pathlib import Path

import pytest

from k401_target_two_spouse import (
    MatchFormula,
    SpouseInputs,
    HouseholdInputs,
    normalize_rate,
    expected_annual_wages,
    resolve_top_bracket_taxable_income,
    proportional_allocate,
    priority_allocate,
    allocate_extra,
    build_match_formula,
    plan_two_spouse,
)


@pytest.fixture
def brackets_json(tmp_path: Path) -> Path:
    data = {
        "2026": {
            "mfj": [
                [0.10, 23850],
                [0.12, 96950],
                [0.22, 206700],
                [0.24, 394600],
                [0.32, 501050],
                [0.35, 751600],
                [0.37, 999999999],
            ]
        }
    }
    path = tmp_path / "federal_brackets.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def make_household(
    *,
    target_taxable_income=160000.0,
    target_bracket_rate=None,
    bracket_top=None,
    bracket_buffer=0.0,
    deductions=30000.0,
    other_income=8000.0,
    other_above_line_deductions=0.0,
    tax_year=2026,
    allocation_strategy="proportional_room",
) -> HouseholdInputs:
    return HouseholdInputs(
        deductions=deductions,
        other_income=other_income,
        other_above_line_deductions=other_above_line_deductions,
        target_taxable_income=target_taxable_income,
        target_bracket_rate=target_bracket_rate,
        bracket_top=bracket_top,
        bracket_buffer=bracket_buffer,
        filing_status="mfj",
        tax_year=tax_year,
        allocation_strategy=allocation_strategy,
    )


def make_spouse1(**overrides) -> SpouseInputs:
    defaults = dict(
        name="Spouse 1",
        salary=120000.0,
        raise_percent=0.04,
        raise_fraction=0.5,
        employee_limit=24500.0,
        catch_up_limit=8000.0,
        contributed_so_far=5000.0,
        paychecks_per_year=26,
        paychecks_remaining=12,
        match_formula=MatchFormula(match_rate=0.5, max_matched_employee_rate=0.06),
        true_up_available=False,
    )
    defaults.update(overrides)
    return SpouseInputs(**defaults)


def make_spouse2(**overrides) -> SpouseInputs:
    defaults = dict(
        name="Spouse 2",
        salary=90000.0,
        raise_percent=0.03,
        raise_fraction=0.5,
        employee_limit=24500.0,
        catch_up_limit=0.0,
        contributed_so_far=3000.0,
        paychecks_per_year=26,
        paychecks_remaining=12,
        match_formula=MatchFormula(match_rate=1.0, max_matched_employee_rate=0.04),
        true_up_available=False,
    )
    defaults.update(overrides)
    return SpouseInputs(**defaults)


def test_normalize_rate_accepts_percent_or_decimal():
    assert normalize_rate(22) == pytest.approx(0.22)
    assert normalize_rate(0.22) == pytest.approx(0.22)
    assert normalize_rate(1.0) == pytest.approx(1.0)


def test_expected_annual_wages_with_midyear_raise():
    # 4% raise halfway through year => annualized wages = 120000 * 1.02
    result = expected_annual_wages(120000.0, 0.04, 0.5)
    assert result == pytest.approx(122400.0)


def test_resolve_top_bracket_taxable_income(brackets_json: Path):
    result = resolve_top_bracket_taxable_income(
        json_path=brackets_json,
        tax_year=2026,
        filing_status="mfj",
        bracket_rate=0.22,
    )
    assert result == pytest.approx(206700.0)


def test_resolve_top_bracket_taxable_income_accepts_22_as_percent(brackets_json: Path):
    result = resolve_top_bracket_taxable_income(
        json_path=brackets_json,
        tax_year=2026,
        filing_status="mfj",
        bracket_rate=22,
    )
    assert result == pytest.approx(206700.0)


def test_resolve_top_bracket_taxable_income_missing_rate_raises(brackets_json: Path):
    with pytest.raises(ValueError, match="Bracket rate"):
        resolve_top_bracket_taxable_income(
            json_path=brackets_json,
            tax_year=2026,
            filing_status="mfj",
            bracket_rate=0.15,
        )


def test_proportional_allocate_splits_by_capacity():
    allocations = proportional_allocate(150.0, [100.0, 200.0])
    assert allocations[0] == pytest.approx(50.0, abs=1e-6)
    assert allocations[1] == pytest.approx(100.0, abs=1e-6)
    assert sum(allocations) == pytest.approx(150.0, abs=1e-6)


def test_priority_allocate_max_spouse1():
    allocations = priority_allocate(150.0, [100.0, 200.0], priority_index=0)
    assert allocations == pytest.approx([100.0, 50.0])


def test_priority_allocate_max_spouse2():
    allocations = priority_allocate(150.0, [100.0, 200.0], priority_index=1)
    assert allocations == pytest.approx([0.0, 150.0])


def test_allocate_extra_dispatches_to_proportional():
    allocations = allocate_extra(150.0, [100.0, 200.0], "proportional_room")
    assert allocations[0] == pytest.approx(50.0, abs=1e-6)
    assert allocations[1] == pytest.approx(100.0, abs=1e-6)


def test_allocate_extra_dispatches_to_max_spouse1():
    allocations = allocate_extra(150.0, [100.0, 200.0], "max_spouse1")
    assert allocations == pytest.approx([100.0, 50.0])


def test_allocate_extra_dispatches_to_max_spouse2():
    allocations = allocate_extra(150.0, [100.0, 200.0], "max_spouse2")
    assert allocations == pytest.approx([0.0, 150.0])


def test_allocate_extra_unknown_strategy_raises():
    with pytest.raises(ValueError, match="Unknown allocation strategy"):
        allocate_extra(100.0, [50.0, 50.0], "bad_strategy")


def test_build_match_formula_none_none_returns_none():
    assert build_match_formula(None, None) is None


def test_build_match_formula_partial_input_raises():
    with pytest.raises(ValueError, match="both match rate and match cap"):
        build_match_formula(0.5, None)


def test_plan_two_spouse_proportional_room_allocates_extra_by_remaining_room():
    household = make_household(allocation_strategy="proportional_room")
    spouse1 = make_spouse1()
    spouse2 = make_spouse2()

    results = plan_two_spouse(household, spouse1, spouse2)

    h = results["household"]
    s1 = results["spouse1"]
    s2 = results["spouse2"]

    assert h["target_total_contribution"] >= h["total_match_min"]
    assert h["achieved_total_contribution"] == pytest.approx(
        s1["annual_target_contribution"] + s2["annual_target_contribution"]
    )
    assert s1["annual_target_contribution"] >= s1["annual_match_min"]
    assert s2["annual_target_contribution"] >= s2["annual_match_min"]
    assert h["shortfall"] == pytest.approx(0.0)

    # With proportional room, spouse 1 should get more because spouse 1 has more total room
    assert s1["annual_target_contribution"] > s2["annual_target_contribution"]


def test_plan_two_spouse_max_spouse1_pushes_extra_to_spouse1_first():
    household = make_household(
        target_taxable_income=150000.0,
        allocation_strategy="max_spouse1",
    )
    spouse1 = make_spouse1()
    spouse2 = make_spouse2()

    results = plan_two_spouse(household, spouse1, spouse2)

    s1 = results["spouse1"]
    s2 = results["spouse2"]

    assert s1["annual_target_contribution"] >= s1["annual_match_min"]
    assert s2["annual_target_contribution"] >= s2["annual_match_min"]

    # Extra above the match baseline should be directed to spouse 1 first
    extra1 = s1["annual_target_contribution"] - s1["annual_match_min"]
    extra2 = s2["annual_target_contribution"] - s2["annual_match_min"]
    assert extra1 >= extra2


def test_plan_two_spouse_max_spouse2_pushes_extra_to_spouse2_first():
    household = make_household(
        target_taxable_income=150000.0,
        allocation_strategy="max_spouse2",
    )
    spouse1 = make_spouse1()
    spouse2 = make_spouse2()

    results = plan_two_spouse(household, spouse1, spouse2)

    s1 = results["spouse1"]
    s2 = results["spouse2"]

    extra1 = s1["annual_target_contribution"] - s1["annual_match_min"]
    extra2 = s2["annual_target_contribution"] - s2["annual_match_min"]
    assert extra2 >= extra1


def test_plan_two_spouse_records_bracket_metadata():
    household = make_household(
        target_taxable_income=203700.0,
        target_bracket_rate=0.22,
        bracket_top=206700.0,
        bracket_buffer=3000.0,
        allocation_strategy="proportional_room",
    )
    spouse1 = make_spouse1()
    spouse2 = make_spouse2()

    results = plan_two_spouse(household, spouse1, spouse2)

    h = results["household"]
    assert h["target_bracket_rate"] == pytest.approx(0.22)
    assert h["bracket_top"] == pytest.approx(206700.0)
    assert h["bracket_buffer"] == pytest.approx(3000.0)
    assert h["target_taxable_income"] == pytest.approx(203700.0)


def test_plan_two_spouse_reports_shortfall_when_limits_too_low():
    household = make_household(
        target_taxable_income=50000.0,  # forces very large required contribution
        allocation_strategy="proportional_room",
    )
    spouse1 = make_spouse1(employee_limit=5000.0, catch_up_limit=0.0, contributed_so_far=0.0)
    spouse2 = make_spouse2(employee_limit=5000.0, catch_up_limit=0.0, contributed_so_far=0.0)

    results = plan_two_spouse(household, spouse1, spouse2)

    h = results["household"]
    assert h["shortfall"] > 0.0
    assert any("shortfall" in w.lower() for w in results["warnings"])


def test_plan_two_spouse_warns_when_no_paychecks_remaining_but_more_needed():
    household = make_household(target_taxable_income=120000.0)
    spouse1 = make_spouse1(paychecks_remaining=0, contributed_so_far=0.0)
    spouse2 = make_spouse2()

    results = plan_two_spouse(household, spouse1, spouse2)

    assert any("no remaining paychecks" in w.lower() for w in results["warnings"])


def test_plan_two_spouse_warning_for_possible_front_loading_without_true_up():
    household = make_household(target_taxable_income=120000.0)
    spouse1 = make_spouse1(true_up_available=False, paychecks_remaining=2, contributed_so_far=0.0)
    spouse2 = make_spouse2()

    results = plan_two_spouse(household, spouse1, spouse2)

    assert any("hit the irs limit before year-end" in w.lower() for w in results["warnings"])


def test_plan_two_spouse_below_match_cap_warning_when_current_rate_too_low():
    household = make_household(
        target_taxable_income=240000.0,  # requires very little contribution
        other_income=0.0,
        deductions=30000.0,
    )
    spouse1 = make_spouse1(match_formula=MatchFormula(match_rate=0.5, max_matched_employee_rate=0.10))
    spouse2 = make_spouse2(match_formula=MatchFormula(match_rate=1.0, max_matched_employee_rate=0.10))

    results = plan_two_spouse(household, spouse1, spouse2)

    # Depending on target, at least one spouse may be below the per-paycheck match cap
    assert any("match-cap rate" in w.lower() for w in results["warnings"])


def test_plan_two_spouse_achieved_total_equals_sum_of_spouse_targets():
    household = make_household()
    spouse1 = make_spouse1()
    spouse2 = make_spouse2()

    results = plan_two_spouse(household, spouse1, spouse2)

    achieved = results["household"]["achieved_total_contribution"]
    s1_target = results["spouse1"]["annual_target_contribution"]
    s2_target = results["spouse2"]["annual_target_contribution"]

    assert achieved == pytest.approx(s1_target + s2_target)


def test_plan_two_spouse_remaining_target_is_non_negative():
    household = make_household()
    spouse1 = make_spouse1()
    spouse2 = make_spouse2()

    results = plan_two_spouse(household, spouse1, spouse2)

    assert results["spouse1"]["remaining_target_contribution"] >= 0.0
    assert results["spouse2"]["remaining_target_contribution"] >= 0.0