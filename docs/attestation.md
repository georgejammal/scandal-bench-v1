# A signed invoice schedule

This is a separate research simulation using the [uncertainty track](uncertainty.md) evidence. All appointments, trades and lender requirements are fictional. The service reads company identities and public filing context from the frozen register. Nothing is filed, and no inference about a real company follows.

[Offline trial results, controls and limitations](uncertainty-pilot.md)

## What changes

Imagine the seller signing a schedule today. For every retained invoice it must be possible to name one particular visit and one particular clearance. Those two numbers must still be defensible if the missing desk mapping is later recovered, whichever reading of the agreement governs. The seller may attach two explanations of the master cards, one per reading. Each explanation must cover every possible desk mapping. The actual invoice, visit and clearance assignments in the signed schedule must be the same in all cases.

Consider two invoices worth £11 and £13. In one possible graph the dispatch log pairs them with visits 0 and 1 respectively. In another graph the same log pairs them with visits 1 and 0. All clearances are available. Each graph on its own can support both invoices. Neither invoice has a common visit across graphs. In this toy example the binding schedule requires £24 of withdrawals. The flexible schedule requires £0. The code tests this example directly.

The executable states this condition in the opening instructions. Only the advance decision changes. The evidence, assignment possibilities, confirmation budget, call allowance, verdict, joint counts and endpoint requirements stay identical to the source case. The submission's `protect` section has four fields.

| Field | Meaning |
|---|---|
| `gbp` | Least cost of a binding schedule in whole pounds |
| `withdraw` | Invoice identifiers removed, possibly several in a packet |
| `original` | Master serials crossed under the original reading |
| `revised` | Master serials crossed under the revised reading |

The checker reconstructs whether a single allocation exists. The investigator need not transcribe thousands of physical pairs. Different equally good solutions receive the same score.

## Verification

A packet references three master cards. Each reading specifies one bit per card. This makes 64 local settings before considering a card's other uses. For each setting the [allocation routine](../scandalgen/attestation/allocation.py) intersects permitted rows under the possible reversals, then computes the cheapest set of whole invoices to drop. A visit and clearance can each be used only once per packet. Intersecting these permissions is exact because a proposed fixed pairing must pass every individual check in every graph. The routine never treats desk occurrences as independent assignments when counting graphs.

The [optimizer](../scandalgen/attestation/optimize.py) adds the local costs while sharing each master setting throughout the book. It bounds the search by the unavoidable costs of choosing equal or different settings across readings. The lower-bound [checker](../scandalgen/attestation/certificate.py) uses a separate calculation. It fixes the relative orientation of two settings only when enforcing that relation provably cannot increase the optimum. Z3 tests whether a strictly cheaper assignment remains. The [feasibility check](../scandalgen/attestation/score.py) separately enumerates reachable log reversals and intersects actual visit and clearance pairs before assigning them. This catches binding schedules that would require moving an invoice to a different visit after observing a desk.

Both price calculations use the same 64 local costs. The tests compare those costs with exhaustive withdrawal subsets on small cases, including repeated aliases. The exact optimization can take exponential time in the worst case. The filing graph and the matching rules are stylized, and the results measure this assurance problem.

## Reproduce

Use Python 3.11 and the same operator dependencies as the uncertainty release. First build a development case using the [fixture instructions](uncertainty.md#reproduce). Use a new directory for the signed case and a separate isolated directory for the participant.

```sh
db=runs/uncertain/g.sqlite
src=runs/uncertain/dev
signed=runs/uncertain/signed
.venv/bin/python -m scandalgen.attestation --db "$db" build "$src" "$signed"
work=$(mktemp -d /private/tmp/signed.XXXXXXXX)
.venv/bin/python -m scandalgen.attestation client "$work"
.venv/bin/python -m scandalgen.attestation --db "$db" serve "$signed" "$work"
```

Use the same network-disabled investigation environment as the uncertainty track. Keep the operator folders outside the participant workspace. The client is the same compiled `docket`. Give a fresh investigator only its own case. Never send the source problem, its answers or the release metrics. Stop the server before grading.

```sh
.venv/bin/python -m scandalgen.attestation --db "$db" grade "$signed" "$work/answer.json" --save "$signed/result.json"
.venv/bin/python -m examples.audit_linkage "$db" "$signed" --attested
```

The grader works after the private answer has been removed. An infeasible schedule fails both action checks. A feasible but unnecessarily expensive one passes the feasibility check and fails the price check. Report both separately from the verdict.
