"""Run once INSIDE the macOS offline wrapper. Execute submitted Python only inside it.

The external client passes text by files. This lets a tool whose process is already
sandboxed use one persistent, separately isolated worker without nesting sandbox-exec.
Use one trusted submitter, one private work folder and one job at a time.
"""

import os
import socket
import subprocess
import sys
import time
from pathlib import Path


def probe(outside):
    try:
        socket.create_connection(("127.0.0.1", 1), timeout=1)
    except PermissionError:
        pass
    else:
        raise RuntimeError("TCP reachable")
    try:
        Path(outside).read_bytes()
    except PermissionError:
        pass
    else:
        raise RuntimeError("repository readable")


def run():
    if len(sys.argv) != 2:
        raise SystemExit("pass the absolute path to an existing repository file")
    probe(sys.argv[1])
    print("READY: repository and TCP denied", flush=True)
    queue = Path(".queue")
    queue.mkdir(mode=0o700, exist_ok=True)
    while True:
        jobs = sorted(queue.glob("*.ready"))
        if not jobs:
            time.sleep(0.05)
            continue
        job = jobs[0]
        script = job.read_bytes()
        job.unlink()
        with job.with_suffix(".writing").open("xb") as stream:
            result = subprocess.run(
                [sys.executable, "-u", "-"],
                check=False,
                input=script,
                stdout=stream,
                stderr=subprocess.STDOUT,
            )
        os.replace(job.with_suffix(".writing"), job.with_suffix(".out"))
        job.with_suffix(".done").write_text(str(result.returncode), encoding="ascii")


if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        pass
