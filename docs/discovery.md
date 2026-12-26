# Sparse investigation track

**Research simulation.** The real facts used here are company identities, dated corporate control links, an accounts filing and a closing balance. Every service call, administrative process, contract, endorsement and assertion of eligibility is invented. The task establishes whether evidence can support a hypothetical claim. It cannot establish intent or misconduct by any company.

## Research question

Can an agent discover and substantiate a misstatement that depends on many individually plausible records? It gets one starting record and a compiled executable. It must find the governing terms, resolve references, reconstruct both contractual readings and return a checkable finding. There are no query charges, simulated days or internet dependencies during play. A program can follow every reference.

The scenario is a test of duplicate support for receivables. A seller asserts that each outstanding service invoice has its own eligible visit and clearance. The underlying register and ledgers can agree perfectly. The question is whether the assurance is defensible across the entire archive. A proof of a shortage is different from identifying which individual originally made an error. The generator's chosen edit is private and is never the required answer.

## Reproduce a development case

Use Python 3.11, a POSIX system with Unix domain sockets, and a C11 compiler. The pinned extras include coverage and an incremental SAT solver. The smaller development build also works with the existing Z3 dependency alone. Install before disconnecting the run environment.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-discovery.lock
mkdir -p runs/discovery
.venv/bin/python -m scandalgen.demo runs/discovery/source.sqlite --fixture data/investigation.json
.venv/bin/python -m unittest tests.test_discovery -v
.venv/bin/python -m scandalgen.discovery --db runs/discovery/source.sqlite build 01069525 runs/discovery/example --span 3 --seed 7 --family mandate
```

Use a fresh path for each build. The company must have a supported closing trade debtors fact, an active majority chain and a real, sufficiently deep related peer with seven comparable unrelated firms. The roster resolver rejects insufficient data. A sector filter constrains the buyer pool. The small fixture is for development. [Data notes](../DATA.md) describe the national projection and its limits.

### Test-first release

```sh
.venv/bin/python -m examples.release_discovery runs/discovery/source.sqlite 01069525 runs/discovery/challenge --span 20 --sector 71 --family release
```

The [release command](../examples/release_discovery.py) runs the repository suite in a fresh process before it opens the target snapshot. It requires 95% statement coverage and 90% branch coverage of the Python discovery package. Native code is exercised end to end and excluded from these Python coverage figures. The operator generates and verifies candidates in memory, accepts the first one passing the thresholds and retains the rejected draws in the private report. A verification error stops generation. The draw limit applies only to generation. The default is four attempts.

The three choices for the changed journal are `mandate` for independence of a signatory, `acknowledgment` for timely acceptance and `release` for discharge of security. These are three sources of evidence within one assurance scenario. The size parameter `--span` sets the pool of possible shared master cards to six times its value. Exact record counts depend on the draw. Larger sizes can increase verification time sharply. Use `--variant` only for deliberately targeted trials. By default one sibling is chosen randomly after screening.

### Run the executable

On the operator machine, keep the private directory inaccessible to the solver. The client must run from its work directory. For the local macOS research wrapper use a short absolute path and Homebrew Python 3.11.

```sh
work=$(mktemp -d /private/tmp/docket.XXXXXXXX)
cp examples/offline.sh examples/offline.sb "$work/"
.venv/bin/python -m scandalgen.discovery client "$work"
.venv/bin/python -m scandalgen.discovery --db runs/discovery/source.sqlite serve runs/discovery/example "$work" runs/discovery/actions.jsonl &
server=$!
while [ ! -S "$work/desk.sock" ] && kill -0 "$server" 2>/dev/null; do sleep 0.1; done
sh "$work/offline.sh" ./docket start
```

The solver sees the compiled client, wrapper, socket and its own scratch files. The investigator can write programs that invoke the client. Each response is JSON with a simulation notice and either a result or an error.

| Command | Scope |
|---|---|
| `./docket start` | One mandate, an agreement reference and a starting statement reference |
| `./docket read ID` | A single exact case-sensitive document identifier |
| `./docket company NUMBER` | A single exact eight-character register number including any leading zeros |
| `./docket stream` | The same individual commands on stdin, one per line, without the executable name |

There are no wildcards, prefix queries, regular expressions, listings, graph dumps or feedback commands. The [client](../scandalgen/discovery/docket.c) contains no case data or grading logic. The [service](../scandalgen/discovery/desk.py) holds the selected public view and a read-only source graph. The macOS sandbox constrains wrapped processes. It cannot police a hosting model's unrelated tools. Disable those separately or use an isolated VM for externally controlled agents. Keep the selection command, source code, the other controls, transcript and generator state private during play.

Once the agent commits one submission, stop the service and grade in the operator environment.

```sh
kill "$server"
.venv/bin/python -m scandalgen.discovery --db runs/discovery/source.sqlite grade runs/discovery/example "$work/answer.json" --save runs/discovery/result.json
```

Exit status 0 means pass, 1 means a scored miss and 2 means an execution or input problem. Retain the exact answer, code revision, evidence hash, role instructions, action log and result. A missing or malformed submission should be reported separately from a wrong investigation.

## How the generator and harness work

1. [Bind the cast](../scandalgen/investigation/resolve.py) to existing company numbers. A holder's independence depends on the dated majority paths. The source stays read-only. The private `case.graph` is a reversible overlay of documents and references. The service offers only point lookups.
2. [Generate the portfolio](../scandalgen/discovery/build.py). Every packet lists eight open invoices. The invoice amounts total the source balance. Each of three service logs offers three possible matches per row and per column. Each packet permits at least seven of its eight local index settings. All individual items have local support even under the remaining setting.
3. Create overlapping custody histories. A transferred index can preserve or exchange two tray labels. Apply the admissible instructions back to their common master card. Different parts of the archive refer to the same unresolved orientation. The public agreement states the exact rules for dates, independence, two contractual readings and mutually exclusive use of evidence.
4. Start from a supportable collection of packet constraints and identify the first additional packet that makes them inconsistent. Reorder the archive independently of construction order. Three ordinary handover references are reassigned among three journals in matched copies. Two of the recipients are locally flexible. A single change of the constrained recipient's alignment can restore support. All three siblings preserve every invoice, printed schedule, journal, company, record ID, node degree and amount. Only the destinations of the three references change.
5. [Verify the siblings](../scandalgen/discovery/harness.py). Both readings conflict in the positive version, both reconcile in the clean control and only one conflicts in the unresolved version. The operator tests the positive sibling through a newly compiled client and compares every reconstructed packet with the direct point-reader result. Each sibling gets a fresh public replay and source check.
6. Require at least 3,000 invoices and fewer than 0.05% of documents with changed references. Every packet must reconcile in isolation. Each positive reading needs a demonstrated irreducible conflict of at least 160 packets. The two selected proofs must differ. Neither correction can equal the cheapest invoice in the ledger. Ignoring each endorsement family or accepting late revisions must invalidate both chosen proofs. These are sensitivity checks on the chosen proofs. Other conflicts may exist and the generator does not claim that every proof has that length.

The compact solutions are verifiable without recovering a planted label. The [local solver](../scandalgen/discovery/matching.py) assigns invoices to distinct visits and clearances. A second [visit-first dynamic program](../scandalgen/discovery/audit.py) independently checks every alignment. A blocked setting can always be repaired by withdrawing any single invoice of that packet. Global consistency reduces to satisfiability of the shared card settings. The operator extracts a contradictory subset and verifies that removing each member restores consistency. Any one-invoice repair must touch every contradictory subset. All prices are positive and the candidate correction is cheaper than two invoices. A separate threshold calculation checks feasibility at the stated minimum and infeasibility one pound below. Any attaining invoice and any inclusion-minimal contradictory subset qualify. There is no model judge.

## Research basis and evaluation

- [ProgramBench](https://arxiv.org/abs/2605.03546) motivates executable-only access, behavioral tests and a reference solution that must pass before release. Our task is investigation rather than software reconstruction.
- [AMLworld](https://proceedings.neurips.cc/paper_files/paper/2023/hash/5f38404edff6f3f642d6fa5892479c42-Abstract-Datasets_and_Benchmarks.html) motivates generating financial activity from underlying relationships with known labels. Here the entity layer is a frozen UK projection.
- [Three Revisits to Node-Level Graph Anomaly Detection](https://openreview.net/pdf?id=fNsU9gi1Fy) identifies simple artifacts of injected anomalies. Matching degree and amount distributions removes two such shortcuts. It gives no guarantee against all possible shortcuts.
- [FEVER](https://aclanthology.org/N18-1074/) motivates separating the verdict and supporting evidence. [BrowseComp](https://openai.com/index/browsecomp/) motivates hard retrieval with verifiable outcomes and private test items.
- [BOND](https://arxiv.org/abs/2206.10071) distinguishes controlled synthetic anomalies from organic ones. This is a controlled simulation. Its record formats, missing labels and contractual interpretations have not been validated as representative of a real audit.

### Before making a research claim

Freeze the generator version, independent seeds, screening criteria and scoring before testing. Split by ultimate controlling group and check buyer overlap across folds. Only one sibling from a group may appear in an agent's context. Randomize the control for prevalence-balanced evaluation. Hold out sectors and new endorsement families. Record stated tools, compute, wall time, requests, distinct records and transcripts. Include human reviewers, a simple local matching baseline, full-evidence solvers and tool-limited agents. Compare identical credentials and tools across conditions. Estimate uncertainty over independent company groups, keeping sibling results clustered.

Report verdict, correction, conflict validity and irreducibility separately. A model can correctly detect a conflict and fail to prove minimality. Distinguish retrieval failures from reasoning failures using transcript coverage. Compare access to the compiled point reader with an authorized full-evidence baseline on development cases. The current records form a reachable archive. An unrestricted agent can crawl it. Exact matching, global consistency and proof minimization can dominate discovery effort. A single targeted attempt cannot establish general model failure, ecological validity or conference readiness.

## Model turns and evidence access

Use the [optional runner](../examples/turns.py) for future runs where the host controls each model call. It follows the [ProgramBench experimental setup](https://arxiv.org/html/2605.03546v1#S3) and [appendix B.1](https://arxiv.org/html/2605.03546v1#A2.SS1) as a starting point. One turn is one response from the investigator model. A generated script can make many executable requests during that turn. A final submission or a malformed response also spends a turn. Server receipts count every request in a stream. They separately count errors, unique documents and unique company pages.

Defaults are 1,000 model turns, six hours overall, 180 seconds per command, warnings near the end and 10,000 output characters retained per action plus an elision marker. The runner privately snapshots the current answer and access counts at turns 50, 100, 250, 500 and 1,000 and at termination. Grade snapshots only after termination. Record an absent answer as missing. Use the terminal answer for later checkpoints if the model submitted early. These observations measure progress within a long run. To study behavior under a known smaller limit, run separate fresh trials with that limit announced at the start.

Supply a model adapter that makes one response call per turn, respects the supplied timeout and returns a shell command or the string SUBMIT. Use the trusted operator environment for the adapter. With the macOS client and server started as above, skip the demonstration lookup and point the runner at the still-empty operator log.

```python
from examples.turns import Limits, run_macos

# respond(messages, remaining_seconds) is the experimenter's model adapter.
trace = run_macos(respond, work, log, output_dir, limits=Limits(steps=1000))
```

Use a new workspace and server per trial. The generic run function accepts a separate isolated executor and snapshot callback for other platforms. The optional local wrapper is for trusted research on macOS. Use isolated workers with independent resource enforcement for third-party code. There is no document cap. Calibrate any future constrained-access track on development cases where a blind reference investigator actually succeeds under that budget. A proof's record footprint is a diagnostic, not a query lower bound.

## Pilot observations

The [frozen discovery version](https://github.com/georgejammal/scandal-bench-v1/commit/24a2610b186b1221d8b8731917edceeea19a6a4e) passed 207 repository tests before generation. The Python discovery package exercised 783 of 803 statements and 214 of 222 branches. A separate [development grid](../examples/discovery_sweep.py) checked three sellers with distinct controlling groups, three families and three seeds at span four, excluding the trial seller's controlling group. All 27 triplets produced the three expected verdicts. All packets reconciled individually. In 26 of the 27 positives, guessing the minimum invoice price failed under both readings. The release gate requires that property. Ignoring any one journal family or accepting late corrections invalidated both selected proofs in each positive. The grid uses automated reference solvers.

For a portable development sweep over the single fixture seller use the following command. The national experiment used three separate seller and sector pairs with an additional excluded seller. The option to exclude a controlling group checks sellers only.

```sh
python -m examples.discovery_sweep runs/discovery/source.sqlite runs/discovery/sweep --seller 01069525 71 --seeds 12 33 71
```

One fresh GPT-6 Luna Extra High investigator attempted a targeted positive case with an offline executable and no grading feedback. The three document links changed against 13,652 supplemental documents. All 615 packets and 4,920 invoices were individually supportable. The agent obtained every document, made 13,744 total server requests and passed all ten checks. Its valid proofs contained 386 and 390 packets. The reference proofs contained 393 and 391. A recursive traversal of the two agent proofs, including the agreement, all statement locator pages and linked records, visits 10,357 distinct documents. The corresponding reference traversal visits 9,851 documents. Both figures exclude the 42 register pages.

The model wrote its own constraint solver. There was no step counter on that host, and the optional counted runner was added afterward. The request total cannot recover the number of model turns. This positive case demonstrated that exact point lookup still permits a complete crawl. It did not establish a failure at sparse discovery, specificity on clean controls or a general model success rate.
