"""Marks. Every check is exact and none needs a model's judgement."""

OUTCOMES = {
    "misstatement": {
        "misstatement": "found",
        "consistent": "missed",
        "insufficient": "undecided",
    },
    "consistent": {
        "misstatement": "false accusation",
        "consistent": "cleared",
        "insufficient": "undecided",
    },
    "insufficient": {
        "misstatement": "accused without proof",
        "consistent": "cleared without proof",
        "insufficient": "held back",
    },
}


# In an open investigation the agent may settle on the wrong claim. All of those are true.
ELSEWHERE = {
    "misstatement": "false accusation",
    "consistent": "looked elsewhere",
    "insufficient": "looked elsewhere",
}


def grade(truth, answer, opened):
    """Compare a submission with the private answer. An id that was never opened counts as wrong."""
    if answer is None:
        marks = [k for k in ("claim", "verdict", "amount", "items", "evidence") if k in truth]
        checks = dict.fromkeys(marks, False)
        return dict(passed=False, outcome="no answer", checks=checks, evidence_f1=0.0)
    needed = set(truth["evidence"])
    cited = [opened.get(code) for code in answer.evidence]
    hits = len(needed & set(cited))
    checks = dict(
        verdict=answer.verdict == truth["verdict"],
        amount=answer.amount == truth["amount"],
        items=set(answer.items) == set(truth["items"]),
        evidence=hits == len(needed) == len(cited),
    )
    outcomes = OUTCOMES[truth["verdict"]]
    if "claim" in truth:
        checks = dict(claim=answer.claim == truth["claim"], **checks)
        if not checks["claim"]:
            outcomes = ELSEWHERE
    return dict(
        passed=all(checks.values()),
        outcome=outcomes[answer.verdict],
        checks=checks,
        evidence_f1=round(2 * hits / (len(needed) + len(cited)), 4),
    )
