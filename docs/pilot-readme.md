# ScandalBench v1

Offline research simulations on a frozen Companies House graph. Real corporate records supply the structure. All benchmark discrepancies are invented, with no allegation about any real person or company.

Python 3.11 or newer. Use the project environment for the full regression suite. Run from the repository root with the virtual environment active.

```sh
python3 -m unittest discover -q
python3 -m examples.check_suite --seeds 1
python3 -m scandalbench plant data/uk.json 01755958 guarantee runs/trial.json --seed 784
python3 -m scandalbench verify runs/trial.json --base data/uk.json
```

Use the Python function directly.

```python
from scandalbench import F, load, restore, verify

graph = load("data/uk.json")
case = F(graph, "01755958", "guarantee", seed=784)
print(verify(case, graph))
assert restore(case) == graph
```

Run a new private set of matched cases in an unused directory.

```sh
python3 -m examples.triplet data/uk.json 01755958 dividend runs/set-01
```

Read [pilot.md](pilot.md) for scenario definitions, evidence calculations, graph schema, the agent protocol, tests and known limitations. The private case, manifest, source code and this documentation reveal the benchmark design. Only connect an agent to the broker's input and output streams.
