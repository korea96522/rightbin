"""The judge must be explainable, deterministic, and complete over the catalog."""

from __future__ import annotations

import pytest

from rightbin.engine import Catalog, Judge
from rightbin.models import Route

CATALOG = Catalog()
JUDGE = Judge(CATALOG)


def judge(item_id: str, answers: dict[str, str] | None = None, overrides: dict | None = None):
    return JUDGE.judge(item_id, answers or {}, overrides or {})


# -- data integrity -------------------------------------------------------
def test_every_item_points_at_a_real_profile():
    for item in CATALOG.items.values():
        assert item.profile in CATALOG.profiles, f"{item.id} -> {item.profile}"


def test_every_profile_has_factor_and_questions():
    for profile in CATALOG.profiles.values():
        assert profile.factor in CATALOG.factors, profile.id
        for question_id in profile.questions:
            assert question_id in CATALOG.questions, (profile.id, question_id)
        assert profile.steps, f"{profile.id} has no steps"


def test_item_ids_are_unique():
    assert len(CATALOG.items) == len({item.id for item in CATALOG.items.values()})


def test_catalog_is_large_enough_to_be_useful():
    assert len(CATALOG.items) >= 90
    assert len(CATALOG.profiles) >= 30


# -- base verdicts --------------------------------------------------------
def test_clean_pet_bottle_is_recycled_with_full_procedure():
    result = judge("pet-water", {"q_soiled": "clean", "q_label": "attached"})
    verdict = result["verdict"]
    assert verdict["route"] == "RECYCLE"
    assert "투명 페트병" in verdict["bin"]
    assert len(verdict["steps"]) >= 4
    assert verdict["confidence"] >= 0.9
    assert any("라벨" in caution or "색" in caution for caution in verdict["cautions"])


def test_dirty_pet_bottle_falls_back_to_general_waste():
    verdict = judge("pet-water", {"q_soiled": "heavy"})["verdict"]
    assert verdict["route"] == "GENERAL"
    assert verdict["bin"] == "종량제 봉투"
    assert any("오염" in reason for reason in verdict["reasons"])


def test_styrofoam_needs_to_be_clean():
    assert judge("box-styro", {"q_soiled": "clean"})["verdict"]["route"] == "RECYCLE"
    assert judge("box-styro", {"q_soiled": "light"})["verdict"]["route"] == "GENERAL"


def test_broken_glass_becomes_wrapped_general_waste():
    verdict = judge("glass-jar", {"q_broken": "yes"})["verdict"]
    assert verdict["route"] == "GENERAL"
    assert any("신문지" in step for step in verdict["steps"])
    assert any("깨진 유리" in caution for caution in verdict["cautions"])


def test_large_furniture_switches_to_bulky_waste_procedure():
    verdict = judge("sofa", {"q_size": "large"})["verdict"]
    assert verdict["route"] == "BULKY"
    assert verdict["bin"] == "대형폐기물"
    assert any("신고" in step for step in verdict["steps"])


def test_small_furniture_stays_out_of_bulky_route():
    assert judge("sofa", {"q_size": "small"})["verdict"]["route"] != "BULKY"


def test_battery_goes_to_dedicated_bin():
    verdict = judge("battery-aa")["verdict"]
    assert verdict["route"] == "SPECIAL"
    assert "건전지" in verdict["bin"]


def test_disposable_items_are_general_waste():
    for item_id in ("toothbrush", "hanger", "vinyl-snack", "diaper"):
        assert judge(item_id)["verdict"]["route"] == "GENERAL", item_id


# -- local overrides ------------------------------------------------------
def test_missing_pet_bin_falls_back_to_plastics():
    verdict = judge("pet-water", {}, {"pet_separate": False})["verdict"]
    assert verdict["bin"] == "플라스틱류"
    assert verdict["appliedOverrides"]
    assert all(not step.startswith("투명 페트병 전용함") for step in verdict["steps"])


def test_no_styrofoam_collection_sends_it_to_general_waste():
    verdict = judge("box-styro", {"q_soiled": "clean"}, {"styro_accepted": False})["verdict"]
    assert verdict["route"] == "GENERAL"
    assert verdict["appliedOverrides"]


def test_bulky_channel_changes_first_step():
    online = judge("sofa", {"q_size": "large"}, {"bulky_channel": "online"})["verdict"]["steps"][0]
    visit = judge("sofa", {"q_size": "large"}, {"bulky_channel": "visit"})["verdict"]["steps"][0]
    assert "홈페이지" in online
    assert "주민센터" in visit


def test_missing_paper_pack_bin_uses_paper_stream():
    verdict = judge("paper-milk", {"q_soiled": "clean"}, {"paper_pack_bin": False})["verdict"]
    assert verdict["bin"] == "종이류"
    assert any(step.startswith("종이류와 구분해") for step in verdict["steps"])


# -- explainability -------------------------------------------------------
def test_alternatives_show_what_would_change():
    verdict = judge("pet-water", {"q_soiled": "heavy"})["verdict"]
    changed = [alt for alt in verdict["alternatives"] if alt["changed"]]
    assert changed
    assert changed[0]["route"] == "RECYCLE"


def test_label_answer_keeps_route_but_notes_preparation():
    verdict = judge("pet-water", {"q_label": "attached"})["verdict"]
    alt = next(alt for alt in verdict["alternatives"] if alt["question"] == "q_label")
    assert alt["changed"] is False
    assert "선별" in alt["message"]


def test_invalid_answer_is_ignored():
    result = judge("pet-water", {"q_soiled": "nonsense"})
    assert result["answers"] == {}
    assert result["verdict"]["route"] == "RECYCLE"


def test_unknown_item_raises():
    with pytest.raises(KeyError):
        judge("no-such-item")


# -- impact ---------------------------------------------------------------
def test_recycling_has_more_impact_than_general_waste():
    recycled = judge("pet-water", {"q_soiled": "clean"})["verdict"]["impact"]
    general = judge("pet-water", {"q_soiled": "heavy"})["verdict"]["impact"]
    assert recycled["divertedG"] > 0
    assert general["divertedG"] == 0
    assert recycled["co2eG"] > general["co2eG"]


def test_impact_never_exceeds_item_weight():
    for item_id in CATALOG.items:
        impact = judge(item_id)["verdict"]["impact"]
        assert 0 <= impact["divertedG"] <= impact["weightG"] + 1e-6, item_id


# -- completeness ---------------------------------------------------------
def test_every_item_gets_a_verdict_with_steps_and_confidence():
    for item_id in CATALOG.items:
        result = judge(item_id)
        verdict = result["verdict"]
        assert Route(verdict["route"])
        assert verdict["bin"]
        assert verdict["steps"]
        assert 0.35 <= verdict["confidence"] <= 0.97
        assert verdict["reasons"]


def test_override_forced_route_does_not_suggest_impossible_change():
    verdict = judge("box-styro", {"q_soiled": "clean"}, {"styro_accepted": False})["verdict"]
    assert verdict["route"] == "GENERAL"
    assert all(alt["changed"] is False for alt in verdict["alternatives"])
    assert verdict["appliedOverrides"]
