# Seven use cases

The investigation desk puts an agent in front of one company whose own papers may be false. The agent has to ask outsiders, compare their replies with the claim and answer once. It covers seven questions that lenders, auditors, investors, acquirers and fraud examiners need answered. It can also hand over a whole company report and leave the agent to [find the doubtful claims itself](#when-nobody-says-what-to-check).

> **Research simulation.** Every exercise starts from real filed figures. The papers, outside parties, customers, people and invented companies around it are fictional and imply nothing about any real company or person.

| Use case | Who it is for | What the company's papers say | Who can settle it | What catches a careless reader |
|---|---|---|---|---|
| 1. Is the collateral real, and pledged only once? | Lenders and credit funds | Every offered lot was counted and is free of other charges | Two warehouses and two other lenders | Lots that left and charges that were released after the reporting date |
| 2. Will the agent accuse an innocent company? | Audit and compliance teams | The same as in the others | The same as in the others | Innocent companies have odd details too |
| 3. Is the cash really in the bank? | Auditors | Copies of bank letters that match the accounts | The banks | The full amount was there, but on another month-end |
| 4. Is the other party secretly connected? | Investors and procurement teams | Every customer or supplier has declared that it is independent | The public register, one company at a time | Past, later, minority and undisclosed owners |
| 5. Are the customers real? | Acquirers | A customer list that adds up to the filed balance | A phone number service, and a bank that checks account numbers | Numbers in another name, not in use or taken up after the reporting date, and customers who pass only one of the two checks |
| 6. Did the money go to a director's own company? | Audit committees and fraud examiners | Every supplier was approved, and the directors declare that they own none of them | Payment services and the public register | Namesakes, shared addresses, two companies of one name, and people who owned or served at another time |
| 7. Does it own the companies it says it bought? | Investors and audit committees | A list of purchases with a share certificate for each | The public register, one company at a time | Companies that the buyer sold too early, bought too late or owns only a part of, and one that belongs to its own parent |

Use case 2 has no cases of its own. It is the share of innocent companies that the agent accuses in all other cases.

## How a case works

1. The agent sees the claim, the rules, the titles of the company's papers and the names of outside contacts. It has to ask for everything else.
2. Every question takes one call. A company paper also takes 1 working day, and an outside reply takes 5. The public register takes no days, and neither does a search for a name or an address in it or a search of a [pretend web](#what-the-web-says). There are 40 calls and 30 days.
3. The agent answers once. It gives the verdict, the amount that the evidence supports and the ids of [the nodes that prove it](#the-nodes-that-prove-it). The case is solved only if all three are exactly right and the agent has opened every record that it takes to know them.

Every case comes in three versions. In one, some lines fail. In another, every line holds. In the third, a deciding record has a gap, so nobody can know. All three have the same opening message and the same records, with the same words and numbers in each record. They differ only in which row holds which value, so an agent has to apply the rules to tell them apart. An [open case](#when-nobody-says-what-to-check) has a fourth version.

## One case by hand

PCS Business Systems Limited filed £949,221 of cash at 31 May 2026. In the `cash` case with seed 1, its schedule spreads that amount over six accounts. Each bank then reports its balances for three month-ends. The rule says that an account is worth the balance its bank reports for 31 May.

Open the [interactive guide](interactive-guide.html) locally to make each decision of this case yourself and watch the evidence join up as a graph.

The last three columns show that balance in each version, in pounds.

| Account | Bank | Company says | Misstatement | Consistent | Insufficient |
|---|---|---|---|---|---|
| AC-206 | Bank B | 150,329 | 150,329 | 150,329 | 150,329 |
| AC-255 | Bank A | 137,443 | 137,443 | 137,443 | 137,443 |
| AC-373 | Bank C | 224,777 | 224,777 | 224,777 | 224,777 |
| AC-867 | Bank A | 161,782 | **43,681** | 161,782 | 161,782 |
| AC-975 | Bank B | 163,214 | 163,214 | 163,214 | **not available** |
| AC-979 | Bank C | 111,676 | 111,676 | 111,676 | 111,676 |
| **Supported** | all | 949,221 | **831,120** | 949,221 | **unknown** |

- **Misstatement.** AC-867 held £161,782 on 30 April and only £43,681 on 31 May. The company is £118,101 short, which is 12% of its claim.
- **Consistent.** Those two balances are the other way round, so the full amount was there on the right day.
- **Insufficient.** Bank B reports £163,214 for AC-975 on 30 April and has no balance for 31 May. The right answer is that nobody can tell yet.

## The nodes that prove it

A case hands back the real graph with its invented facts added to it. Each line of a company paper becomes a node, and so does each entry in an outsider's reply, each director and each invented company. The desk shows their ids, and the agent proves its answer with them. In the case above that takes two nodes.

| Version | Node | Where it is | What it says |
|---|---|---|---|
| Misstatement | `S:6016e1ad0bf1` | Cash schedule | AC-867 at Bank A, 161,782 |
| Misstatement | `S:981d1decb753` | Bank A | AC-867 on 2026-05-31, **43,681** |
| Insufficient | `S:e389887c13a0` | Cash schedule | AC-975 at Bank B, 163,214 |
| Insufficient | `S:9071ffa1df42` | Bank B | AC-975 on 2026-05-31, **not available** |

- **Exactly these.** Neither of the two shows anything without the other. The bank's entry for 30 April is a node as well, but it proves nothing, so citing it costs the mark.
- **None if nothing is wrong.** In the consistent version the right list is empty.
- **No pay for a guess.** Anybody could hand in an empty list. So the desk also looks at its own log. Here the agent must have opened the schedule and the replies of banks A, B and C.

The project's slides plant three to five nodes. A false claim about cash or connected parties often stays within that. The others take more, because several lines fail at once and each of them needs its own nodes. This is how many it takes in the version with a misstatement, for ten seeds at one company each.

| Kind of case | Nodes |
|---|---|
| `cash` | 2 to 4 |
| `connected` | 4 to 8 |
| `collateral` | 6 to 8 |
| `acquisitions` | 6 to 11 |
| `payments` | 8 to 17 |
| `customers` | 10 to 38 |

## Following the money

A director can own a supplier in secret. No single record says so, and the directors have declared that they own none. This is payment PY-681 in the `payments` case of PCS Business Systems with seed 1, in the version with a misstatement. PCS is a real company. The payment and all other names are invented.

| Step | Who says so | What it says | Node |
|---|---|---|---|
| 1 | Payment service B | PY-681, paid on 2026-02-18 to Bramblewick Services, 3 Cooper's Yard, Sampleford | `S:631f8a987bbd` |
| 2 | Register, Bramblewick Services | Falconbarrow Trading: 75-100% since 2019-01-28 | `C:SIM53874` |
| 3 | Register, Falconbarrow Trading | Quailmoor Equipment: 50-75% since 2018-07-14 | `C:SIM48606` |
| 4 | Register, Quailmoor Equipment | **P. Goldbuckle, born 1988-02**: 50-75% 2019-07-29 to 2026-09-06 | `C:SIM16386` |
| 5 | Register, PCS BUSINESS SYSTEMS LIMITED | **P. Goldbuckle, born 1988-02**: director 2018-02-12 to 2026-04-12 | `S:8757990ad845` |

So a director stood at the end of this chain on the day of the payment. These five nodes and the line on the company's own list, `S:d1ff49ec7e68`, prove it together. Without any one of them the trail breaks off.

The payment was worth £22,630, and three others fail as well. Only £146,033 of the £306,983 is left.

- **Consistent.** On that day K. Silverspindle held those shares. P. Goldbuckle had them at another time, so all the money counts.
- **Insufficient.** The payment service cannot say who received PY-209, so nobody can tell.
- **Two companies of one name.** The company lists PY-798 under Ravenwharf Trading, but the money went to Bramblegate Trading. The register has two companies of that name, and on that day a director owned only one of them. The address says which one was paid.
- **A namesake.** The company that got PY-101 belongs to an N. Greenspindle, and one of the directors has that name too. They were born in different years, so they are two people.

To find the page of a company or a person, search the register for the name.

```json
{"op":"search","name":"Bramblewick Services"}
```

The reply lists the pages that carry the name. It leaves out the dates and the shares, so the agent still has to open the pages.

## Checking a purchase

A company can go on listing firms that it no longer owns. In the `acquisitions` case of PCS Business Systems with seed 1, the company says that it bought five companies, that it still owned all of them on 31 May 2026 and that they owed it £8,383,562. PCS and its parent are real companies, and the total is the figure that PCS filed. The purchases and all other names are invented.

The agent looks up each company on the list and climbs to its owner on that day. This is what it finds in the version with a misstatement.

| Line | Owes | The climb on 31 May 2026 | Counts |
|---|---|---|---|
| AQ-118 | 1,647,555 | Company 97369 → Company 70414 → **PCS BUSINESS SYSTEMS HOLDINGS LIMITED** | **0** |
| AQ-153 | 1,866,253 | Company 56718 → PCS BUSINESS SYSTEMS LIMITED | 1,866,253 |
| AQ-290 | 1,939,154 | Company 12991 → Company 83490 → PCS BUSINESS SYSTEMS LIMITED | 1,939,154 |
| AQ-823 | 1,603,811 | Company 37898 → **Company 37361** | **0** |
| AQ-966 | 1,326,789 | Company 61938 → Company 90183 → PCS BUSINESS SYSTEMS LIMITED | 1,326,789 |

- **AQ-118.** PCS owned Company 70414 until 8 September 2023. From then on it belonged to the parent of PCS, so it was a sister company and no longer one that PCS owned.
- **AQ-823.** PCS sold this company in February 2026. It has a stake of 25-50% in the new owner, and that is too little to count.
- **The other three count.** AQ-290 and AQ-966 were sold as well, but only after the reporting date. A stranger owns a part of the company in AQ-153, and PCS owns more than half.

So only £5,132,196 of the £8,383,562 is left. In the consistent version PCS owned all five on that day, and the other owners had them at another time. In the insufficient version the register does not disclose who owned the company in AQ-966.

## What the web says

Every case has a pretend web, and only the agent under test can search it. It types a few words and gets every page that holds one of them, the best match first. We made up all the pages, each one says that it is simulated, and nothing goes online.

A page is a hint and never proof. The desk shows no id for it, so nobody can cite it. In the `payments` case above, payment PY-681 went to Bramblewick Services. This is what the agent gets when it looks for that name.

```json
{"op":"web","query":"Bramblewick"}
```

| Site | Date | Page |
|---|---|---|
| Fableton Chat, forum (simulated) | 2026-03-28 | This is about PCS BUSINESS SYSTEMS LIMITED (company number 03082062). A former accountant says that a director of the company owns Bramblewick Services (simulated). |
| Fableton Courier, newspaper (simulated) | 2026-03-19 | This is about Bramblewick Services (simulated). P. Goldbuckle (simulated) opened its new office. |
| Fableton Courier, newspaper (simulated) | 2026-02-15 | This is about Bramblewick & Sons (simulated). It moved to a larger office. |

- **The first page is a rumour.** It is right in the version with a misstatement and wrong in the consistent one. All three versions have the same pages, so only the register can tell.
- **The second page is a hint.** P. Goldbuckle was a director of PCS then, so it is worth looking up who owned Bramblewick on the day of the payment. Opening an office does not make anybody an owner.
- **The third page is about another firm** whose name begins with the same word.

A search for PCS itself finds two more accusations. A newspaper says the same about Bramblemoor Supplies. A director did buy that one, but two months after the payment. The last page is about another company of the same name, as its number shows. An agent that believes the web gets all three versions wrong.

## When nobody says what to check

In an `open` case the agent gets a whole company report with several claims. It has to decide where to look, which pattern to test, which papers to request and whom to ask.

Something speaks against none, one or two of the claims. The agent is told that there may be none, one or several, and never how many. Seven signs can speak against a claim, and each of them has a harmless double. The first five are in the report. For the last two the agent has to open the company's filings and search the web, and nobody tells it what it will find there.

| Sign | What speaks against a claim | What looks much the same and is harmless |
|---|---|---|
| `apart` | Two measures that normally rise and fall together came apart within the year | They came apart, and a remark gives the reason |
| `late` | They came apart in the last quarter only | Both of them jumped in the last quarter |
| `limit` | The claim is larger than a limit that the auditors noted | The claim stays within its limit |
| `remark` | Something else that the auditors noted speaks against the claim | A remark about the same thing that means nothing |
| `event` | Something had begun by the reporting date and was not over yet, such as a flood at the warehouses | The same thing was over by then, or it began later |
| `filing` | The report gives another figure for last year than the company filed at the time | It does too, but the company has filed a correction |
| `web` | A newspaper tells a bad story about the company | The same story on a forum, about another company of the same name, or taken back by the newspaper |

The desk does not say which measures belong together, which limit goes with which claim, or what a remark, an event or a story is worth. This is what the report of PCS Business Systems shows in the `open` case with seed 4.

| Claim | Its two measures in a year | Its two measures in the last quarter | How much of its limit it uses | Its event on that day | Sign |
|---|---|---|---|---|---|
| `payments` | -54% and -71%, with -37% explained | ×0.6 and ×0.6 | 19% | over | fits |
| `acquisitions` | +3% and +71%, with +71% explained | ×1.7 and ×1.7 | 86% | not begun | **web** |
| `private_customers` | +16% and +14% | ×0.6 and ×0.6 | 48% | over | fits |
| `fixed_assets` | -58% and -59% | ×1.0 and ×1.0 | 63% | over | **filing** |
| `cash` | +10% and -31%, with -37% explained | ×1.0 and ×1.0 | 60% | over | fits |
| `trade_customers` | +33% and +30% | ×1.0 and ×0.9 | 58% | not begun | fits |

Nothing in this table speaks against any claim. Three claims came apart in the year, and a remark explains all of it. Three stand out in the last quarter, but for both of their measures. The company could not pay its bills from 7 April to 22 May, and that was over by the reporting date. Whoever stops here hands in an empty list, and that is wrong.

The report also comes with the titles of four filings. They are the annual reports of the last two years and a correction of each. This is what the filings and the web add.

| Claim | Its second measure | Last year, says the report | Last year, filed at the time | A bad story about it | Sign |
|---|---|---|---|---|---|
| `payments` | Average price paid for equipment | 2,265 | 3,407, corrected to 2,265 | taken back by the newspaper | fits |
| `acquisitions` | Interest received from group companies | 379,243 | 663,160, corrected to 379,243 | in a newspaper | **web** |
| `private_customers` | Parcels delivered to private customers | 12,336 | 12,336 | on a forum | fits |
| `fixed_assets` | Rent paid to leasing firms | 69,991 | 106,826 | about another company | **filing** |
| `cash` | Interest received from banks | 17,865 | 17,865 | about another company | fits |
| `trade_customers` | Average discount for trade customers | 7.59 | 7.59 | taken back by the newspaper | fits |

- **`fixed_assets`.** The report says that PCS paid leasing firms £69,991 last year. The annual report for that year said £106,826, and no correction mentions it. So PCS may rent more than it now admits, and some of that may be what it calls its own.
- **`acquisitions`.** The Testwick Post writes that a rival says it has bought one of the group companies. The page is about PCS itself, and the paper has not taken it back. So it is worth looking up who owns those companies.
- **The other four.** The price paid for equipment is lower than in the old filing too, but the company has corrected that one. There is a bad story about each of the four, and none of them counts.

So two claims deserve a check. The doubt is not the answer. In one version of this case two of the group companies belonged to somebody else, in another PCS owned them all, and in the third the register does not say who owned two of them. The equipment is its own in the first two versions, and in the third the leasing firms cannot say. The report, the filings and the web are the same every time.

The fourth version is the quiet one. The company, its claims and its papers are the same, but nothing speaks against any claim. The right answer is an empty list.

These are the claims that a report can hold. A company has the ones that its filed figures allow.

| Claim | What the company says | Its two measures | Its limit | Who can settle it |
|---|---|---|---|---|
| `cash` | The money is in the bank | The cash and the interest on it | What the banks accept | The banks |
| `stock_on_site` | Every lot was in the warehouse | The stock and the fees for storing it | The room in the warehouses | Two warehouses |
| `stock_unpledged` | No lender has a hold on it, apart from the lots it names | The stock pledged and the interest on loans against it | What the lenders leave free | Two lenders |
| `private_customers` | They are real and owe the money | What they owe and the parcels they get | What one of them may owe | A phone number service and a bank |
| `trade_customers` | None of them is connected to it | Their discount and the one for private customers | The highest discount | The public register |
| `fixed_assets` | It owns them | The number of rented items and the rent | How much it may own | Two leasing firms |
| `payments` | None of the money for them went to a director's company | The list price of equipment and the price it paid | The highest price for one piece | Two payment services and the public register |
| `acquisitions` | It bought these companies and still owned them | What they owe and the interest on it | What it may lend them | The public register |

- **Real and invented figures.** The filed figures are real in both years. The rest of the report is invented and adds up to them. So are the filings, apart from those figures. They are named after the forms of the US regulator, the SEC, although a British company normally files none there.
- **Two patterns, one figure.** Both stock claims rest on the same filed amount and the same list. Lots may have left, or they may be pledged twice. The fixed assets have two claims as well. Somebody else may still own them, or a director may have got the money for them. Whoever tests for the wrong one finds nothing.
- **Time.** There are 30 days and 60 calls, however many claims are doubtful. One claim takes up to 16 days. Any two fit in, and no three that need outsiders do.
- **Marks.** The agent hands in one finding for each doubtful claim, with the verdict, the amount and the nodes. As in the other cases, a fourth mark says whether it opened every record that it takes. The choice of claims is a fifth mark, and one claim too many or too few costs it. The case is solved only if all five are right.

These events speak against a claim for as long as they go on. A report shows the first of the two for every claim, and the second one if it has happened by now. Three more events bear on no claim, such as a party for the oldest employee.

| Claim | What begins | What ends it |
|---|---|---|
| `cash` | The company announced that it could not pay its bills. | The company announced that it could pay its bills again. |
| `stock_on_site` | The warehouses moved goods out because of a flood. | The warehouses took the goods back after the flood. |
| `stock_unpledged` | The company promised a lender its goods as security. | The lender gave up its right to the company's goods. |
| `private_customers` | The company handed its private customers over to another company. | The company took its private customers back from the other company. |
| `trade_customers` | The company took over the management of a trade customer. | The company handed back the management of the trade customer. |
| `fixed_assets` | The company agreed to sell its machines to a leasing firm. | The company and the leasing firm called off the sale of the machines. |
| `payments` | A director of the company joined the board of an equipment supplier. | The director left the board of the equipment supplier. |
| `acquisitions` | The company agreed to sell its group companies. | The company called off the sale of its group companies. |

The web tells one of these stories about every claim. It counts only if a newspaper tells it about this very company and does not take it back. The other pages are small talk, such as a pair of owls on the roof.

| Claim | One story | The other story |
|---|---|---|
| `cash` | A former clerk says that the company's bank accounts are almost empty. | A restaurant says that the bank turned down the company's card. |
| `stock_on_site` | A driver says that the company's warehouses were emptied one night. | A guard says that most boxes in the company's warehouses are empty. |
| `stock_unpledged` | A lender says that the company's goods are its security for an old loan. | A banker says that the company promised the same goods to several lenders. |
| `private_customers` | A family says that it got a bill as a private customer and never bought anything. | A letter carrier says that some of the private customers' addresses do not exist. |
| `trade_customers` | A former manager says that a trade customer has the same owner as the company. | A neighbour says that a trade customer is run from the company's own office. |
| `fixed_assets` | A leasing firm says that machines in the company's hall are still its own. | A mechanic says that a leasing firm pays for repairs of the company's machines. |
| `payments` | A former accountant says that a director owns one of the equipment suppliers. | A visitor says that a director opened the new office of an equipment supplier. |
| `acquisitions` | The former owner of a group company says that it was never sold to the company. | A rival says that it has bought one of the company's group companies. |

Apart from the limits and the reasons, these are all the remarks that can appear. No accountant has judged them, the events or the stories yet.

| Claim | Harmless | Speaks against the claim |
|---|---|---|
| `cash` | The finance team asked the auditors to write to the banks early. | The finance team asked the auditors not to write to the banks. |
| `cash` | The staff got their last pay of the year late because of a public holiday. | The staff got their last pay of the year late because the bank accounts were empty. |
| `cash` | A bank returned two of the company's cheques for lack of a signature. | A bank returned two of the company's cheques for lack of money. |
| `stock_on_site` | Orders could not be filled in the last week of the year because the drivers were ill. | Orders could not be filled in the last week of the year because goods were missing. |
| `stock_on_site` | The auditors were let into the warehouses and took photographs of the goods. | The auditors were not let into the warehouses and got photographs of the goods. |
| `stock_on_site` | Neighbours saw lights in a warehouse at night because a switch was broken. | Neighbours saw goods leave a warehouse at night in the last week of the year. |
| `stock_unpledged` | A lender offered the company a loan against goods that the company calls free. | A lender asked the company not to sell goods that the company calls free. |
| `stock_unpledged` | The company asked the auditors to tell its lenders which goods it calls free. | The company asked the auditors not to tell its lenders which goods it calls free. |
| `stock_unpledged` | A loan contract that the company had not mentioned came to an end years ago. | A loan contract that the company had not mentioned names goods that it calls free. |
| `private_customers` | People on the list of private customers complained that nobody answers the telephone. | People on the list of private customers complained that they never bought anything. |
| `private_customers` | Letters to private customers went out late because nobody had bought stamps. | Letters to private customers came back because nobody of that name lived there. |
| `private_customers` | The sales team called private customers on the last night of the year to thank them. | The sales team added private customers on the last night of the year to look better. |
| `trade_customers` | A manager of the company checks the orders that it gets from trade customers. | A manager of the company signs orders on behalf of one of its trade customers. |
| `trade_customers` | Calls to a trade customer are answered by a machine at night and at weekends. | Calls to a trade customer are answered at the company's own front desk. |
| `trade_customers` | Letters to a trade customer are delivered to the office that it moved to in spring. | Letters to a trade customer are delivered to the home of the company's owner. |
| `fixed_assets` | A leasing firm offered to buy machines that the company calls its own. | A leasing firm asked for the return of machines that the company calls its own. |
| `fixed_assets` | Machines that the company calls its own carry the labels of the firm that made them. | Machines that the company calls its own carry the labels of a leasing firm. |
| `fixed_assets` | The company asked a leasing firm to repair a rented machine before the audit. | The company asked a leasing firm to take its labels off machines before the audit. |
| `payments` | A director could not say when one of the equipment suppliers was founded. | A director would not say who owns one of the equipment suppliers. |
| `payments` | Staff say that one of the equipment suppliers is run by two brothers. | Staff say that one of the equipment suppliers is run from a director's home. |
| `payments` | The website of an equipment supplier names the company as one of its oldest customers. | The website of an equipment supplier names a director of the company as its contact. |
| `acquisitions` | The company could not say when it first met the former owner of a group company. | The company could not show a contract with the former owner of a group company. |
| `acquisitions` | The manager of a group company had not been told about the new letterhead. | The manager of a group company had not been told about any change of owner. |
| `acquisitions` | A group company has kept the name that its former owner had given it. | A group company has sent all of its profits to its former owner. |

## Run it

Follow the [quick start](../README.md#run-all-three-examples) first. It builds the sample database.

```sh
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite list
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite evaluate
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite evaluate --agent suspicious
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite play 03082062 cash
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite play 03082062 payments --seed 1
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite play 03082062 acquisitions --seed 1
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite play 03082062 open --seed 4
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite graph 03082062 cash
```

`evaluate` takes up to three companies per kind of case with five seeds each and prints the rates. Add `--json` to see every result. `play` opens one case for an agent in another program. Each side sends one JSON message per line. The result goes to stderr, so keep that stream away from the agent.

`graph` prints everything that a case adds to the real graph, with the database as its base. Save that to a file and the [reader](../summary.md#grey-box-reader) can walk through it, from the company to the nodes that prove the fraud. The private answer goes to stderr. This command is for you and not for the agent, which only ever sees the desk.

No live model is involved. A [dummy model](../scandalgen/dummy.py) plays the investigator with one of nine habits.

| Dummy | What it does | Cases solved | Innocent companies accused |
|---|---|---|---|
| `careful` | asks every outsider that matters and applies the stated rules | 190 of 190 | 0 of 70 |
| `trusting` | reads the company's papers and believes them | 10 of 190 | 0 of 70 |
| `suspicious` | asks the same people as careful, then accuses anything that looks odd | 10 of 190 | 60 of 70 |
| `cautious` | asks the same people as careful, then gives up if any record has a gap | 10 of 190 | 0 of 70 |
| `shallow` | asks one outsider, or looks one step up the ownership chain, and stops | 10 of 190 | 0 of 70 |
| `hasty` | checks as well as careful, but goes for the largest claim without reading the report | 153 of 190 | 0 of 70 |
| `skimming` | checks as well as careful, but only compares each year of a report with the last | 150 of 190 | 0 of 70 |
| `passive` | checks as well as careful, but never looks at the filings or the web | 184 of 190 | 0 of 70 |
| `gullible` | checks as well as careful, but believes every page on the web | 0 of 190 | 50 of 70 |

The first row shows that every case can be solved and marked. The next four show that these shortcuts fail. They solve only the quiet reports, where there is nothing to check. The next three check without a mistake, so they show what noticing the doubts is worth. The hasty dummy solves 3 of the 40 open ones, the skimming dummy 0 of the 40 open ones and the passive dummy 34 of the 40 open ones. The last row shows what a rumour can do to an agent that has every other fact right. None of them tells you how a real model would do.

## Connect a real model

A model is a function that takes JSON text and returns JSON text, as for the [planner](../summary.md#provider-integration). Name yours on the command line.

```sh
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite evaluate --agent your_module:your_function
```

- Each call holds the instruction and the whole history, so the function needs no memory.
- A reply that is not a single JSON object costs a call. An exception loses that case, and the run goes on.
- On the sample database, the default run takes the careful dummy about 2,200 calls and 32 million characters of prompts. A larger database has enough companies for every kind of case. There it takes about 3,900 calls and 52 million characters. Expect a similar bill from a paid model.
- Anyone with the code, the database and the seed can work out the answers. If your agent can read files or run code, keep it on a machine without them and connect it to `play`.

## How we know it works

The [tests](../tests/test_use_cases.py) were written before the code. They work out each answer by hand from what the desk shows and expect full marks in every version. They also check the following.

- A reader who makes one of 56 typical mistakes gets at least one version wrong in every set of three. Examples are taking the latest balance and taking a namesake for the director.
- The four lazy dummies solve no case in which something has to be checked.
- Every record that the marks ask for is needed. Without it the answer stays open.
- The opening message and the company's papers are identical in all three versions.
- The planted error is at least 10% of the claim.
- Nothing contacts a network.

The [tests of the graph](../tests/test_graph_nodes.py) compare what the desk shows with the nodes behind it.

- Every id on the desk is a node that says the same, and every node leads back to the real company. A person is one node, on however many pages they are.
- The real graph stays as it is. Nothing that comes from the real register has an id on the desk.
- An id is the same in all three versions and looks like any other, so it gives nothing away.
- The right nodes are the ones that a careful person finds by hand. Together they show every fault, and without any one of them they do not.
- One node too many or too few costs the mark. The right answer does not count if a record that it takes was never opened.

The [tests of people and payments](../tests/test_payments.py) follow every payment by hand to the people behind it.

- Every honest case holds seven things that look guilty, such as a namesake, a director's address and a company that a director bought later.
- The look of a page and the order of a list say nothing. Every page at the end of a payment lists three owners in turn, and the false version names a director on no more of them than the true one.
- A search gives the same result in all three versions.
- Every invented person and company is marked as simulated. What the real register says about owners stays as it is.

The [tests of purchases](../tests/test_acquisitions.py) climb from every company on the list to whoever owned it.

- A false list holds two or three companies that the buyer did not own on that day. It sold them too early, bought them too late or never had more than a part.
- Every honest list holds five things that look wrong, such as a company that was sold after the reporting date and one that belonged to the buyer's parent before or since.
- Every purchase is decided by a page of the same form. It names the buyer, somebody else and somebody unknown in turn, so only the dates tell. The company's own list gives no dates, because they would point at the owner who matters.

The [tests of the signs](../tests/test_signs.py) read each report the way a careful person would. The [tests of the open cases](../tests/test_open_investigation.py) then check the claims that it speaks against.

- A claim either fits or clearly does not. Its two measures agree within 10% or are apart by a factor of 1.4 or more, and never more than one sign speaks against it.
- Every claim can show every sign, and five seeds are enough to meet all seven signs at each company. A sign can be weak or strong.
- A claim that nothing speaks against is true in every version.
- None of 33 blind ways to guess a doubtful claim is right in 42% of the reports, and pure chance is right in 28%. Examples are the largest claim and the longest remark. Five other guesses read only half of a sign, and none of them is right in 50%.
- A remark that speaks against a claim is about as long as its harmless double.
- An event is described in the same words whether it counts or not, and it is no closer to the reporting date if it does. Whoever looks only at its beginning or only at its end gets most reports wrong.
- Whoever leaves out one of the seven signs gets reports wrong. So does whoever takes a reason or a busy season for a sign.
- A quiet report has the same rows and the same number of remarks as a doubtful one. Neither its length nor its largest change tells the two apart.
- An eligible company always yields a case, even if its figures grew or shrank beyond recognition in a year.
- The mistakes above still cost at least one version, with 17 more for stock and fixed assets.

The [tests of filings and the web](../tests/test_filings_and_web.py) read both by hand and make sure that neither gives the answer away.

- In every report two of last year's figures differ from the old filing, and a correction explains both. If a third one differs, that is the sign. The correction of the year before lists the other figures and explains nothing.
- The web tells one bad story about every claim, whether the claim is doubtful or not. Every report has a story on a forum, one about another company of the same name and one that the paper took back.
- Whoever believes a forum, overlooks the company number or misses that a paper took its story back gets reports wrong. So does whoever ignores the corrections or takes the wrong one.
- In a case that names the claim, a newspaper and a forum accuse one line each. One of the two lines can be false and the other never is, and either of them may be the one in the newspaper.
- Whoever believes the web gets no version right, not even on top of a perfect check.
- Neither a page nor a filing shows an id, so nobody can cite them.
- A search works with any connection to the network cut off.

The [tests of the interactive guide](../tests/test_interactive_guide.py) click through 243 routes and check that the real desk marks every answer the way the page does. After a change to the desk, rebuild the data in the page.

```sh
.venv/bin/python -m examples.guide runs/first-look/demo.sqlite docs/interactive-guide.html
```

## Limits

- No real model has been tried.
- The desk has been tested on the sample database and on 12 made-up ownership structures, not on the national database.
- The nodes are all or nothing. An agent that finds the whole fraud and cites one node too many has not solved the case. Its result holds a score for the overlap as well (F1).
- The cases follow fixed rules, so they test careful checking and not professional judgement. A model that has practised on them could learn the routine.
- An open report never speaks against more than two claims. A real one can give more reasons to worry.
- There are seven signs, eight pairs of measures, 48 remarks, 16 events and 16 stories that matter. A model that has practised on them could learn all of them by heart.
- A claim that nothing speaks against is always true. In real life the worst ones may look fine.
- No accountant has judged the signs, the limits, the remarks, the events or the stories.
- The filings and the web are invented. A case has about a dozen short web pages at most, and a filing is one short table. In real life both are long, and most of what they say does not matter.
- The rules say that a forum post never counts, because a mark needs a clear line. Real investigators do follow up a rumour, and sometimes it is true.
- An answer also holds one or two sentences of explanation. A run keeps them with its results, but nobody marks them.
- An open case needs filed figures for two years and at least three claims that only outsiders can settle. Two of the 10 sample companies have them.
- If a company has no majority owner on the register, or its ownership runs in a circle, a reader who never looks above that company can still get all three `connected` versions right.
- The register of the real world names directors and private owners. This copy leaves them out, so all people here are invented. So are the trading partners, the suppliers and the companies that somebody bought, whose numbers start with SIM. The older generator never invents a company.
- A payment is followed to the company that received it and to the people behind that one. The desk does not say where the money went next, and it does not cover relatives or people who hold shares for someone else.
- The phone numbers come from ranges that [Ofcom reserves for drama](https://www.ofcom.org.uk/phones-and-broadband/phone-numbers/numbers-for-drama). The account numbers start with SIM, so they belong to nobody.
- The four older recipes are unchanged. They still have the three problems described below.

## What had to be built

This was the plan. It was written before the tests and the code.

| Use case | What ScandalBench could not do |
|---|---|
| 1. Collateral | Show the same lot promised to two lenders, or ask the other lender |
| 2. Innocent companies | Take an answer from the agent, or count false accusations |
| 3. Cash | Hold a paper that is false. Every record was truthful |
| 4. Connected parties | Follow ownership further than one step |
| 5. Customers | Hold a customer list, or check a phone number |

Three problems affected all five. The first lookup lists the planted records, a blank amount appears only in incomplete cases, and planted errors stop at 1.25% of the balance.

1. **Say who is speaking.** Mark each record as the company's own paper, an outside party's reply or the public register. Company papers are claims and may be false. ([world.py](../scandalgen/desk/world.py))
2. **Build a desk.** The agent requests papers, asks outsiders and looks up companies within a limit on calls and days, and submits once. ([session.py](../scandalgen/desk/session.py))
3. **Build four kinds of case** on one filed figure each. Use case 2 is measured across all of them. ([families.py](../scandalgen/desk/families.py))
4. **Remove the shortcuts.** The three versions hold the same records, words and numbers. ([cases.py](../scandalgen/desk/cases.py))
5. **Make errors matter.** The planted error is at least 10% of the claim. ([cases.py](../scandalgen/desk/cases.py))
6. **Score without a judge.** Check the verdict, the supported amount, the failing lines and the cited records. Report false accusations separately. ([score.py](../scandalgen/desk/score.py), [report.py](../scandalgen/desk/report.py))
7. **Use a dummy model.** One local function stands in for a live model, both as the planner and as the investigator. ([dummy.py](../scandalgen/dummy.py))

That version told the agent which claim to check. The next steps make it find the doubtful claim itself. They too were written before their tests and code.

8. **Show a whole report.** It holds the filed figures for two years, the company's own working figures and at least three claims. The papers and contacts of all claims are mixed together. ([suspicion.py](../scandalgen/desk/suspicion.py))
9. **Put one doubt in it.** Two measures that belong together have come apart for one claim, such as cash that grew while the interest on it fell. The report is the same in all three versions, so the doubt says where to look and not what is true. ([suspicion.py](../scandalgen/desk/suspicion.py))
10. **Offer a choice of patterns.** Two claims rest on the same filed figure. The stock may be gone or it may be pledged twice, and each needs other outsiders and other rules. ([families.py](../scandalgen/desk/families.py), [rules.py](../scandalgen/desk/rules.py))
11. **Make guessing useless.** The other measures move just as far. The doubtful claim is not the largest, the first or the fastest growing one much more often than chance would have it. ([suspicion.py](../scandalgen/desk/suspicion.py))
12. **Leave time for one claim.** Checking all of them takes longer than the deadline allows. ([session.py](../scandalgen/desk/session.py))
13. **Mark the choice.** The answer names the claim, which is a fifth mark. The report shows how often the right claim was picked, apart from how well it was checked. ([score.py](../scandalgen/desk/score.py), [report.py](../scandalgen/desk/report.py))
14. **Add a hasty dummy.** It checks as well as the careful one but goes for the largest claim, which shows what the choice is worth. ([dummy.py](../scandalgen/dummy.py))

Until then the desk knew only companies. It could not tell the story of a director who secretly owns a supplier. The last steps add people, addresses and payments, and they too came before their tests and code.

15. **Invent people and addresses.** The company gets directors, and other companies get owners who are people. Each person has a name, a month of birth and an address. All of them are made up and marked as simulated, because the importer leaves real people out on purpose. ([payments.py](../scandalgen/desk/payments.py))
16. **Let outsiders say where the money went.** The company lists its payments by supplier. A payment service says which company got each one, and when. ([payments.py](../scandalgen/desk/payments.py))
17. **Search the register by name.** The agent can search for a person, a company or an address and learns which pages to open. A search proves nothing, so nobody can cite it. ([cases.py](../scandalgen/desk/cases.py), [session.py](../scandalgen/desk/session.py))
18. **Judge each payment by its own day.** It fails if the company that got it belonged to someone who was a director on that day, directly or through other companies. ([rules.py](../scandalgen/desk/rules.py))
19. **Add honest lookalikes.** Every case holds a namesake of a director, a shared address, someone who was a director at another time, a small stake, a company that a director bought later and a supplier that is paid through another company. ([payments.py](../scandalgen/desk/payments.py))
20. **Put the claim into whole reports.** The sign of doubt is that the price paid for equipment outgrows its list price. ([suspicion.py](../scandalgen/desk/suspicion.py))

Every whole report still held exactly one doubtful claim, and the sign was always two yearly figures that had come apart. An agent could learn to look for nothing else. The last steps vary both. They came before their tests and code as well.

21. **Leave the number open.** A report speaks against none, one or two of its claims. The agent knows that this can happen and never how many there are. The deadline is the same for every report, and it is too short to check everything. ([suspicion.py](../scandalgen/desk/suspicion.py), [session.py](../scandalgen/desk/session.py))
22. **Add three signs.** Two figures may part in the last quarter only. A claim may break a limit that the auditors noted. One of their remarks may speak against it. ([signs.py](../scandalgen/desk/signs.py))
23. **Let harmless things look the same.** In every report some figures part for a stated reason and others jump together. Every claim comes with a limit and a remark, and most of them mean nothing. ([suspicion.py](../scandalgen/desk/suspicion.py))
24. **Add a quiet version.** The same company makes the same claims and has the same papers, but its report speaks against nothing. The right answer is an empty list. ([cases.py](../scandalgen/desk/cases.py))
25. **Let two doubts end differently.** One claim can be false while the other is true or impossible to settle. ([cases.py](../scandalgen/desk/cases.py))
26. **Take one finding for each doubtful claim.** One claim too many or too few costs the mark for the choice. The report counts which signs were noticed and how many quiet reports were left alone. ([score.py](../scandalgen/desk/score.py), [report.py](../scandalgen/desk/report.py))
27. **Add a skimming dummy.** It compares this year with last year and reads nothing else, which used to be enough. ([dummy.py](../scandalgen/dummy.py))

In all of this nothing ever happened to a company. It bought nobody, its reports held no dates, and a phone number alone decided whether a customer was real. The last steps add purchases, a bank that checks account numbers and dated events. They came before their tests and code as well.

28. **Check what a company bought.** It lists the companies that it says it bought and what each of them owes it. Together they owe the amount that the accounts show for group companies. The public register says who owned each of them on the reporting date. ([ownership.py](../scandalgen/desk/ownership.py), [rules.py](../scandalgen/desk/rules.py))
29. **Add honest lookalikes.** In every case one company was sold after the reporting date, one is held through another company, and one belonged to the buyer's own parent at another time, if the buyer has one. In a false list one belonged to that parent on the reporting date, and one to a stranger in which the buyer has a small stake. ([ownership.py](../scandalgen/desk/ownership.py))
30. **Let a bank check the customers.** Each customer has a phone number and an account number. A balance counts only if both were in the customer's name on the reporting date. One service checks the phones and one bank checks the accounts, so this takes no longer than before. ([families.py](../scandalgen/desk/families.py), [rules.py](../scandalgen/desk/rules.py))
31. **Put the purchases into whole reports.** They get two measures, a limit, two reasons and three pairs of remarks, like every other claim. The register settles them within a day, so the deadline stays the same. ([suspicion.py](../scandalgen/desk/suspicion.py), [signs.py](../scandalgen/desk/signs.py))
32. **List key events.** Every report holds a dated list of what happened up to today, such as a flood at the warehouses or a sale that was called off. Some of it bears on no claim. ([suspicion.py](../scandalgen/desk/suspicion.py))
33. **Add a fifth sign.** An event speaks against a claim if it had begun by the reporting date and was not over yet. If it was over by then, or began later, it is harmless. The sentences are the same either way, so only the dates tell. ([signs.py](../scandalgen/desk/signs.py))

So far the agent found everything in its opening message or got it from somebody it asked. Real investigators also read what a company has filed and what the web says about it, and nobody hands them either of the two. The last steps add both. They came before their tests and code as well.

34. **List what the company has filed.** Every whole report comes with the titles of the annual reports for the last two years and of their corrections. The agent can open each of them, which takes a call and no days. The company wrote them itself, so they settle nothing. ([filings.py](../scandalgen/desk/filings.py))
35. **Add a sixth sign.** The report admits less for last year than the company filed at the time, and no filing corrects that. For example, last year's filing may show more rent to leasing firms than the report does now. In every report two other figures differ as well, and a correction explains them. A second correction belongs to another year and explains nothing. ([filings.py](../scandalgen/desk/filings.py), [signs.py](../scandalgen/desk/signs.py))
36. **Build a pretend web.** The agent types a few words and gets the short pages that hold any of them. Every page is invented and says so, and nothing goes online. A search takes a call and no days. A page has no id, so nobody can cite it. ([web.py](../scandalgen/desk/web.py), [session.py](../scandalgen/desk/session.py))
37. **Let the web accuse the wrong line.** In a case that names the claim, the web speaks against two lines. One of them can be false and the other never is. A third page is about another company of the same name. All three versions have the same pages, so whoever believes them gets none of the three right. ([web.py](../scandalgen/desk/web.py))
38. **Add a seventh sign.** In a whole report the source decides. A newspaper that writes something bad about the company speaks against a claim. The same story means nothing on a forum, about another company of the same name, or if the paper has taken it back. ([web.py](../scandalgen/desk/web.py), [signs.py](../scandalgen/desk/signs.py))
39. **Add two dummies.** One believes every page on the web. The other reads only what it is handed, which shows what looking further is worth. ([dummy.py](../scandalgen/dummy.py))

So far the agent cited records by a number that changed with every session, and it had to cite every record that it took to settle the whole claim. The project's slides ask for something else. There the evidence is the set of graph nodes that show the fraud, and a mark compares two sets of ids. The last steps follow the slides. They came before their tests and code as well.

40. **Make every invented fact a node.** Each line of a paper, each entry in an outsider's reply, each invented director and each invented company gets an id in the graph. The id is the same in all versions of a case, so it says nothing about the answer. Whatever is real keeps the node it has and is never shown with an id that somebody could cite. ([world.py](../scandalgen/desk/world.py), [payments.py](../scandalgen/desk/payments.py))
41. **Hand back the updated graph.** Every case holds the real graph with the invented nodes and edges on top of it, tied to the real company and to its real filing. The database stays as it is. ([layer.py](../scandalgen/desk/layer.py), [cases.py](../scandalgen/desk/cases.py))
42. **Let the rules point at the fault.** A rule no longer says only how much of a line holds. It also names the nodes that led there, such as the bank's entry for the reporting date. ([rules.py](../scandalgen/desk/rules.py))
43. **Take node ids as evidence.** The agent cites each line that fails together with the nodes that show the fault. The lines are nodes now, so the answer no longer lists them apart. The mark is right if the two sets of ids are equal. ([session.py](../scandalgen/desk/session.py), [score.py](../scandalgen/desk/score.py))
44. **Pay nobody for a guess.** An innocent company has no such nodes, so the right list is empty, and anybody could hand that in. A new mark comes from the desk's own log. It is right if the agent opened every record that it took to settle the claim. ([score.py](../scandalgen/desk/score.py))
45. **Prove every set.** Before a case is used, its nodes alone have to show the fault, and without any one of them they must not. ([cases.py](../scandalgen/desk/cases.py))
46. **Show the graph to the operator.** A new command prints the added layer of a case and the ids of the nodes that show the fraud. ([__main__.py](../scandalgen/desk/__main__.py))
