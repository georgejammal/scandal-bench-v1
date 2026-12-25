"""Check the reviewed figures directly against original account members and an independent reading."""

import hashlib
import json
import zipfile
from pathlib import Path

from lxml import etree as xml

from scandalgen import Graph, verify_directory
from scandalgen.model import encode, guard


def audit(root, archive_dir, g):
    private = json.loads((root / "private.json").read_text(encoding="utf-8"))
    proof = verify_directory(g, root)
    source = private["profile"]["filing"]
    fact = private["selected"]["fact"]
    filename, member = source["origin"].split("!")
    with zipfile.ZipFile(archive_dir / filename) as f:
        raw = f.read(member)
    guard(hashlib.sha256(raw).hexdigest() == source["sha256"], "source digest changed")
    doc = xml.fromstring(
        raw, xml.XMLParser(resolve_entities=False, load_dtd=False, no_network=True)
    )
    hits = doc.xpath("//*[@name=$tag and @contextRef=$ctx]", tag=fact["tag"], ctx=fact["context"])
    values = {int("".join(n.itertext()).strip().replace(",", "")) for n in hits}
    guard(values == {fact["value"]}, "wrong source amount")
    guard(
        all(n.get("scale", "0") == "0" and not n.get("sign") for n in hits),
        "unexpected accounting transform",
    )
    guard(
        all(
            doc.xpath('//*[@id=$uid]/*[local-name()="measure"]/text()', uid=n.get("unitRef"))[
                0
            ].endswith(":GBP")
            for n in hits
        ),
        "wrong source unit",
    )
    ctx = doc.xpath("//*[@id=$ctx]", ctx=fact["context"])[0]
    guard(
        ctx.xpath('.//*[local-name()="identifier"]/text()') == [private["company"]],
        "different company",
    )
    guard(ctx.xpath('.//*[local-name()="instant"]/text()') == [fact["date"]], "different cutoff")
    return dict(
        company=private["company"],
        source=source["origin"],
        sha256=source["sha256"],
        fact=fact,
        occurrences=len(hits),
        proof=proof,
    )


if __name__ == "__main__":
    graph = Graph("private/uk.sqlite")
    for case in sorted(Path("docs/review").iterdir()):
        if case.is_dir():
            print(encode(audit(case, Path("private/accounts"), graph)))
