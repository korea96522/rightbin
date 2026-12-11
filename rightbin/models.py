"""Core data types for the RightBin decision engine.

The engine never hard-codes an item's fate in Python: profiles describe how a
*material family* leaves the house, items bind a real product to a profile, and
the judge turns (item, answers, local overrides) into a verdict.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Route(str, Enum):
    """Where the thing physically goes."""

    RECYCLE = "RECYCLE"
    GENERAL = "GENERAL"
    FOOD = "FOOD"
    SPECIAL = "SPECIAL"
    BULKY = "BULKY"


@dataclass(frozen=True)
class Question:
    """One clarifying question the engine can ask about an item."""

    id: str
    prompt: str
    options: tuple[dict[str, str], ...]

    def best_option(self) -> str:
        for option in self.options:
            if option.get("best") == "true":
                return option["value"]
        return self.options[0]["value"]


@dataclass(frozen=True)
class Profile:
    """How a material family is handled, before item-specific detail."""

    id: str
    label: str
    material: str
    factor: str
    route: Route
    bin: str
    steps: tuple[str, ...]
    cautions: tuple[str, ...] = ()
    questions: tuple[str, ...] = ()
    soil_sensitive: bool = False
    strict_clean: bool = False
    breakable: bool = False
    broken_route: Route | None = None
    size_sensitive: bool = False
    bulky_over_cm: int | None = None
    requires_rinse: bool = True
    default_weight_g: float = 20.0


@dataclass(frozen=True)
class Item:
    """A concrete product a household actually holds."""

    id: str
    name: str
    profile: str
    aliases: tuple[str, ...] = ()
    weight_g: float | None = None
    note: str = ""
    category: str = ""


@dataclass
class Verdict:
    """The answer the user came for."""

    route: Route
    bin: str
    confidence: float
    reasons: list[str] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)
    cautions: list[str] = field(default_factory=list)
    alternatives: list[dict[str, Any]] = field(default_factory=list)
    applied_overrides: list[str] = field(default_factory=list)
    impact: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "route": self.route.value,
            "routeLabel": ROUTE_LABELS[self.route],
            "bin": self.bin,
            "confidence": round(self.confidence, 2),
            "reasons": self.reasons,
            "steps": self.steps,
            "cautions": self.cautions,
            "alternatives": self.alternatives,
            "appliedOverrides": self.applied_overrides,
            "impact": self.impact,
        }


ROUTE_LABELS = {
    Route.RECYCLE: "재활용",
    Route.GENERAL: "종량제 봉투",
    Route.FOOD: "음식물류",
    Route.SPECIAL: "전용 수거함",
    Route.BULKY: "대형폐기물",
}
