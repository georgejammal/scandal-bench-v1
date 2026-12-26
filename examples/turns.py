"""Optional model-agnostic turn accounting. Use one isolated worker per run.

The caller supplies a model adapter and a trusted, isolated executor. Never pass
model-authored commands to an unrestricted host shell. No model or network calls
are made by this module. The evidence ledger stays on the operator side.
"""

import json
import time
from dataclasses import dataclass
from pathlib import Path

from scandalgen.investigation.pack import write
from scandalgen.support import guard


@dataclass(frozen=True)
class Limits:
    steps: int = 1000
    seconds: int = 21600
    action_seconds: int = 180
    output_chars: int = 10000
    checkpoints: tuple = (50, 100, 250, 500, 1000)

    def __post_init__(self):
        for n in (
            self.steps,
            self.seconds,
            self.action_seconds,
            self.output_chars,
            *self.checkpoints,
        ):
            guard(type(n) is int and n > 0, "positive integer budgets required")


def counts(lines):
    """Parse server receipts. One streamed request is still one point lookup."""
    docs = set()
    companies = set()
    requests = errors = 0
    for line in lines:
        row = json.loads(line)
        requests += 1
        query = row.get("query") or ""
        if not row["ok"]:
            errors += 1
        elif query.startswith("read "):
            docs.add(query[5:])
        elif query.startswith("company "):
            companies.add(query[8:])
    return {
        "requests": requests,
        "errors": errors,
        "documents": len(docs),
        "companies": len(companies),
    }


def trim(output, n):
    if len(output) <= n:
        return output
    return (
        output[: (n + 1) // 2]
        + "\n[output truncated]\n"
        + (output[-(n // 2) :] if n > 1 else "")
    )


def run(
    prompt, respond, execute, snapshot, folder, *, limits=Limits(), clock=time.monotonic
):
    """Count responses, not shell subprocesses or evidence requests.

    respond(messages, remaining_seconds) returns one shell action string or SUBMIT.
    execute(action, timeout_seconds) returns captured text from the isolated worker.
    snapshot() returns (answer bytes or None, cumulative server counters).
    Both adapters must enforce their timeouts and raise TimeoutError on expiry.
    """
    folder = Path(folder)
    folder.mkdir(parents=True, mode=0o700, exist_ok=False)
    write(folder / "limits.json", vars(limits))
    history = [
        {
            "role": "user",
            "content": prompt
            + "\nReturn one shell command per turn. Write answer.json, then respond SUBMIT. "
            + f"Limits are {limits.steps} turns and {limits.seconds} seconds. Save current answers as you go.",
        }
    ]
    start = clock()
    deadline = start + limits.seconds
    turns = actions = 0
    captures = {}

    def save():
        data, metrics = snapshot()
        name = None
        if data is not None:
            name = f"answer-{turns:04d}.json"
            with (folder / name).open("xb") as f:
                f.write(data)
        captures[str(turns)] = {"answer": name, "access": metrics}

    reason = "turn_limit"
    with (folder / "turns.jsonl").open("x", encoding="utf-8") as stream:
        while turns < limits.steps:
            left = deadline - clock()
            if left <= 0:
                reason = "wall_limit"
                break
            request = history.copy()
            if limits.steps - turns < 20 or left < 600:
                request.append(
                    {
                        "role": "user",
                        "content": f"{limits.steps - turns} turns and {left:.1f} seconds remain. Finish and submit.",
                    }
                )
            try:
                command = respond(request, left)
            except TimeoutError:
                reason = "wall_limit" if clock() >= deadline else "provider_timeout"
                break
            turns += 1
            if clock() >= deadline:
                reason = "wall_limit"
                output = "Deadline reached before action."
            elif not isinstance(command, str) or not command.strip():
                output = "Invalid response. Return one command or SUBMIT."
                command = ""
            elif command.strip() == "SUBMIT":
                reason = "submitted"
                output = "Submission recorded."
            else:
                actions += 1
                try:
                    output = execute(
                        command, min(limits.action_seconds, deadline - clock())
                    )
                except TimeoutError:
                    output = "Action timed out."
                output = trim(output, limits.output_chars)
                if clock() >= deadline:
                    reason = "wall_limit"
            history.extend(
                [
                    {"role": "assistant", "content": command},
                    {"role": "user", "content": output},
                ]
            )
            stream.write(
                json.dumps(
                    {
                        "turn": turns,
                        "seconds": clock() - start,
                        "command": command,
                        "output": output,
                    }
                )
                + "\n"
            )
            stream.flush()
            if turns in limits.checkpoints:
                save()
            if reason != "turn_limit":
                break
    if str(turns) not in captures:
        save()
    result = {
        "turns": turns,
        "actions": actions,
        "reason": reason,
        "seconds": clock() - start,
        "checkpoints": captures,
    }
    write(folder / "trace.json", result)
    return result


def run_macos(respond, work, log, folder, limits=Limits()):
    """Use an existing docket server and a fresh trusted local research workspace."""
    import os
    import signal
    import subprocess

    work = Path(work).resolve()
    audit = Path(log).resolve()
    guard(
        (work / "desk.sock").is_socket() and (work / "docket").is_file(),
        "start the docket server first",
    )
    guard(
        not Path(folder).resolve().is_relative_to(work)
        and not audit.is_relative_to(work),
        "keep operator files private",
    )
    guard(
        not (work / "answer.json").exists() and not audit.stat().st_size,
        "use a fresh workspace and log",
    )
    profile = Path(__file__).with_name("offline.sb").resolve()

    def execute(command, timeout):
        # Launch from the operator's fixed policy, with no host credentials or environment.
        proc = subprocess.Popen(
            [
                "/usr/bin/sandbox-exec",
                "-D",
                f"WORK={work}",
                "-D",
                f"CHANNEL={work / 'desk.sock'}",
                "-f",
                str(profile),
                "/bin/sh",
                "-c",
                command,
            ],
            cwd=work,
            env={
                "HOME": str(work),
                "TMPDIR": str(work),
                "PATH": "/opt/homebrew/bin:/bin:/usr/bin",
                "LANG": "en_US.UTF-8",
                "PYTHONDONTWRITEBYTECODE": "1",
            },
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        try:
            output, _ = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            proc.stdout.close()
            raise TimeoutError from exc
        return f"Exit {proc.returncode}\n" + output.decode("utf8", "replace")

    def snapshot():
        import stat

        data = None
        try:
            with os.fdopen(
                os.open(
                    work / "answer.json", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
                ),
                "rb",
            ) as f:
                if stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                    data = f.read()
        except OSError:
            pass
        with audit.open(encoding="utf8") as fp:
            return data, counts(line for line in fp if line.endswith("\n"))

    return run(
        "Investigate the research simulation. Start with ./docket start. Only use documented "
        "docket queries for evidence. Work locally and offline in this directory.",
        respond,
        execute,
        snapshot,
        folder,
        limits=limits,
    )
