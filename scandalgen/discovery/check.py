"""End-to-end verification through the native client and the same socket as the agent."""

import io
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from ..support import guard
from .desk import compile_client, service
from .readback import recover


def exercise(case):
    with TemporaryDirectory(dir="/tmp") as work:
        client = compile_client(work)
        log = io.StringIO()
        with service(case.base, case.public(), Path(work) / "desk.sock", log) as host:
            thread = Thread(target=host.serve_forever, kwargs={"poll_interval": 0.03})
            thread.start()
            try:
                with subprocess.Popen(
                    [str(client), "stream"],
                    cwd=work,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    text=True,
                    encoding="utf8",
                ) as proc:

                    def query(command):
                        proc.stdin.write(command + "\n")
                        proc.stdin.flush()
                        return json.loads(proc.stdout.readline())

                    def ask(op, key=None):
                        return query(op if key is None else op + " " + key)["result"]

                    try:
                        for bad in (
                            "read *",
                            "read %",
                            "company ????????",
                            "export",
                            "list",
                            "read ../private.json",
                            "read D:",
                            "read D:00*",
                            "start extra",
                            "answer",
                            "grade",
                            "company 0000%",
                        ):
                            guard("error" in query(bad), "unintended operation")
                        packets, refs, pages = recover(ask)
                        guard(
                            refs == set(case.records) and pages == case.pages,
                            "client cannot reach all evidence",
                        )
                    finally:
                        proc.stdin.close()
                    guard(proc.wait() == 0, "client exit")
            finally:
                host.shutdown()
                thread.join()
    return packets, len(log.getvalue().splitlines())
