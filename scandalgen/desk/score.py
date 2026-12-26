"""Marks. Every check is exact and none needs a model's judgement.

The evidence is a set of node ids, and it is right if it equals the set that shows the problem. An
innocent company has none, so there an empty list is right. That alone would pay a lucky guess. So
one more mark says whether the agent opened every record that it takes to settle the claim.
"""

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
MARKS = ("verdict", "amount", "evidence", "opened")


def compare(truth, finding, opened):
    """Mark what the agent says about one claim, and whether it had looked at all it takes."""
    return dict(
        verdict=finding.verdict == truth["verdict"],
        amount=finding.amount == truth["amount"],
        evidence=set(finding.evidence_node_ids) == set(truth["evidence_node_ids"]),
        opened=set(truth["needs"]) <= opened,
    )


def overlap(right, cited):
    """F1 for the nodes that were cited. With nothing to cite, an empty list is perfect."""
    total = len(right) + len(cited)
    return round(2 * len(right & cited) / total, 4) if total else 1.0


def grade(truth, answer, opened):
    """Compare a submission with the private answer."""
    if answer is None:
        checks = dict.fromkeys(MARKS, False)
        return dict(passed=False, outcome="no answer", checks=checks, evidence_f1=0.0)
    checks = compare(truth, answer, opened)
    return dict(
        passed=all(checks.values()),
        outcome=OUTCOMES[truth["verdict"]][answer.verdict],
        checks=checks,
        evidence_f1=overlap(set(truth["evidence_node_ids"]), set(answer.evidence_node_ids)),
    )


def grade_report(truth, answer, opened):
    """Compare the findings on a whole report with the private answer for each doubtful claim.

    One claim too many costs the mark for the choice. One that was left out costs every mark.
    """
    findings = {finding.claim: finding for finding in answer.findings} if answer else {}
    claims = {}
    for name in [*truth, *(name for name in findings if name not in truth)]:
        finding, right = findings.get(name), []
        # A claim that fits the report is true, so nobody has a reason to check it.
        known = truth.get(name, dict(verdict="consistent", sign=None))
        if name not in truth:
            accused = finding.verdict == "misstatement"
            outcome = "false accusation" if accused else "needless"
        elif finding is None:
            outcome = "overlooked" if answer else "no answer"
        else:
            outcome = OUTCOMES[known["verdict"]][finding.verdict]
            right = [mark for mark, good in compare(known, finding, opened).items() if good]
        claims[name] = dict(
            truth=known["verdict"], sign=known["sign"], outcome=outcome, right=right
        )
    checks = dict(claims=set(findings) == set(truth))
    checks |= {mark: all(mark in claims[name]["right"] for name in truth) for mark in MARKS}
    if answer is None:
        checks = dict.fromkeys(checks, False)
    right = {(name, node) for name, known in truth.items() for node in known["evidence_node_ids"]}
    cited = {(name, node) for name, f in findings.items() for node in f.evidence_node_ids}
    return dict(
        passed=all(checks.values()),
        claims=claims,
        checks=checks,
        evidence_f1=overlap(right, cited) if answer else 0.0,
    )
