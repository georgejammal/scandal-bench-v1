"""Freeze the alternative signed-schedule question on an existing evidence pool."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from ..investigation.pack import load_json, write
from ..investigation.resolve import digest
from ..linkage.desk import Reader, client
from ..support import guard
from ..uncertainty import harness as source
from ..uncertainty.contract import BRIEF
from ..uncertainty.investigate import build
from ..uncertainty.score import answer as standard
from .score import answer, grade

SIGNED = (
    BRIEF.split("Protect is a single")[0].replace(
        '"protect":{"gbp":190,"withdraw":["invoice","other-invoice"]}',
        '"protect":{"gbp":190,"withdraw":["invoice","other-invoice"],"original":["master"],"revised":[]}',
    )
    + """In links, replace the example key "packet" with each actual packet ID.
Each value is the five-element list. No intermediate wrapper or nested dictionary.

The lender requires a binding schedule. For protect only, these special terms
override the usual freedom to change allocations under the custody terms.

Minimize the total GBP of one fixed set of whole invoices to withdraw. For every
retained invoice there must be ONE specific (visit number, clearance number) pair
that stays valid in EVERY admissible mapping under BOTH readings. It may not be
replaced when the interpretation changes. As usual neither visit nor clearance
may be reused within a packet. You may withdraw multiple invoices from a packet.

Commit to two master lists. protect.original lists all crossed normalized serials
under the original terms, protect.revised under the revised terms. All others
are straight. Each list governs every packet and every mapping under its reading.
The two lists may differ. No master setting may depend on the missing desk mapping.
Log reversals change the CONTENTS of the marked rows only. The physical visit and
clearance numbers in a signed schedule do not change.

Report the price, withdrawal IDs and both lists. The verifier reconstructs whether
a binding schedule exists. Omit the physical pairs from your submission. This
requirement applies only to protect. The endpoints, counts and verdict still
use independent allocations for each individual mapping and reading.
Integer GBP, exact IDs, no duplicates. Any valid ties count.
"""
)


def manifest(graph, view):
    files = {
        p.name: sha256(p.read_bytes()).hexdigest()
        for p in Path(__file__).parent.glob("*.py")
    }
    return {
        "digest": digest(view),
        "base": graph.id,
        "code": digest([source.fingerprint(), files]),
    }


def verify_view(graph, path):
    view = load_json(path / "reader.json")
    guard(load_json(path / "manifest.json") == manifest(graph, view), "case drift")
    return view


def read(ask):
    def request(op, key=None):
        data = ask(op, key)
        if op == "start":
            guard(data["mandate"] == SIGNED, "incorrect binding terms")
            return dict(data, mandate=BRIEF)
        return data

    return build(request)


def check_client(graph, view, study):
    with TemporaryDirectory(dir="/tmp") as tmp:
        root = Path(tmp)
        with client(graph, view, root, root / "meter.sqlite") as send:
            left = view["start"]["budget"]
            confirms = view["start"]["confirmation_budget"]

            def ask(op, key=None):
                nonlocal left, confirms
                left -= 1
                confirms -= op == "confirm"
                response = send(op if key is None else op + " " + key)
                guard(
                    "result" in response
                    and response["remaining"] == left
                    and response["confirmations_left"] == confirms,
                    "native replay failure",
                )
                return response["result"]

            guard(read(ask) == study, "different public graph")


def seal(graph, original, path):
    guard(not path.exists(), "use a fresh destination")
    view = source.verify_view(graph, original)
    guard(view["start"]["mandate"] == BRIEF, "wrong source")
    view["start"]["mandate"] = SIGNED
    study = read(Reader(graph, view).ask)
    check_client(graph, view, study)
    base = standard(study)
    key = answer(study, base)
    guard(grade(study, base, key)["passed"], "unverified binding decision")
    record = load_json(original / "verification.json")
    stamp = manifest(graph, view)
    path.mkdir(mode=0o700, parents=True)
    write(path / "reader.json", view)
    write(path / "manifest.json", stamp)
    write(
        path / "private.json",
        {"answer": key, "adaptable_gbp": base.answer["protect"]["gbp"]},
    )
    write(
        path / "verification.json",
        {
            "metrics": record["metrics"],
            "source": load_json(original / "manifest.json"),
            "certified": True,
        },
    )
    return stamp["digest"]


def replay(graph, path, submission):
    study = read(Reader(graph, verify_view(graph, path)).ask)
    return grade(study, standard(study), submission)
