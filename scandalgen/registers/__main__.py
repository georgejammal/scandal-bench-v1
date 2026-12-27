"""Operator-only entry point for native-record trials."""

import argparse
from contextlib import closing
from pathlib import Path

from ..graph import Graph
from ..investigation.pack import load_json, write
from ..linkage.desk import Meter, compile_client, server
from ..support import encode, guard
from .build import seal
from .check import grade
from .load import make
from .reader import Reader, Source


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", default="private/uk.sqlite")
    p.add_argument("--records", type=Path, default=Path("private/registers.sqlite"))
    actions = p.add_subparsers(dest="action", required=True)
    for name, paths in {
        "import": ["archives"],
        "inquiry": ["plans", "out"],
        "build": ["plans", "out"],
        "client": ["work"],
        "serve": ["session", "work"],
        "grade": ["session", "answer", "out"],
    }.items():
        cmd = actions.add_parser(name)
        for path in paths:
            cmd.add_argument(path, type=Path)
    a = p.parse_args()
    if a.action == "client":
        print(compile_client(a.work, open_world=True))
        return 0
    g = Graph(a.db)
    if a.action == "import":
        print(encode(make(g, a.archives, a.records)))
        return 0
    with closing(Source(g, a.records)) as source:
        if a.action == "inquiry":
            from .inquiry_build import seal as build_inquiries

            print(encode(build_inquiries(source, load_json(a.plans), a.out)))
            return 0
        if a.action == "build":
            print(encode(seal(source, load_json(a.plans), a.out)))
            return 0
        session = a.session.resolve()
        case = load_json(session / "private.json")
        view = case["view"]
        from .inquiry import Desk
        from .inquiry_grade import grade as grade_inquiry

        desk, verify = (Desk, grade_inquiry) if "reports" in view else (Reader, grade)
        log = session / "receipts.sqlite"
        if a.action == "grade":
            result = verify(source, view, case["truth"], log, load_json(a.answer))
            write(a.out, result)
            print(encode(result))
            return int(not result["passed"])
        work = a.work.resolve()
        guard(
            not work.is_relative_to(session)
            and all(not f.is_relative_to(work) for f in (session, g.path, source.path)),
            "isolate worker",
        )
        socket = work / "desk.sock"
        with server(Meter(g, view, log, reader=desk(source, view)), socket) as host:
            try:
                host.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                socket.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
