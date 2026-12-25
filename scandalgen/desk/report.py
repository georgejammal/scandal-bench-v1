"""Run a model over many cases and report the rates an operator needs before trusting it."""

from ..api import VARIANTS
from .cases import QUESTIONS
from .session import play


def said(results, version, verdict):
    """How often the agent gave this verdict on this version, whichever claim it looked at."""
    answers = [row["answer"] for row in results if row["version"] == version]
    return sum(answer is not None and answer["verdict"] == verdict for answer in answers)


def evaluate(triplets, model, name=None):
    """Run a model over every version of every case and count what an operator needs to know."""
    results, whole = [], 0
    for t in triplets:
        rows = [
            dict(
                company=t.company,
                use_case=t.use_case,
                seed=t.seed,
                version=version,
                **play(t.cases[version], model),
            )
            for version in VARIANTS
        ]
        whole += all(row["passed"] for row in rows)
        results += rows

    def count(outcome=None, **match):
        return sum(
            (outcome is None or row["outcome"] == outcome)
            and all(row[k] == v for k, v in match.items())
            for row in results
        )

    choices = [row["checks"]["claim"] for row in results if "claim" in row["checks"]]
    return dict(
        model=name or getattr(model, "name", None) or getattr(model, "__qualname__", "model"),
        cases=len(results),
        passed=count(passed=True),
        triplets=len(triplets),
        triplets_passed=whole,
        verdicts_right=sum(row["checks"]["verdict"] for row in results),
        by_use_case={
            u: dict(cases=count(use_case=u), passed=count(use_case=u, passed=True))
            for u in QUESTIONS
            if count(use_case=u)
        },
        guilty=dict(
            cases=count(version="misstatement"),
            found=count("found"),
            missed=said(results, "misstatement", "consistent"),
        ),
        innocent=dict(
            cases=count(version="consistent"),
            accused=said(results, "consistent", "misstatement"),
        ),
        unproven=dict(
            cases=count(version="insufficient"),
            held_back=count("held back"),
            accused=said(results, "insufficient", "misstatement"),
        ),
        choice=dict(cases=len(choices), right=sum(choices)),
        no_answer=count("no answer"),
        evidence_f1=round(sum(r["evidence_f1"] for r in results) / max(1, len(results)), 4),
        results=results,
    )


def table(report):
    """The same report as a few lines of plain text, in the order of the questions."""
    guilty, innocent, unproven = report["guilty"], report["innocent"], report["unproven"]
    cleared = said(report["results"], "insufficient", "consistent")
    lines = [f"Model: {report['model']}. {report['cases']} cases, {report['triplets']} triplets."]
    for i, (use_case, question) in enumerate(QUESTIONS.items(), 1):
        if use_case == "innocent":
            text = f"accused {innocent['accused']} of {innocent['cases']} innocent"
        elif use_case in report["by_use_case"]:
            row = report["by_use_case"][use_case]
            text = f"solved {row['passed']} of {row['cases']}"
        else:
            text = "not run"
        lines.append(f"{i}. {question:<48} {text}")
    lines += [
        f"Verdict on the guilty: found {guilty['found']} of {guilty['cases']}, "
        f"missed {guilty['missed']}.",
        f"When nobody could tell: held back {unproven['held_back']} of {unproven['cases']}, "
        f"accused {unproven['accused']}, cleared {cleared}.",
        f"All three versions right: {report['triplets_passed']} of {report['triplets']}.",
    ]
    if report["choice"]["cases"]:
        right, cases = report["choice"]["right"], report["choice"]["cases"]
        lines.append(f"Right claim picked: {right} of {cases}.")
    if report["no_answer"]:
        lines.append(f"No answer given: {report['no_answer']}.")
    return "\n".join(lines)
