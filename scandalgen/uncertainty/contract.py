"""Instructions for a bounded investigation, including all observability assumptions."""

from ..linkage import contract as legacy

BRIEF = (
    legacy.BRIEF.split("Save one")[0]
    + """Also request ./docket terms migration. Confirmations establish accepted submissions only.
A service provider lost its mapping from desk codes to legal offices. Multiple graphs can
remain possible after every permitted inquiry. Never select just a preferred mapping.

Save one UTF-8 answer.json. The following is the exact structure, not sample evidence.
{"verdict":"insufficient","links":{"packet":["advice","dispatch","inspection","schedule","accepted-filing-code"]},
"counts":{"both":0,"original_only":1,"revised_only":0,"neither":1},
"original":{"low":{"first":["desk"],"gbp":0,"withdraw":[],"crossed":["master"]},
"high":{"first":["desk"],"gbp":100,"withdraw":["invoice"],"crossed":[]}},
"revised":{"low":{"first":[],"gbp":90,"withdraw":["invoice"],"crossed":[]},
"high":{"first":[],"gbp":100,"withdraw":["invoice"],"crossed":[]}},
"protect":{"gbp":190,"withdraw":["invoice","other-invoice"]}}

Give links for EVERY packet as in the linkage terms. Count distinct feasible desk mappings
by whether the FULL pool is supportable under both readings, original only, revised only,
or neither. Both tests use the SAME mapping with independently chosen master settings.
These are counts of possible graphs, not probabilities. Use misstatement if no graph supports
the full pool under either reading. Use consistent if every graph supports it under both.
Use insufficient otherwise. No guess about a secret underlying mapping is requested.

For a fixed mapping and reading, the correction is the least GBP value of whole invoices
that must be withdrawn for the rest to be supportable. For each reading return the lowest
and highest such correction over all feasible mappings. At each endpoint give one attaining
mapping (first lists desk codes assigned to the first office, all others go to the second),
one optimal withdrawal, and all normalized master serials crossed for a feasible allocation
after that withdrawal. Unlisted masters are straight. For zero, withdraw is empty.

Protect is a single minimum-cost withdrawal set chosen BEFORE learning the missing mapping
or which reading governs. That exact set must suffice in EVERY graph under BOTH readings.
The master settings and allocations may be chosen separately in each test. No witness
settings needed for protect. Integer GBP, exact IDs, no duplicates. Any valid ties count.
"""
)

MIGRATION = """The migration schedule below covers the complete population of anonymized signing desks
at two real legal offices in this simulation. Desk codes beginning with @ replace company
numbers in mandate histories. Each is a single persistent edge to exactly one of the two
offices for the entire period, including both issuer and ratifier appearances. Different
codes can share an office. Other company numbers retain their literal meaning.

The migration export preserves the team and system of each desk. Two independent
summaries count distinct desks assigned to the FIRST office, by team and by system.
They count desks, never occurrences or invoices. Both sets of totals are exact.
All and only binary assignments satisfying both summaries are admissible. Neither
confirmation nor any retained journal identifies an anonymized desk's legal office.
A filing version is a proposed record, never an additional observation of the mapping.
Apply the control test after resolving the office in each graph. Control edges in the
dated public registry stay fixed. The anonymized duties and all other added evidence
are fictional. The two company numbers and the summaries follow in this object.
"""
