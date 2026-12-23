# Contributing

Start with the [quick start](README.md#run-all-three-examples) and select a task from the [development plan](PLAN.md). The public repository supports cloning and forks. If you have write access, use a topic branch. Otherwise push to your fork and open a pull request against `main`.

## Before opening a pull request

1. Run the unit tests from the repository root and reproduce the three reference exercises in a new directory.
2. For changes to data, cite the source and explain the effect on eligibility, provenance and snapshot identity. For a new policy, include a hand calculation, a consistent control and a missing-evidence case.
3. Review the staged diff. Exclude tokens, personal records, downloaded archives, live provider traces and private evaluation material. The included reviewer examples are deliberate public fixtures.
4. Describe what changed, how you tested it and what a reviewer should check. Include any case where the generator must decline.

```sh
.venv/bin/python -m unittest discover -q
.venv/bin/python -m examples.portable runs/pr-check
.venv/bin/python -m examples.stress runs/pr-check/demo.sqlite 10
git diff --check
git diff --cached --stat
```

The default suite is offline after package installation. Keep live provider integration optional. A provider may propose a plan. The application owns database access, arithmetic, rendering and verification. Use a test double for network or error behaviour.

When a run already exists, choose a different path. Avoid publishing solved examples as held-out evaluation cases. Use labels that make the simulated scope clear in documentation, screenshots and outputs.
