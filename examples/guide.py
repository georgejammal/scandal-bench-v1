"""Put the worked example into the interactive guide, exactly as the desk shows it."""

import re
import sys
from pathlib import Path

from scandalgen import Graph
from scandalgen.desk import Desk, generate
from scandalgen.desk.score import OUTCOMES
from scandalgen.desk.session import COST, FIELD
from scandalgen.model import encode, guard

CASE = "03082062", "cash", 1  # company, use case and seed, as in docs/use-cases.md
KEY = b"guide"  # keeps the record ids the same, which normally change with every session
BLOCK = re.compile(r'(<script type="application/json" id="case">\n).*?(\n</script>)', re.DOTALL)


def export(graph):
    """The opening message, every record once, what differs between versions, and the answers."""
    company, use_case, seed = CASE
    cases = generate(graph, company, use_case, seed=seed).cases
    start = Desk(cases["consistent"], key=KEY).start()
    asks = [("request", title) for title in start["papers"]]
    asks += [("confirm", contact["name"]) for contact in start["contacts"]]
    asks += [("lookup", start["company"]["number"])]
    records, answers = {}, {}
    for version, case in cases.items():
        desk = Desk(case, key=KEY, days=1000)
        opened = {(op, name): desk.handle({"op": op, FIELD[op]: name}) for op, name in asks}
        records[version] = {" ".join(key): reply["record"] for key, reply in opened.items()}
        evidence = [opened[key]["record"]["id"] for key in case.answer["evidence"]]
        answers[version] = {**case.answer, "evidence": evidence}
    plain = records["consistent"]
    return dict(
        start=start,
        cost=COST,
        records=plain,
        changes={
            v: {k: r for k, r in found.items() if r != plain[k]} for v, found in records.items()
        },
        answers=answers,
        outcomes=OUTCOMES,
    )


def embed(page, data):
    """Replace the page's block of data. The rest of the page is written by hand."""
    guard(len(BLOCK.findall(page)) == 1, "the page needs exactly one block for the case")
    text = encode(data).replace("</", "<\\/")
    return BLOCK.sub(lambda found: found[1] + text + found[2], page)


if __name__ == "__main__":
    path = Path(sys.argv[2])
    page = embed(path.read_text(encoding="utf-8"), export(Graph(sys.argv[1])))
    path.write_text(page, encoding="utf-8", newline="\n")
