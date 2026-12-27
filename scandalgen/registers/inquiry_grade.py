"""Replay evidence and grade assertions without reading any narrative text."""

from collections import defaultdict

from ..procurement.audit import audit
from . import bands, funding, portals
from .check import oracle
from .inquiry import Desk
from .solve import walk


class Evidence:
    def __init__(self, reader, commands):
        self.reader = reader
        self.commands = set(commands)
        self.root = reader.view["start"]["number"]
        self.links = defaultdict(list)
        self.full = set()
        self.rows = {}
        for cmd in commands:
            op, _, key = cmd.partition(" ")
            if op == "document":
                self.full.add(key)
                self.rows[key] = reader.ask(op, key)
            elif op in {"company", "links"}:
                for e in reader.ask(op, key)["items"]:
                    self.links[e["parent"]].append(e)
            elif op in {"search", "index"}:
                for r in reader.ask(op, key)["items"]:
                    if isinstance(r, dict) and "ranges" in r:
                        self.rows.setdefault(r["row"], r)

    def complete_group(self):
        # Leaf profiles returned by a parent's page are sufficient.
        def read(q):
            if q not in self.commands:
                raise LookupError(q)
            return self.reader.ask(*q.split(" ", 1))

        try:
            walk(read, self.root)
        except LookupError:
            return False
        return not portals.completeness(self.reader, self.commands)["unresolved"]

    def complete_index(self):
        key = "I:" + self.root
        while key:
            if "index " + key not in self.commands:
                return False
            key = self.reader.ask("index", key)["next"]
        return True

    def measure(self, unit, ids, expected, adverse):
        universe = set(expected["records"])
        if not ids <= universe or not ids <= self.rows.keys():
            return None
        if not adverse and ids != universe:
            return None
        rows = [self.rows[i] for i in sorted(ids)]
        if unit == "entities":
            if not ids <= self.full or (not adverse and not self.complete_group()):
                return None

            def bucket(r):
                if r["kind"] == "grant":
                    return (r["company"], r["scheme"], r["fy"])

            seen = {bucket(r) for r in rows} - {None}
            if seen and any(
                bucket(self.reader.ask("document", i)) in seen for i in universe - ids
            ):
                return None
            x = oracle(self.root, 0, self.links, rows)
            if set(x["records"]) != ids:
                return None
            for k, pairs in x["pairs"].items():
                if any(p not in expected["pairs"][k] for p in pairs):
                    return None
                if not adverse and pairs != expected["pairs"][k]:
                    return None
            return x["minimum"]
        if not adverse and not self.complete_index():
            return None
        # Dropping an entire title is conservative. Omitting one credit or one
        # eligible capacity within a title could manufacture a shortfall.
        titles = {funding.title(r["title"]) for r in rows}
        if any(
            funding.title(self.reader.ask("document", i)["title"]) in titles
            for i in universe - ids
        ):
            return None
        lo, hi = bands.bounds({"number": self.root, "limit": 0}, rows, independent=True)
        if set(lo["records"]) != ids or (not adverse and lo["worst"] != hi["worst"]):
            return None
        return lo["worst"]


def evaluate(reader, commands, truth, answer):
    answer = answer if isinstance(answer, dict) else {}
    adverse = answer.get("adverse")
    items = answer.get("checks")
    out = {
        "verdict": adverse is truth["adverse"],
        "schema": False,
        "evidence": False,
        "quantity": False,
    }
    if (
        type(adverse) is not bool
        or not isinstance(items, list)
        or len(items) != (1 if adverse else 2)
    ):
        return out
    docs = reader.view["reports"]
    checks = {}
    for item in items:
        if not isinstance(item, dict):
            return out
        code = item.get("statement")
        rows = item.get("records")
        if (
            not isinstance(code, str)
            or "statement" not in docs.get(code, {})
            or code in checks
        ):
            return out
        if (
            type(item.get("value")) is not int
            or not isinstance(rows, list)
            or not all(isinstance(r, str) for r in rows)
        ):
            return out
        checks[code] = (item["value"], set(rows))
    out["schema"] = True
    evidence = Evidence(reader, commands)
    proved = valid = True
    for code, (value, ids) in checks.items():
        r = docs[code]
        unit = r["units"]
        expected = truth[unit]
        actual = expected["minimum" if unit == "entities" else "worst"]
        valid &= (
            r["ceiling"] < value <= actual
            if adverse
            else value == actual <= r["ceiling"]
        )
        bound = evidence.measure(unit, ids, expected, adverse)
        proved &= (
            {code, r["basis"]} <= evidence.full
            and bound is not None
            and (value <= bound if adverse else value == bound)
        )
    out.update(evidence=proved, quantity=valid)
    return out


def grade(source, view, truth, log, answer):
    reader = Desk(source, view)
    trace = audit(source.g, view, log, reader=reader, include_commands=True)
    checks = evaluate(reader, trace["commands"], truth, answer)
    return {
        "passed": all(checks.values()),
        "checks": checks,
        "trace": {k: trace[k] for k in ("calls", "errors", "bytes")},
    }
