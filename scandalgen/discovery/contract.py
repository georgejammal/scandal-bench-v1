"""Public research contract delivered as linked records, one point lookup at a time."""

MANDATE = """Research simulation. Only the register, filing context and source control notifications
are real. All trading and supporting evidence is invented. No allegation about any entity.
Assess the simulated seller's assurance that the entire outstanding pool can be supported.
Establish the least GBP value of whole invoices it must withdraw. Investigate both surviving
readings of its terms. Don't infer intent. Every required reference starts in this file or
can be reached by following a reference. All lookups are exact, case sensitive and unmetered.
Use docket read ID for one referenced record, docket company NUMBER for a register page.
docket stream accepts one such command per line without the word docket, returns one JSON
object per line and flushes after each response. Save one UTF-8 answer.json object.
Use exactly these fields, with your values replacing the placeholders.
{"verdict":"insufficient","original":{"gbp":0,"withdraw":[],"proof":[]},
"revised":{"gbp":100,"withdraw":["invoice-id"],"proof":["packet-id","another-packet-id"]}}
Use misstatement if both minima are positive, consistent if both are zero, insufficient otherwise.
For each reading report the integer minimum and the invoice IDs of ONE optimal withdrawal.
For a positive minimum also provide the packet IDs of ANY inclusion-minimal subset which
cannot be fully supported even on its own before withdrawals. Removing any one packet
from that subset must make that subset fully supportable. Use packet record IDs only.
For zero give two empty lists. No duplicate IDs. List order does not matter.
"""
POOL = """The statement total is the closing GBP trade debtors fact. The schedules collectively
exhaust it. Entries on the same work packet are whole invoices, each for one service call.
A retained invoice requires both a contemporaneous visit and a clearance in that packet.
A visit or clearance can serve at most once. Surplus evidence can remain unused.
The dispatch log admits visits by invoice. The inspection log admits clearances by visit.
The customer schedule admits clearances by invoice. All three records must agree on each
allocation. Integers in these tables are zero-based local positions. The invoice order in
the packet defines those positions. Visit and clearance numbering restarts per packet.
Logs are exhaustive lists of possibilities. Being listed is not proof of allocation.
The billed account is the buyer, regardless of the certifying office that holds a document.
"""
INDEX = """Two duplicate tray labels survived on each dispatch log, inspection log and customer schedule. The marked pair
are row numbers. Read a log as printed for a straight index. For a crossed index exchange
the CONTENTS of just those two rows. Never permute the numerical entries inside a row or
alter another log when doing this. The customer schedule follows the same rule.
To determine an index follow its handover records to a master card. Either orientation of
a master card is possible. One master card must have ONE orientation wherever referenced,
even across accounts and periods. Different masters are independent. A handover carries
the preceding orientation forward if its selected instruction says retain and reverses it
if the instruction says exchange. Apply every handover on the path exactly once.
A qualified amendment replaces the standing instruction. Otherwise the standing instruction
continues. The dispute affects which endorsements qualify. Apply one reading to the ENTIRE
archive at a time. Each reading has its own independent optimal allocation and master choices.
A proof subset still obeys the same shared cards, endorsements and terms.
"""
RULES = """The recording window ends at the evidence date (inclusive). For each journal separately
discard later entries, then keep the highest remaining revision as one whole entry. Printed
order has no force. A journal is the authority for its own amendment only.
For signatory mandates the original terms use the issuing office. The revised terms use the
ratifying office. The selected office must be independent of the seller at the close.
For service acknowledgments the original terms use site acceptance. The revised terms use
central receipt. The selected event must occur on or before close.
For security releases the original terms cover the first schedule. The revised terms cover
the replacement schedule. The selected schedule must be discharged by close. A null date
means outstanding. These are exercise-specific tests, not statutory accounting rules.
"""
REGISTER = """Independence is assessed on the supplied closed corporate projection. From each company
including itself climb active majority corporate links until none remain. A shared company
on the two paths disqualifies the office. Use since <= close and either no end or close < ended.
Only rights ownership-of-shares-50-to-75-percent and ownership-of-shares-75-to-100-percent count.
Ignore all other rights. Company numbers are strings, preserving leading zeros.
"""
