import os
import re
import subprocess
import tempfile
from copy import deepcopy
from pathlib import Path

from scandalbench import F, load

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "uk.json"
BASE = load(SOURCE)
ID = "01755958"
BY_ID = {n["id"]: n for n in BASE["nodes"]}
LINK = next(e for e in BASE["edges"] if e["kind"] == "REPORTS_ORDINARY_SHARE_OWNERSHIP")


def open_to_all(folder):
    """Let every user read this folder and, on Windows, any new file that does not refuse."""
    if os.name == "nt":
        command = ["icacls", folder, "/grant", "*S-1-1-0:(OI)(CI)R"]
        subprocess.run(command, check=True, capture_output=True)
    else:
        Path(folder).chmod(0o755)


def access(path):
    """Permission bits. Windows has none for other users, so there the access list decides."""
    bits = Path(path).stat().st_mode & 0o777
    if os.name == "nt":
        with tempfile.TemporaryDirectory() as d:
            saved = Path(d) / "access"
            subprocess.run(["icacls", path, "/save", saved], check=True, capture_output=True)
            who = set(re.findall(r";([\w-]+)\)", saved.read_text("utf-16-le")))
        if who and who <= {"OW", "SY", "BA"}:  # the owner, the system and the administrators
            bits &= 0o700
    return bits


def make(topic="guarantee", mode="fraud", seed=784, **kwargs):
    return F(BASE, ID, topic, variant=mode, seed=seed, **kwargs)


def tiny():
    cases = make()["_simulation"]["context"]
    keep = {cases["company"], cases["parent"], *cases["docs"].values()}
    return deepcopy(
        dict(
            snapshot_date=BASE["snapshot_date"],
            nodes=[n for n in BASE["nodes"] if n["id"] in keep],
            edges=[e for e in BASE["edges"] if e["source"] in keep and e["target"] in keep],
        )
    )
