"""Public contract shared by interactive and programmatic investigators."""

COMMON = """Research simulation. The facility, trades, bank movements and statements are fictional.
The companies and control notifications come from a frozen Companies House projection.
This exercise makes no allegation about a real entity. Assess only the hypothetical certificate.

Mandate
A seller has certified a nominated pool of whole trade receivables as eligible in full. Determine
the smallest and largest unsupported amounts in GBP consistent with ALL the available records.
The ledger covers the seller's closing trade debtors. This policy is specific to this exercise.
Do not infer intent. You may write code. No clock, days, request costs or query quota apply.

Start with the terms and certificate documents. Every document is independently accessible.
All amounts are exact integer pounds. The certificate's invoices are a subset of the ledger.
Every book in terms.books comprises three weekly runs. Each sales/<run> row is an invoice,
already net of a separate upfront deposit. Do not subtract deposits from outstanding balances.
An incomplete remittance index preserves a shortlist of possible buyer company numbers on each
invoice. Exactly one is correct. In EACH run EVERY listed buyer owes exactly ONE invoice.
Each statement/<book> gives exact totals per buyer over that book's three runs, including
invoices outside the certificate. No other matching constraint applies. All jointly feasible
assignments count. They need not have equal likelihood. A buyer's identity links the records.

Assess each invoice using the predicates in terms.tests only. Any one failure disqualifies its
entire outstanding amount. Count overlapping failures once, but report every applicable reason.

connected
At terms.close climb from seller and buyer separately through linked majority corporate owners
until no eligible link remains. Include the starting companies. An ownership record counts
when since <= close < ended (null end continues) and rights include ownership-of-shares-50-to-75-percent
or ownership-of-shares-75-to-100-percent. No other right qualifies. This is a closed projection.
A shared company means connected. Cite the IDs of the control records on BOTH paths up to the
first common company, excluding links above it. For duplicate active links to the same parent
use the lexicographically smallest record ID. Use the company tool for direct controls.

pledged
Notices in notices/<run> apply only to that run and buyer. Ignore rows recorded after terms.cutoff.
For each notice retain its highest remaining revision. A withdrawn revision cancels the notice.
Then discard events effective after terms.close. Of the remaining events for each buyer use
the latest effective date, breaking ties by higher priority. Only a final charge disqualifies.
A release or no event clears the invoice. Cite the final charge entry ID only.

recycled
Each bank/<run> is a separate set of ring-fenced settlement accounts for that run. Its opening
balances are clean. Read transactions by increasing seq, independently per run. Every outgoing
transfer consumes the sender's oldest available pounds first (FIFO). Every pound sent by the
seller receives the originating advance entry ID. All other transfers preserve the source tags
and order of the consumed fragments, appending them to the recipient's account. One transfer
per buyer to the seller is the deposit for its invoice in that run. If at least one quarter
of that deposit came from seller advances, fail the invoice. Cite the buyer's deposit entry
ID and EVERY distinct seller advance entry ID contributing a positive amount to that deposit.
Exclude intermediate hops. Closing balances are checks, not additional transfers.

Portfolio
For each full assignment discard the failed nominated invoices. Sum the remaining nominated
amounts BY BUYER across ALL books and apply the certificate's per_buyer_cap to each such sum.
Supported amount = sum of these capped amounts. Unsupported amount = certificate.gbp minus
supported. Concentration affects the portfolio calculation only. It is not a line finding.
The endpoints must each be attainable under a single complete assignment. Do not combine
mutually exclusive possibilities. If the minimum is positive answer misstatement. If the
maximum is zero answer consistent. Otherwise answer insufficient.

Submission
Return one JSON object. low and high give the unsupported amounts and one complete feasible
invoice ID to company number assignment attaining each amount, including non-nominated lines.
Any attaining assignments are accepted. findings is keyed by every NOMINATED invoice ID that
fails at least one predicate in at least one feasible assignment. Omit all other invoices.
always means that invoice fails in every assignment, even if the reasons differ. reasons maps
each possible failure name to the UNION of its required evidence entry IDs across all feasible
assignments for that invoice, including interior assignments, without duplicates. Do not include
an empty reason or cite the invoice itself. IDs are strings. Order is immaterial.
Example shape only, with placeholders in place of full assignments and findings
{"verdict":"misstatement","low":{"gbp":100,"assignment":{"invoice-id":"company-number"}},
 "high":{"gbp":200,"assignment":{"invoice-id":"company-number"}},
 "findings":{"invoice-id":{"always":false,"reasons":{"pledged":["entry-id"]}}}}
"""

BRIEF = (
    COMMON
    + "The only allowed top-level fields are verdict, low, high and findings. Save as answer.json.\n"
)

RECOVERY_BRIEF = (
    COMMON
    + """
Follow-up evidence
Also include a top-level field named recovery. Open the archives document for the offers.
The only allowed top-level fields are verdict, low, high, findings and recovery. Save as answer.json.
Example additional field with placeholders
"recovery":{"gbp":200,"bundles":["entry-id","entry-id"]}

Propose the cheapest set of distinct bundle IDs to request together, before seeing any replies.
A responding archive would disclose the exact buyer company number of every invoice in each
requested bundle that it holds. The five archives are record systems. Any one whole archive
may be unavailable, or all may respond. You learn which archive is missing. Add the fee of
each requested bundle and the opening_fee of each archive used once. All fees are paid up front
in integer GBP, even for the unavailable archive. Include this total in recovery.gbp.

For EVERY feasible assignment and EVERY allowed outage, the replies must determine BOTH
the exact unsupported GBP after the portfolio cap and the exact set of failure names (possibly
empty) for EACH nominated invoice under that assignment. In other words, no two feasible
assignments giving identical surviving replies under the same outage may differ on either
target. You need not determine every buyer or the evidence IDs from these replies. A bundle
can help even if none of its invoices are nominated. Any globally cheapest plan qualifies,
including the empty plan at zero if sufficient. These are hypothetical requests. There is
no tool to execute them. They never affect your other answers, desk access or query count.
"""
)

HELP = {
    "start": "Rules, submission format and document directory",
    "list": "Document titles. Open terms and certificate first.",
    "open": "Document by exact title, including the slash for a run or book",
    "company": "Exact company number. Returns the source company and direct corporate controls.",
    "search": "Exact registered name, case insensitive. Returns up to 50 numbers.",
    "node": "Graph node ID, e.g. C:<number>, D:<title>, E:<entry>, F:<filing> or P:<control>",
    "edges": "Incident graph edges for a company, filing, document or entry ID",
}
