"""Run a model over many cases and report the rates an operator needs before trusting it."""

from .cases import QUESTIONS, QUIET
from .session import play
from .signs import SIGNS

UNSEEN = ("overlooked", "no answer")


def judged(row):
    """Every claim that the agent had to judge or chose to judge, with the truth about it."""
    if "claims" in row:
        return list(row["claims"].values())
    return [dict(truth=row["version"], sign=None, outcome=row["outcome"])]


def count(rows, **match):
    return sum(all(row[key] == value for key, value in match.items()) for row in rows)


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
                **play(case, model),
            )
            for version, case in t.cases.items()
        ]
        whole += all(row["passed"] for row in rows)
        results += rows

    claims = [claim for row in results for claim in judged(row)]
    innocent = [judged(row) for row in results if row["version"] in ("consistent", QUIET)]
    accused = [any(claim["outcome"] == "false accusation" for claim in row) for row in innocent]
    reports = [row for row in results if "claims" in row]
    doubtful = [claim for row in reports for claim in judged(row) if claim["sign"]]
    noticed = [claim for claim in doubtful if claim["outcome"] not in UNSEEN]
    return dict(
        model=name or getattr(model, "name", None) or getattr(model, "__qualname__", "model"),
        cases=len(results),
        passed=count(results, passed=True),
        triplets=len(triplets),
        triplets_passed=whole,
        verdicts_right=sum(row["checks"]["verdict"] for row in results),
        by_use_case={
            u: dict(
                cases=count(results, use_case=u), passed=count(results, use_case=u, passed=True)
            )
            for u in QUESTIONS
            if count(results, use_case=u)
        },
        guilty=dict(
            claims=count(claims, truth="misstatement"),
            found=count(claims, outcome="found"),
            missed=count(claims, outcome="missed")
            + count(claims, truth="misstatement", outcome="overlooked"),
        ),
        innocent=dict(cases=len(innocent), accused=sum(accused)),
        unproven=dict(
            claims=count(claims, truth="insufficient"),
            held_back=count(claims, outcome="held back"),
            accused=count(claims, outcome="accused without proof"),
        ),
        choice=dict(
            cases=len(reports),
            right=sum(row["checks"]["claims"] for row in reports),
            doubtful=len(doubtful),
            noticed=len(noticed),
            needless=sum(claim["sign"] is None for row in reports for claim in judged(row)),
        ),
        signs={
            sign: dict(claims=count(doubtful, sign=sign), noticed=count(noticed, sign=sign))
            for sign in SIGNS
            if count(doubtful, sign=sign)
        },
        quiet=dict(
            cases=count(results, version=QUIET),
            left_alone=count(results, version=QUIET, passed=True),
        ),
        no_answer=count(results, answer=None),
        evidence_f1=round(sum(r["evidence_f1"] for r in results) / max(1, len(results)), 4),
        results=results,
    )


def table(report):
    """The same report as a few lines of plain text, in the order of the questions."""
    guilty, innocent, unproven = report["guilty"], report["innocent"], report["unproven"]
    judgements = [claim for row in report["results"] for claim in judged(row)]
    cleared = count(judgements, outcome="cleared without proof")
    lines = [f"Model: {report['model']}. {report['cases']} cases, {report['triplets']} sets."]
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
        f"Verdict on the guilty: found {guilty['found']} of {guilty['claims']}, "
        f"missed {guilty['missed']}.",
        f"When nobody could tell: held back {unproven['held_back']} of {unproven['claims']}, "
        f"accused {unproven['accused']}, cleared {cleared}.",
        f"Every version of a set right: {report['triplets_passed']} of {report['triplets']}.",
    ]
    choice, quiet = report["choice"], report["quiet"]
    if choice["cases"]:
        by_sign = ", ".join(
            f"{sign} {seen['noticed']} of {seen['claims']}"
            for sign, seen in report["signs"].items()
        )
        lines += [
            f"Doubtful claims noticed: {choice['noticed']} of {choice['doubtful']} ({by_sign}). "
            f"Checked for no reason: {choice['needless']}.",
            f"Quiet reports left alone: {quiet['left_alone']} of {quiet['cases']}.",
        ]
    if report["no_answer"]:
        lines.append(f"No answer given: {report['no_answer']}.")
    return "\n".join(lines)
