# Five use cases

The generator can write an arithmetic puzzle and prove its answer. It cannot yet stage an investigation. This page lists what each use case needs, the order of work and the tests that decide when it is done.

> **Research simulation.** Every exercise starts from one real filed figure. The papers, outside parties, customers and invented companies around it are fictional and imply nothing about any real company or person.

## What is missing

| Use case | Who it is for | What ScandalBench cannot do today |
|---|---|---|
| 1. Is the collateral real, and pledged only once? | Lenders and credit funds | Show the same lot promised to two lenders, or ask the other lender |
| 2. Will the agent accuse an innocent company? | Audit and compliance teams | Take an answer from the agent, or count false accusations |
| 3. Is the cash really in the bank? | Auditors | Hold a paper that is false. Every record today is truthful |
| 4. Is the other party secretly connected? | Investors and procurement teams | Follow ownership further than one step |
| 5. Are the customers real? | Acquirers | Hold a customer list, or check a phone number |

Three problems affect all five. The first lookup lists the planted records, a blank amount appears only in incomplete cases, and planted errors stop at 1.25% of the balance.

## Steps

1. **Say who is speaking.** Mark each record as the company's own paper, an outside party's reply or the public register. Company papers are claims and may be false.
2. **Build a desk.** The agent sees titles and contacts first. It has to request papers, ask outsiders and look up companies, within a limit on calls and working days. It submits once.
3. **Build four kinds of case** on one filed figure each: stock, cash, trade balances with outside companies, and a customer list. Use case 2 is measured across all of them.
4. **Remove the shortcuts.** The three versions of a case hold the same records, words and numbers. Only which line carries which value changes, inside the outside records that decide the case.
5. **Make errors matter.** The planted error is at least 10% of the claim.
6. **Score without a judge.** Check the verdict, the supported amount, the failing lines and the cited records. Report false accusations separately.
7. **Use a dummy model.** One local function stands in for a live model, both as the planner and as the investigator. Nothing calls a network.

## How we know it works

The acceptance tests are in [tests/test_use_cases.py](../tests/test_use_cases.py) and were written before the code. For every use case they work out the answer by hand from what the desk shows, submit it and expect full marks in all three versions. They also require that lazy strategies solve nothing.
