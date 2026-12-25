"""A stand-in for a live model. JSON text in, JSON text out, no network and no randomness.

It answers planner prompts and plays an investigator, so everything here runs offline. It follows
fixed rules that match the exercises. Its score shows that a case can be solved and marked. It says
nothing about how a real model would do.
"""

import json
import re

from .desk.rules import UNREAD, Shelf, climb, conclude, doubts, focus, settle
from .desk.session import FIELD
from .model import encode, guard
from .planner import offline

STRATEGIES = {
    "careful": "asks every outsider that matters and applies the stated rules",
    "trusting": "reads the company's papers and believes them",
    "suspicious": "asks the same people as careful, then accuses anything that looks odd",
    "cautious": "asks the same people as careful, then gives up if any record has a gap",
    "shallow": "asks one outsider, or looks one step up the ownership chain, and stops",
    "hasty": "checks as well as careful, but goes for the largest claim without reading the report",
}
FAILURES = (None, "once", "garbage", "decline", "timeout")
GAPS = ("not available", "no record", "not confirmed")


def words(text):
    return set(re.findall(r"[a-z]{4,}", text.lower()))


def odd(row, stated, group):
    """Anything a nervous reader could hold against a line, whether or not the rules care."""
    return (
        row.get("balance", stated) != stated
        or row.get("left", "still on site") != "still on site"
        or "released" in row
        or row.get("holder", "same name") != "same name"
        or ("holder" in row and row["to"] is not None)
        or ("owner" in row and (row["owner"] is None or row["owner"] in group))
    )


def blank(row):
    return any(v in GAPS for v in row.values()) or ("owner" in row and row["owner"] is None)


class Dummy:
    """Use wherever a model goes: `F(..., provider=Dummy())` or `play(case, Dummy())`."""

    def __init__(self, strategy="careful", fail=None):
        guard(strategy in STRATEGIES, "unknown strategy. Choose from " + ", ".join(STRATEGIES))
        guard(fail in FAILURES, "unknown failure")
        self.strategy = strategy
        self.fail = fail
        self.name = "dummy " + strategy

    def __call__(self, prompt):
        task = json.loads(prompt)
        tried = task["feedback"] if "feedback" in task else task["history"][1:]
        if self.fail == "timeout":
            raise TimeoutError("the dummy model timed out")
        if self.fail == "garbage" or (self.fail == "once" and not tried):
            return "this is not JSON"
        if self.fail == "decline":
            return encode({"infeasible": "The dummy model declined."})
        if task["mode"] == "investigate":
            return encode(self.investigate(task["history"]))
        return self.plan(task)

    # The planner

    def plan(self, task):
        """Match a plain request to a recipe by shared words, then plan as the offline planner."""
        if task["mode"] == "natural_language":
            wanted = words(task["request"])

            def overlap(option):
                recipe = option["recipe"]
                return len(wanted & words(recipe["description"] + " " + recipe["policy"]))

            best = max(task["options"], key=overlap)
            if not overlap(best):
                return encode({"infeasible": "The dummy model found no recipe for this request."})
            task = {**task, "mode": "specific", "options": [best]}
        return offline(encode(task))

    # The investigator

    def pick(self, start):
        """The claim to check. All but the hasty one look for the claim that does not fit."""
        if self.strategy == "hasty":
            return max(start["claims"], key=lambda claim: claim["amount"])["id"]
        found = doubts(start)
        return max(found, key=found.get)

    def investigate(self, history):
        """Choose the next action from the messages alone. Nothing is remembered between calls."""
        start, records, refused = history[0], {}, set()
        choice = {}
        if "claims" in start:
            choice["claim"] = self.pick(start)
            start = focus(start, choice["claim"])
        for action, reply in zip(history[1::2], history[2::2]):
            if isinstance(action, dict):
                key = action["op"], action[FIELD[action["op"]]]
                if "record" in reply:
                    records[key] = reply["record"]
                else:
                    refused.add(key)
        lines, shelf = settle(start, records)
        wanted = shelf.needs
        if self.strategy == "trusting":
            wanted = [("request", title) for title in start["papers"]]
        elif self.strategy == "shallow":
            wanted = [k for k in wanted if self.one_step(k, start, records)]
        for op, name in wanted:
            if (op, name) not in records and (op, name) not in refused:
                return {"op": op, FIELD[op]: name}
        cited = list(records) if self.strategy == "trusting" else shelf.used
        return dict(
            op="submit",
            **choice,
            **self.judge(start, records, lines),
            evidence=[records[key]["id"] for key in cited],
            explanation=f"The dummy model {STRATEGIES[self.strategy]}.",
        )

    def one_step(self, key, start, records):
        op, name = key
        if op == "confirm":
            return not any(done == "confirm" for done, _ in records)
        sheet = records.get(("request", start["claim"]["paper"]), {"rows": []})
        direct = {start["company"]["number"]} | {line.get("number") for line in sheet["rows"]}
        return op == "request" or name in direct

    def judge(self, start, records, lines):
        claim = start["claim"]["amount"]
        if self.strategy == "trusting":
            return dict(verdict="consistent", amount=claim, items=[])
        if self.strategy == "suspicious":
            group = climb(Shelf(records), start["company"]["number"], start["close"])
            trail = self.trail(start, records)
            accused = [k for k, (s, _) in lines.items() if any(odd(r, s, group) for r in trail[k])]
            if accused:
                left = claim - sum(lines[ref][0] for ref in accused)
                return dict(verdict="misstatement", amount=left, items=sorted(accused))
        if self.strategy == "cautious":
            trail = self.trail(start, records)
            gaps = sorted(ref for ref, rows in trail.items() if any(map(blank, rows)))
            if gaps:
                return dict(verdict="insufficient", amount=None, items=gaps)
        # Whatever is still open counts as fine to a shallow reader and as unresolved to the rest.
        shallow = self.strategy == "shallow"
        for ref, (stated, held) in lines.items():
            if held in (None, UNREAD):
                lines[ref] = stated, stated if shallow else None
        return conclude(lines) or dict(verdict="insufficient", amount=None, items=[])

    def trail(self, start, records):
        """Every outside row that mentions a line, directly or on the way up from it."""
        sheet = records["request", start["claim"]["paper"]]["rows"]
        trail = {line["ref"]: [] for line in sheet}
        for (op, _), record in records.items():
            for row in record["rows"] if op == "confirm" else ():
                trail[row["ref"]].append(row)
        for line in sheet:
            if "number" in line:
                for number in climb(Shelf(records), line["number"], start["close"]):
                    trail[line["ref"]] += records.get(("lookup", number), {"rows": []})["rows"]
        return trail


careful = Dummy()
