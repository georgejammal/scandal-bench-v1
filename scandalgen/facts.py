"""Small, conservative iXBRL projection. Retain exact locators and comparative periods."""

import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation

from lxml import etree as xml

ALLOWED = {
    "CashBankOnHand",
    "TotalInventories",
    "TradeDebtorsTradeReceivables",
    "TradeCreditorsTradePayables",
    "Debtors",
    "CurrentAssets",
    "PropertyPlantEquipment",
    "AmountsOwedByGroupUndertakings",
    "AmountsOwedToGroupUndertakings",
    "NetAssetsLiabilities",
    "Equity",
}
X = "{http://www.xbrl.org/2003/instance}"


def amount(node):
    if node.get("{http://www.w3.org/2001/XMLSchema-instance}nil") in ("true", "1"):
        return
    text = "".join("".join(node.itertext()).split())
    fmt = node.get("format", "").split(":")[-1].lower()
    if fmt not in ("", "numdotdecimal", "num-dot-decimal", "numcommadot", "numspacedot"):
        return
    if not re.fullmatch(r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?", text):
        return
    if node.get("sign") not in (None, "-") or len(text) > 22:
        return
    try:
        scale = int(node.get("scale", 0))
        if abs(scale) > 9:
            return
        value = Decimal(text.replace(",", "")).scaleb(scale)
        if value == int(value) and abs(value) < 10**15:
            return -int(value) if node.get("sign") else int(value)
    except (ValueError, InvalidOperation):
        return


def extract(raw, number, period):
    root = xml.fromstring(
        raw, parser=xml.XMLParser(no_network=True, load_dtd=False, resolve_entities=False)
    )
    contexts = {}
    for ctx in root.iter(X + "context"):
        identifier = ctx.find(X + "entity/" + X + "identifier")
        when = ctx.findtext(X + "period/" + X + "instant", "").strip()
        if identifier is None or (identifier.text or "").strip().upper() != number:
            continue
        if "companieshouse.gov.uk" not in identifier.get("scheme", "").lower():
            continue
        if ctx.find(".//" + X + "segment") is not None or ctx.find(X + "scenario") is not None:
            continue
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", when):
            continue
        if date.fromisoformat(when) <= date.fromisoformat(period):
            contexts[ctx.get("id")] = when
    units = {
        n.get("id")
        for n in root.iter(X + "unit")
        if len(n) == 1 and (n.findtext(X + "measure") or "").strip().split(":")[-1] == "GBP"
    }
    candidates = defaultdict(dict)
    for n in root.iter("{*}nonFraction"):
        ctx = n.get("contextRef")
        name = n.get("name", "").split(":")[-1]
        if name not in ALLOWED or ctx not in contexts or n.get("unitRef") not in units:
            continue
        v = amount(n)
        if v is None:
            continue
        candidates[(contexts[ctx], name)][v] = dict(
            value=v, unit="GBP", context=ctx, tag=n.get("name"), date=contexts[ctx]
        )
    return [
        next(iter(values.values()))
        for key, values in sorted(candidates.items())
        if len(values) == 1
    ]


def accounts(con, z, stamp, archive):
    stats = Counter()
    for file in z.infolist():
        stats["members"] += 1
        m = re.search(r"_([A-Z0-9]{8})_(\d{8})\.html?$", file.filename, re.I)
        if not m or file.file_size > 32 * 1024 * 1024:
            stats["unsupported"] += 1
            continue
        co = m[1].upper()
        raw = z.read(file)
        try:
            period = date.fromisoformat(m[2]).isoformat()
            if period > stamp:
                stats["future"] += 1
                continue
            facts = extract(raw, co, period)
        except (xml.XMLSyntaxError, ValueError):
            stats["parse_errors"] += 1
            continue
        digest = hashlib.sha256(raw).hexdigest()
        con.execute(
            "INSERT INTO filing VALUES(?,?,?,?,?,?,?)",
            (
                "F:" + digest,
                co,
                period,
                stamp,
                archive + "!" + file.filename,
                digest,
                json.dumps(facts, sort_keys=True),
            ),
        )
        stats["filings"] += 1
        stats["facts"] += len(facts)
        stats["with_current_fact"] += any(f["date"] == period for f in facts)
    return dict(stats)
