"""Public instructions and exercise terms. The reader never offers a record-ID operation."""

from ..discovery import contract

BRIEF = """Offline research simulation. Only company identities, register information and filing context
are real. All work, collection notices, locations and logs are simulated. No allegation of misconduct.
Assess whether the seller can support the whole outstanding pool under each reading. Establish
the least GBP value of whole invoices that must be withdrawn. Do not infer intent.

Each line sent to the service costs one call, including start, repeats and misses. Remaining
is returned after each call and is shared across processes and connections. No resets. Cache
your evidence. You cannot afford every filing tray. All operations use exact arguments.
Use ./docket start, ./docket terms TOPIC (topics: linkage, pool, custody, amendments, control),
./docket book MONDAY, ./docket advice MONDAY, ./docket tray MONDAY/NN, ./docket company NUMBER.
Also use ./docket manifest MONDAY, ./docket confirm CODE and ./docket filing CODE.
A second shared allowance limits confirm attempts. A confirmation checks a proposed code,
returning true or false. Every confirmation consumes both allowances. See terms linkage.
Dates are ISO. ./docket stream accepts these commands without ./docket, one per line, returning
one JSON object per line. A citation is for reporting only. There is no direct record lookup.

Save one UTF-8 answer.json using exactly these fields. Replace the example values.
{"verdict":"insufficient","links":{"packet-id":["advice-id","dispatch-id","inspection-id","schedule-id","accepted-filing-code"]},
"original":{"gbp":0,"withdraw":[],"proof":[],"crossed":["masterserial"]},
"revised":{"gbp":100,"withdraw":["invoice-id"],"proof":["packet-id","another-packet-id"],"crossed":[]}}
Report links for EVERY packet (in that order of roles). Use misstatement if both minima
are positive, consistent if both are zero, insufficient otherwise. For each reading give
the integer minimum, the IDs of one optimal withdrawal, and a list of normalized serials of
all masters set crossed in ONE feasible solution for the remaining invoices. Unlisted masters
are straight. Also give ANY inclusion-minimal subset of packet IDs that cannot be fully
supported on its own BEFORE withdrawals. Removing any single packet from that proof must
make the subset supportable, allowing fresh orientations. For zero, proof and withdraw are
empty but crossed still needs to support the pool. No duplicate IDs. Set order is immaterial.
"""

LINKAGE = """The weeks are consecutive Mondays ending with last_monday, week_count in all.
Each book lists work packets and ordered [invoice ID, gross GBP] pairs. Each advice file
covers that same service week, even if posting ran over. These are proposed collections,
NOT settlements of the outstanding invoices. Each packet has exactly one advice, and vice
versa. Reconcile the whole week. The payer descriptor is the first eight characters of
the registered buyer name after uppercasing and keeping only ASCII A-Z and 0-9. Ignore
punctuation and case on descriptors too. Posted date is 0 to 2 calendar days after service
inclusive. Net pence equals the packet's gross pence less a variable reserve of 0 to 8%
of gross inclusive. All assignments obeying these rules are equally admissible.

Each packet has one dispatch, one inspection and one schedule citation. All three were
filed twice, at the field unit (first two digits in the book's site) and the handling
unit (last two digits of advice branch). Units 01 through 18 pool both kinds of copies
in the same weekly tray. Either copy suffices. Example: unit 03 for week 2024-05-06 is
tray 2024-05-06/03. Plan your requests before retrieving copies. A tray holds only
local logs. Deduplicate on citation. Match each log within the service week by ALL of:
service date (printed DD/MM/YYYY), final bay digits after the site slash (as an integer),
and reserve pence (gross pence minus net pence). No ordinal implies a match.

A log's card identifies its single master, normalized to lowercase ASCII alphanumerics
without punctuation. Each log carries its handovers. Journals are filed separately.

The manifest for a service week lists alternative submissions for each occupied lot.
A lot is the ISO service day followed by /E for an even bay and /O for an odd bay.
Exactly one submission per lot was accepted. Their processing charges sum to the
weekly charge_total and their refundable deposits to deposit_total (whole GBP).
These are administration costs outside the invoice pool. Combine BOTH totals.
Multiple sets of submissions can fit. Only the external confirm operation attests to
acceptance of a specific code. A valid filing exists for every proposal, accepted or
superseded. Its contents do not establish its status. No priority follows from print
order. Use the accepted code as the fifth link for every packet in its lot.

A filing lookup gives one proposal's attachment. Join each entry to a log on work
date, bay, reserve pence and role. Use only the accepted attachment for that lot. Within a log match
each handover's local signing time to its separate journal by UTC capture time (exactly
the same instant). One journal per handover. Their printed orders are independent. Apply
the custody and amendment terms to that history. All office numbers are real register IDs.
"""
TERMS = {
    "linkage": LINKAGE,
    "pool": contract.POOL,
    "custody": contract.INDEX,
    "amendments": contract.RULES,
    "control": contract.REGISTER,
}
