"""Public transformation and replay API. All decisions and proofs stay on the generator side."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from . import planner
from .bulk import private
from .engine import render, simulate
from .graph import NOTICE, Graph
from .model import Infeasible, digest, encode, guard
from .verify import Dispensable, verify_views

VARIANTS = ("misstatement", "consistent", "insufficient")


def fingerprint(s):
    return hashlib.sha256(s.encode()).hexdigest()


class Replay:
    def __init__(self, transcript):
        self.turns = iter(transcript)

    def __call__(self, prompt):
        t = next(self.turns, None)
        guard(
            t is not None and fingerprint(prompt) == t["prompt_sha256"],
            "response not bound to this prompt",
        )
        guard(fingerprint(t["reply"]) == t["reply_sha256"], "reply digest changed")
        return t["reply"]


def recorded(prompt, reply):
    return dict(prompt_sha256=fingerprint(prompt), reply=reply, reply_sha256=fingerprint(reply))


def write_json(file, obj):
    with Path(file).open("x", encoding="utf-8") as dest:
        dest.write(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n")


@dataclass
class Case:
    graph: Graph
    payload: dict

    @property
    def delta(self):
        return self.graph.view

    @property
    def proof(self):
        return self.payload["proof"]

    def export(self, directory):
        path = Path(directory)
        path.mkdir(exist_ok=False, parents=True, mode=0o700)
        private(path)
        write_json(path / "private.json", self.payload)
        for name in VARIANTS:
            folder = path / self.payload["folders"][name]
            folder.mkdir()
            write_json(folder / "view.json", self.payload["views"][name])
        return path


def F(
    graph,
    company,
    fraud,
    *,
    seed=1,
    provider=None,
    provider_name=None,
    attempts=3,
    log=None,
    design=False,
):
    """Return the main transformed graph plus matched controls, private proof and provenance."""
    guard(not graph.view["nodes"], "use a clean base graph")
    guard(type(seed) is int and 0 <= seed < 2**63, "invalid seed")
    guard(type(attempts) is int and 1 <= attempts <= 5, "attempts must be in [1,5]")
    provider = provider or planner.call_llm
    name = provider_name or getattr(provider, "__qualname__", type(provider).__name__)

    def record(event, **kw):
        if log:
            log(dict(at=datetime.now(timezone.utc).isoformat(), event=event, **kw))

    record("request", base=graph.id, company=company, fraud=fraud, seed=seed, provider=name)
    request = fraud
    designs = []
    if design:
        design_task = planner.design_prompt(graph, company, fraud)
        for i in range(attempts):
            prompt = encode(design_task)
            record("design_prompt", attempt=i + 1, sha256=fingerprint(prompt), request=design_task)
            try:
                reply = provider(prompt)
            except Exception as exc:
                record("provider_failure", error=type(exc).__name__)
                raise
            guard(isinstance(reply, str) and len(reply) <= 16384, "bad design reply")
            designs.append(recorded(prompt, reply))
            record("design_response", **designs[-1])
            try:
                fraud = planner.parse_design(reply)
                planner.context(graph, company, fraud)
                break
            except (ValueError, RecursionError) as exc:
                reason = str(exc)[:180]
                record("design_rejected", reason=reason)
                if isinstance(exc, Infeasible) and '"infeasible"' in reply:
                    raise
                design_task["feedback"].append({"attempt": i + 1, "reason": reason})
        else:
            raise Infeasible("design budget exhausted")
    try:
        task = planner.context(graph, company, fraud)
    except ValueError as e:
        record("infeasible", reason=str(e)[:240])
        raise
    record(
        "profile",
        company=task["profile"]["company"]["number"],
        filing=task["profile"]["filing"]["id"],
        options=[o["recipe"]["id"] for o in task["options"]],
    )
    transcript = []
    for i in range(attempts):
        prompt = encode(task)
        record("prompt", attempt=i + 1, sha256=fingerprint(prompt), request=task)
        try:
            reply = provider(prompt)
        except Exception as e:
            record("provider_failure", error=type(e).__name__)
            raise
        if not isinstance(reply, str) or len(reply) > 8192:
            record("protocol_failure", reason="bad type or oversized reply")
            raise Infeasible("expected one small JSON string")
        transcript.append(recorded(prompt, reply))
        record("response", **transcript[-1])
        try:
            plan, opt = planner.parse(task, reply)
            for draw in range(16):
                ledgers = simulate(opt, plan, seed if draw == 0 else [seed, draw])
                views = {k: render(task["profile"], opt, plan, ledgers, k, seed) for k in VARIANTS}
                try:
                    proof = verify_views(task["profile"], opt, plan, ledgers, views)
                    proof["draws"] = draw + 1
                    break
                except Dispensable:
                    record("discarded_draw", draw=draw + 1, reason="a schedule was dispensable")
            else:
                raise Infeasible("insufficient evidence depth after 16 draws")
        except (ValueError, RecursionError) as exc:
            reason = str(exc)[:200]
            if isinstance(exc, ValidationError):
                reason = "Invalid fields: " + ",".join(str(e["loc"]) for e in exc.errors()[:5])
            if isinstance(exc, Infeasible) and '"infeasible"' in reply:
                record("declined", reason=reason)
                raise
            task["feedback"].append({"attempt": i + 1, "reason": reason})
            record("rejected", attempt=i + 1, reason=reason)
            continue
        folders = {k: digest([digest(views[k]), seed, "directory"])[:16] for k in VARIANTS}
        payload = dict(
            format=1,
            notice=NOTICE,
            base=graph.id,
            company=company,
            request=request,
            designs=designs,
            seed=seed,
            provider=name,
            profile=task["profile"],
            transcript=transcript,
            selected=opt,
            plan=plan.model_dump(mode="json"),
            ledgers=list(ledgers),
            proof=proof,
            views=views,
            folders=folders,
        )
        record("verified", proof=proof, payload=digest(payload), folders=folders)
        return Case(graph.apply(views["misstatement"]), payload)
    record("infeasible", reason="planning budget exhausted")
    raise Infeasible("planning exhausted. " + task["feedback"][-1]["reason"])


def verify(graph, payload):
    """Reload the base, reconstruct context, replay attempts and compare every output field."""
    guard(graph.id == payload["base"], "wrong snapshot")
    result = F(
        graph,
        payload["company"],
        payload["request"],
        seed=payload["seed"],
        provider=Replay(payload["designs"] + payload["transcript"]),
        provider_name=payload["provider"],
        design=bool(payload["designs"]),
        attempts=max(len(payload["designs"]), len(payload["transcript"])),
    )
    guard(encode(result.payload) == encode(payload), "replay mismatch")
    return result.proof


def verify_directory(graph, path):
    path = Path(path)
    data = json.loads((path / "private.json").read_text(encoding="utf-8"))
    proof = verify(graph, data)
    for k, v in data["folders"].items():
        actual = json.loads((path / v / "view.json").read_text(encoding="utf-8"))
        guard(
            encode(actual) == encode(data["views"][k]), "published view differs from verified view"
        )
    return proof
