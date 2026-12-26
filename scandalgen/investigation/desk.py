"""Copy this standalone client beside the desk.sock socket. Python standard library only."""

import json
import socket
import sys
from pathlib import Path


def ask(op, key=""):
    """Return just the requested record, raising an exception on invalid keys."""
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.connect(str(Path(__file__).resolve().with_name("desk.sock")))
        sock.sendall((json.dumps({"op": op, "key": key}) + "\n").encode())
        answer = json.loads(sock.makefile("rb").readline())
    if "error" in answer:
        raise ValueError(answer["error"])
    return answer["result"]


if __name__ == "__main__":
    if len(sys.argv) > 3:
        sys.exit("usage: python3 desk.py [operation [key]]")
    data = ask(*(sys.argv[1:] or ["start"]))
    print(
        json.dumps(data, ensure_ascii=False, indent=2)
        if not isinstance(data, dict) or "brief" not in data
        else data["brief"]
        + "\n"
        + json.dumps(
            {"operations": data["operations"], "documents": data["documents"]}, indent=2
        )
    )
