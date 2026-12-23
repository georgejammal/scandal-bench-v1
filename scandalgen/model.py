"""The planner boundary and the small economic expression language."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .facts import ALLOWED
from .support import Infeasible as Infeasible
from .support import encode as encode
from .support import guard as guard


def digest(obj):
    return hashlib.sha256(encode(obj).encode()).hexdigest()


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


Name = Annotated[str, Field(pattern=r"^[a-z][a-z_]{0,39}$")]
Text = Annotated[str, Field(min_length=4, max_length=150, pattern=r"^[A-Za-z0-9 /.,()'-]+$")]
Rate = Annotated[int, Field(ge=0, le=10000)]
Expression = Annotated[dict[Name, Literal[-1, 1]], Field(min_length=1, max_length=9)]
Row = tuple[Text, Text, Expression, Annotated[int, Field(ge=0, le=120)]]


class Recipe(Strict):
    id: Name
    description: Text
    anchor: str
    requires_controller: bool = False
    policy: Annotated[str, Field(min_length=20, max_length=800, pattern=r"^[A-Za-z0-9 /.,()'-]+$")]
    ranges: Annotated[dict[Name, tuple[Rate, Rate]], Field(min_length=3, max_length=8)]
    rows: Annotated[list[Row], Field(min_length=3, max_length=12)]
    claim: Row
    pivots: Annotated[list[Name], Field(min_length=1, max_length=8)]
    direction: Literal["over", "under"]

    @model_validator(mode="after")
    def check(self):
        guard(all(r[0] != self.claim[0] for r in self.rows), "claim requires a separate schedule")
        guard(self.anchor in ALLOWED, "unavailable accounting concept")
        guard(
            "balance" not in self.ranges and all(a < b for a, b in self.ranges.values()),
            "invalid bands",
        )
        guard(
            len(set(self.pivots)) == len(self.pivots)
            and set(self.pivots) <= self.ranges.keys() & self.claim[2].keys(),
            "invalid pivots",
        )
        guard(
            len({(r[0], r[1]) for r in self.rows + [self.claim]}) == len(self.rows) + 1,
            "duplicate line",
        )
        guard(len({r[0] for r in self.rows}) >= 3, "require three independent schedules")
        for _, _, expr, offset in self.rows + [self.claim]:
            guard(
                set(expr) <= self.ranges.keys() | {"balance"} and offset <= self.claim[3],
                "unbound variable or late evidence",
            )
            guard(all(type(v) is int for v in expr.values()), "integer coefficients required")
        guard(all(any(x in r[2] for r in self.rows) for x in self.ranges), "free variable")
        guard(
            all(sum(x in r[2] for r in self.rows) == 1 for x in self.pivots),
            "each pivot must be isolated to one row",
        )
        guard(len(self.claim[2].keys() & self.ranges.keys()) >= 2, "trivial claim")
        return self


def catalogue():
    rs = [
        Recipe.model_validate_json(p.read_bytes())
        for p in sorted(Path(__file__).with_name("specs").glob("*.json"))
    ]
    return {r.id: r for r in rs}


class Plan(Strict):
    option: str
    pivot: Name
    shift_bps: Annotated[int, Field(ge=25, le=125)]
    rounding: Literal[1, 10, 100, 1000]
    rationale: Annotated[str, Field(min_length=10, max_length=450)]


class Decline(Strict):
    infeasible: Annotated[str, Field(min_length=4, max_length=450)]
