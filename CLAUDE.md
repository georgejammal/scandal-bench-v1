# ScandalBench

This repository is an exam for AI investigators. A program takes a real UK company and plants an invented fraud around it. Then it marks whether an AI finds the fraud and can prove it.

**Read [handoff.md](handoff.md) before you start.** It says what was built and why, what has been checked, which traps to avoid and what is still missing.

The companies and the figures they filed are real. The fraud, the people and all other papers are invented, so never write that a real company did something wrong.

## Rules

The project lead set these rules. Ask before you break one, even if another file here suggests it.

1. **Push only when the project lead asks for it.** Otherwise commit locally. The repository on GitHub is public, so everyone can read what is pushed. The same goes for pull requests, whatever `CONTRIBUTING.md` says.
2. **Never call a live AI model** until the project lead names one. That goes for OpenRouter and every other service. Use the dummy in `scandalgen/dummy.py`.
3. **Write the steps first, then the tests, then the code.** The new tests must fail before the code exists. For a bug, write the failing test before the fix. Run all the tests and fix what fails before you say that something is done.

## Commands

If there is no `.venv` folder, set it up as `handoff.md` says under "Get it running". On Windows, use `.venv\Scripts\python.exe` in place of `.venv/bin/python`.

```sh
# all the tests, about three minutes
.venv/bin/python -m unittest discover -q
# the tests of one part, while you work on it
.venv/bin/python -m unittest -q tests.test_payments
# a small database to try things on. The folder must be new
.venv/bin/python -m examples.portable runs/first-look
# the whole exam, played by the dummy
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite evaluate
```

## When you change something

- **The desk in `scandalgen/desk/`:** rebuild the interactive guide, or a test fails.

  ```sh
  .venv/bin/python -m examples.guide runs/first-look/demo.sqlite docs/interactive-guide.html
  ```

- **A kind of case, the marks or a command:** correct `docs/use-cases.md` too. Tests check its examples, tables and commands.
- **The number of tests:** correct it by hand in `README.md` and `handoff.md`.
- **One of the seven missing pieces:** correct the list in `handoff.md`, so that nobody builds it twice.

## Watch out

- **Keep secret cases and the conversations of a real AI out of Git.** They belong under `private/` or `runs/`, which Git ignores. A key belongs in an environment variable and never in a file here.
- **Never test an AI on the four older recipes of `scandalgen`.** They give their answers away.
