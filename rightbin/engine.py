"""The RightBin judge: item + answers + local overrides -> one verdict.

Design rules
------------
* Nothing about a *product* is decided here. Products point at a material
  profile; profiles carry the handling procedure; answers refine it.
* Every refinement that changes the outcome records a reason, so the UI can
  always explain itself.
* The judge is pure: same inputs, same verdict. Persistence lives in store.py.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from . import hangul
from .models import ROUTE_LABELS, Item, Profile, Question, Route, Verdict

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# How much of the item's mass is actually recovered on each route. Used only for
# the impact estimate; generous enough to stay honest, never above 90%.
RECOVERY = {
    Route.RECYCLE: 0.85,
    Route.FOOD: 0.90,
    Route.SPECIAL: 0.70,
    Route.GENERAL: 0.0,
    Route.BULKY: 0.0,
}

BULKY_CHANNEL_TEXT = {
    "online": "구청 홈페이지에서 대형폐기물 배출을 신고합니다.",
    "phone": "구청 대표번호로 전화해 대형폐기물 배출을 신고합니다.",
    "visit": "주민센터를 방문해 대형폐기물 배출을 신고합니다.",
}

MATERIAL_LABELS = {
    "PET": "페트",
    "PP": "폴리프로필렌",
    "PE": "폴리에틸렌",
    "PS": "스티로폼",
    "PAPER": "종이",
    "PAPER_PACK": "종이팩",
    "GLASS": "유리",
    "ALU": "알루미늄",
    "STEEL": "철",
    "VINYL": "비닐·고무",
    "TEXTILE": "섬유",
    "ORGANIC": "음식물",
    "ELECTRONIC": "전자제품",
    "BATTERY": "배터리",
    "HAZARD": "유해폐기물",
    "CERAMIC": "도자기",
    "COMPOSITE": "복합재",
    "WOOD": "목재",
}


class Catalog:
    """Immutable-ish view over data/*.json."""

    def __init__(self, data_dir: Path | None = None) -> None:
        root = data_dir or DATA_DIR
        profiles_raw = json.loads((root / "profiles.json").read_text(encoding="utf-8"))
        items_raw = json.loads((root / "items.json").read_text(encoding="utf-8"))
        factors_raw = json.loads((root / "factors.json").read_text(encoding="utf-8"))
        rules_raw = json.loads((root / "rules.json").read_text(encoding="utf-8"))

        self.questions: dict[str, Question] = {
            q["id"]: Question(
                id=q["id"],
                prompt=q["prompt"],
                options=tuple(q["options"]),
            )
            for q in profiles_raw["questions"]
        }
        self.profiles: dict[str, Profile] = {}
        for p in profiles_raw["profiles"]:
            self.profiles[p["id"]] = Profile(
                id=p["id"],
                label=p["label"],
                material=p["material"],
                factor=p["factor"],
                route=Route(p["route"]),
                bin=p["bin"],
                steps=tuple(p["steps"]),
                cautions=tuple(p.get("cautions", ())),
                questions=tuple(p.get("questions", ())),
                soil_sensitive=p.get("soil_sensitive", False),
                strict_clean=p.get("strict_clean", False),
                breakable=p.get("breakable", False),
                broken_route=Route(p["broken_route"]) if p.get("broken_route") else None,
                size_sensitive=p.get("size_sensitive", False),
                bulky_over_cm=p.get("bulky_over_cm"),
                requires_rinse=p.get("requires_rinse", True),
                default_weight_g=float(p.get("default_weight_g", 20)),
            )

        self.items: dict[str, Item] = {}
        for i in items_raw["items"]:
            self.items[i["id"]] = Item(
                id=i["id"],
                name=i["name"],
                profile=i["profile"],
                aliases=tuple(i.get("aliases", ())),
                weight_g=float(i["weight_g"]) if i.get("weight_g") is not None else None,
                note=i.get("note", ""),
                category=i.get("category", ""),
            )

        self.factors = factors_raw["factors"]
        self.equivalences = factors_raw["equivalences"]
        self.packs = {p["id"]: p for p in rules_raw["packs"]}
        self.default_pack = "seoul_standard"
        self.override_fields = rules_raw["override_fields"]

    # -- lookups ---------------------------------------------------------
    def item(self, item_id: str) -> Item:
        try:
            return self.items[item_id]
        except KeyError as exc:
            raise KeyError(f"unknown item: {item_id}") from exc

    def profile_for(self, item: Item) -> Profile:
        return self.profiles[item.profile]

    def default_overrides(self, pack_id: str | None = None) -> dict[str, Any]:
        pack = self.packs.get(pack_id or self.default_pack) or self.packs[self.default_pack]
        return dict(pack["defaults"])

    def question(self, question_id: str) -> Question:
        return self.questions[question_id]

    # -- search ----------------------------------------------------------
    def search(self, query: str, limit: int = 8) -> list[dict[str, Any]]:
        query = (query or "").strip()
        if not query:
            return []
        ranked: list[tuple[float, Item]] = []
        for item in self.items.values():
            s = hangul.score(query, item.name, item.aliases)
            if s > 0:
                ranked.append((s, item))
        ranked.sort(key=lambda pair: (-pair[0], len(pair[1].name), pair[1].name))
        out = []
        for s, item in ranked[:limit]:
            profile = self.profile_for(item)
            out.append(
                {
                    "id": item.id,
                    "name": item.name,
                    "category": item.category,
                    "material": profile.material,
                    "materialLabel": MATERIAL_LABELS.get(profile.material, profile.material),
                    "profileLabel": profile.label,
                    "route": profile.route.value,
                    "routeLabel": ROUTE_LABELS[profile.route],
                    "score": round(s, 2),
                    "note": item.note,
                }
            )
        return out

    def browse(self) -> list[dict[str, Any]]:
        out = []
        for item in sorted(self.items.values(), key=lambda i: (i.category, i.name)):
            profile = self.profile_for(item)
            out.append(
                {
                    "id": item.id,
                    "name": item.name,
                    "category": item.category,
                    "material": profile.material,
                    "materialLabel": MATERIAL_LABELS.get(profile.material, profile.material),
                    "route": profile.route.value,
                    "routeLabel": ROUTE_LABELS[profile.route],
                }
            )
        return out

    def related(self, item_id: str, limit: int = 4) -> list[dict[str, Any]]:
        """Items handled the same way — the nearest neighbour in the catalog."""
        item = self.item(item_id)
        same = [
            other
            for other in self.items.values()
            if other.profile == item.profile and other.id != item.id
        ]
        if len(same) < 2:
            same += [
                other
                for other in self.items.values()
                if other.profile != item.profile
                and other.id != item.id
                and other.category == item.category
                and other not in same
            ]
        same.sort(key=lambda other: (other.profile != item.profile, len(other.name), other.name))
        out = []
        for other in same[:limit]:
            profile = self.profile_for(other)
            out.append(
                {
                    "id": other.id,
                    "name": other.name,
                    "category": other.category,
                    "material": profile.material,
                    "materialLabel": MATERIAL_LABELS.get(profile.material, profile.material),
                    "route": profile.route.value,
                    "routeLabel": ROUTE_LABELS[profile.route],
                }
            )
        return out


class Judge:
    """Turns (item, answers, overrides) into a Verdict."""

    def __init__(self, catalog: Catalog) -> None:
        self.catalog = catalog

    # -- public ----------------------------------------------------------
    def judge(
        self,
        item_id: str,
        answers: dict[str, str] | None = None,
        overrides: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        item = self.catalog.item(item_id)
        profile = self.catalog.profile_for(item)
        clean_answers = self._clean_answers(profile, answers or {})
        merged = {**self.catalog.default_overrides(), **(overrides or {})}

        verdict = self._evaluate(item, profile, clean_answers, merged)
        verdict.alternatives = self._alternatives(item, profile, clean_answers, merged, verdict)
        verdict.impact = self._impact(item, profile, verdict.route, clean_answers)

        return {
            "item": {
                "id": item.id,
                "name": item.name,
                "category": item.category,
                "note": item.note,
                "weightG": item.weight_g or profile.default_weight_g,
            },
            "profile": {
                "id": profile.id,
                "label": profile.label,
                "material": profile.material,
                "materialLabel": MATERIAL_LABELS.get(profile.material, profile.material),
                "factor": profile.factor,
            },
            "verdict": verdict.to_dict(),
            "questions": [
                {
                    "id": q.id,
                    "prompt": q.prompt,
                    "options": list(q.options),
                    "answer": clean_answers.get(q.id),
                }
                for q in (self.catalog.question(qid) for qid in profile.questions)
            ],
            "answers": clean_answers,
            "overrides": merged,
        }

    def _clean_answers(self, profile: Profile, answers: dict[str, str]) -> dict[str, str]:
        """Keep only answers that belong to this profile and are valid options."""
        out: dict[str, str] = {}
        for qid in profile.questions:
            value = answers.get(qid)
            if value is None:
                continue
            question = self.catalog.question(qid)
            if any(opt["value"] == value for opt in question.options):
                out[qid] = value
        return out

    # -- evaluation ------------------------------------------------------
    def _evaluate(
        self,
        item: Item,
        profile: Profile,
        answers: dict[str, str],
        overrides: dict[str, Any],
    ) -> Verdict:
        route = profile.route
        bin_label = profile.bin
        reasons = [f"{profile.label} · {MATERIAL_LABELS.get(profile.material, profile.material)}"]
        steps = list(profile.steps)
        cautions = list(profile.cautions)
        applied: list[str] = []

        soiled = answers.get("q_soiled")
        broken = answers.get("q_broken")
        size = answers.get("q_size")

        # 1. Contamination. A dirty recyclable contaminates the whole bale.
        if profile.soil_sensitive and soiled == "heavy":
            route = Route.GENERAL
            bin_label = "종량제 봉투"
            reasons.append("오염이 심한 재질은 선별장에서 재활용되지 않아 종량제로 배출합니다.")
            steps = [
                "내용물과 기름기를 최대한 닦아냅니다.",
                "종량제 봉투에 담아 배출합니다.",
            ]
        elif profile.strict_clean and soiled in {"light", "heavy"}:
            route = Route.GENERAL
            bin_label = "종량제 봉투"
            reasons.append("이 재질은 깨끗한 상태만 재활용됩니다.")
            steps = [
                "이물질을 털어내고 물기를 말립니다.",
                "종량제 봉투에 담아 배출합니다.",
            ]
        elif soiled == "light":
            cautions.append("살짝 묻은 부분은 물티슈나 헹굼으로 닦아내면 재활용됩니다.")

        # 2. Broken glass and ceramics.
        if profile.breakable and broken == "yes":
            route = profile.broken_route or Route.GENERAL
            bin_label = "종량제 봉투"
            reasons.append("깨진 유리는 수거인의 안전을 위해 종량제로 배출합니다.")
            steps = list(self.catalog.profiles["glass_broken"].steps)
            cautions.append("깨진 유리라고 표시하지 않으면 수거가 거부될 수 있습니다.")

        # 3. Size. A 1m shelf is furniture, not bag waste; a stool is not bulky.
        if profile.size_sensitive and size == "large":
            route = Route.BULKY
            bin_label = "대형폐기물"
            reasons.append(f"가장 긴 변이 {profile.bulky_over_cm or 30}cm를 넘어 대형폐기물 대상입니다.")
            steps = self._bulky_steps(overrides)
        elif profile.size_sensitive and size == "small" and profile.route == Route.BULKY:
            route = Route.GENERAL
            bin_label = "종량제 봉투"
            reasons.append("가장 긴 변이 30cm 이하면 종량제 봉투로 배출할 수 있습니다.")
            steps = [
                "못·나사처럼 튀어나온 부분을 제거합니다.",
                "종량제 봉투에 담아 배출합니다.",
            ]

        # 4. Local overrides: what this neighbourhood actually collects.
        if profile.id == "pet_clear" and overrides.get("pet_separate") is False:
            bin_label = "플라스틱류"
            applied.append("투명 페트병 전용함 없음 → 플라스틱류로 배출")
            steps = [
                "플라스틱류 수거함에 넣습니다." if s.startswith("투명 페트병 전용함에") else s
                for s in steps
            ]
        if profile.id == "paper_pack" and overrides.get("paper_pack_bin") is False:
            bin_label = "종이류"
            applied.append("종이팩 전용함 없음 → 종이류와 구분해 묶어 배출")
            steps = [
                "종이류와 구분해 묶어 배출합니다." if s.startswith("종이팩 전용 수거함에") else s
                for s in steps
            ]
        if profile.id == "styro_box" and overrides.get("styro_accepted") is False and route == Route.RECYCLE:
            route = Route.GENERAL
            bin_label = "종량제 봉투"
            applied.append("지역 스티로폼 미수거 → 종량제")
            reasons.append("이 지역은 스티로폼을 수거하지 않습니다.")
            steps = [
                "테이프·스티커를 제거합니다.",
                "종량제 봉투에 담아 배출합니다.",
            ]
        if route == Route.BULKY:
            steps = self._bulky_steps(overrides)
        if profile.id == "vinyl_clean" and overrides.get("bag_required") == "any":
            steps = [s.replace("투명 봉투", "봉투") for s in steps]

        # 5. Label: never changes the bin, but it is the step people skip.
        if answers.get("q_label") == "attached" and route == Route.RECYCLE:
            reasons.append("라벨·스티커는 선별 전에 떼야 합니다.")

        confidence = self._confidence(profile, answers, route)
        return Verdict(
            route=route,
            bin=bin_label,
            confidence=confidence,
            reasons=reasons,
            steps=steps,
            cautions=_dedupe(cautions),
            applied_overrides=applied,
        )

    def _bulky_steps(self, overrides: dict[str, Any]) -> list[str]:
        channel = overrides.get("bulky_channel", "online")
        first = BULKY_CHANNEL_TEXT.get(channel, BULKY_CHANNEL_TEXT["online"])
        return [
            first,
            "수수료를 내고 배출 스티커를 받습니다.",
            "스티커를 붙여 지정된 날짜에 내놓습니다.",
        ]

    def _confidence(self, profile: Profile, answers: dict[str, str], route: Route) -> float:
        total = len(profile.questions)
        answered = sum(1 for qid in profile.questions if qid in answers)
        confidence = 0.62 + (0.28 * answered / total if total else 0.28)
        if route == Route.RECYCLE:
            confidence += 0.04
        # Unknown territory: no question asked, think again.
        if total and answered == 0:
            confidence -= 0.04
        return max(0.35, min(0.97, confidence))

    # -- alternatives ----------------------------------------------------
    def _alternatives(
        self,
        item: Item,
        profile: Profile,
        answers: dict[str, str],
        overrides: dict[str, Any],
        current: Verdict,
    ) -> list[dict[str, Any]]:
        """What would change if the user prepared the item differently."""
        out: list[dict[str, Any]] = []
        for qid in profile.questions:
            question = self.catalog.question(qid)
            better = question.best_option()
            if answers.get(qid) == better:
                continue
            trial = dict(answers)
            trial[qid] = better
            alt = self._evaluate(item, profile, trial, overrides)
            if alt.route == current.route and alt.bin == current.bin:
                # A district rule already fixed this route; telling the user that
                # washing it would keep the same bin is noise. The label note still
                # matters because it is about preparation, not destination.
                if current.applied_overrides and qid != "q_label":
                    continue
                # Same bin, but the preparation still matters.
                label = _option_condition(question, better)
                out.append(
                    {
                        "question": qid,
                        "if": label,
                        "route": alt.route.value,
                        "routeLabel": ROUTE_LABELS[alt.route],
                        "bin": alt.bin,
                        "changed": False,
                        "message": "배출처는 같지만 선별 정확도가 올라갑니다.",
                    }
                )
            else:
                out.append(
                    {
                        "question": qid,
                        "if": _option_condition(question, better),
                        "route": alt.route.value,
                        "routeLabel": ROUTE_LABELS[alt.route],
                        "bin": alt.bin,
                        "changed": True,
                        "message": f"{ROUTE_LABELS[current.route]} 대신 {ROUTE_LABELS[alt.route]}{_ro(ROUTE_LABELS[alt.route])} 배출할 수 있습니다.",
                    }
                )
        return out

    # -- impact ----------------------------------------------------------
    def _impact(
        self,
        item: Item,
        profile: Profile,
        route: Route,
        answers: dict[str, str],
    ) -> dict[str, float]:
        weight_g = item.weight_g or profile.default_weight_g
        factor = float(self.catalog.factors.get(profile.factor, {}).get("kgco2e_per_kg", 0.0))
        recovery = RECOVERY.get(route, 0.0)
        if profile.strict_clean and answers.get("q_soiled") in {"light", "heavy"}:
            recovery = 0.0
        diverted = weight_g * recovery
        co2e = (diverted / 1000.0) * factor
        return {
            "weightG": round(weight_g, 1),
            "divertedG": round(diverted, 1),
            "co2eG": round(co2e, 2),
            "factor": factor,
            "factorConfidence": self.catalog.factors.get(profile.factor, {}).get("confidence", "추정"),
        }


def _option_condition(question: Question, value: str) -> str:
    """The conditional phrasing of an option ("깨끗하면", not "깨끗해요면")."""
    for option in question.options:
        if option["value"] == value:
            return option.get("when") or f'{option["label"]}면'
    return value


def _ro(word: str) -> str:
    """Korean particle 로/으로, decided by the final consonant."""
    if not word:
        return "로"
    last = word[-1]
    if "가" <= last <= "힣":
        jong = (ord(last) - 0xAC00) % 28
        return "으로" if jong else "로"
    return "로"


def _dedupe(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            out.append(value)
    return out
