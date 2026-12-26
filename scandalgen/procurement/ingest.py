"""Join frozen Payments Register pages to an active Companies House supplier.

Only the public payment fields are retained. Moving result-page links are
discarded before comparing repeated observations of the same payment UUID.
"""

from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

from ..bulk import key
from ..support import Infeasible, guard
from .source import _document, _one, _text, parse_detail, parse_index

_INDEX = {
    "id",
    "title",
    "buyer",
    "supplier",
    "contract",
    "ocid",
    "pence",
    "paid",
    "published",
}


def _read(path):
    try:
        return path.read_bytes()
    except OSError as exc:
        raise Infeasible("missing or unreadable register page") from exc


def _uuid(value):
    guard(type(value) is str, "invalid payment ID")
    try:
        canonical = str(UUID(value))
    except ValueError as exc:
        raise Infeasible("invalid payment UUID") from exc
    guard(value == canonical, "noncanonical payment ID")
    return canonical


def snapshot(folder: Path) -> dict:
    """Combine the primary and optional review pages into a UUID-keyed index."""
    pages = [folder / "raw" / "index.html"]
    for directory in ("raw", "review"):
        pages.extend(sorted((folder / directory).glob("page-*.html")))
    result = {}
    for page in pages:
        for row in parse_index(_read(page)):
            payment = _uuid(row["id"])
            record = {k: v for k, v in row.items() if k != "path"}
            guard(
                result.setdefault(payment, record) == record,
                "conflicting index observations",
            )
    return result


def _identity(raw, payment, title):
    # The detail page's language switch points back to this exact payment.
    # Its outer returnUrl is encoded once. A nested search page is irrelevant.
    root = _document(raw)
    heading = _one(root.xpath("//h1"), "payment heading")
    guard(_text(heading) == title, "detail title mismatch")
    toggle = _one(
        root.xpath("//a[@id='language-toggle-cy']/@href"), "detail language link"
    )
    try:
        switch = urlsplit(toggle)
        query = parse_qs(switch.query, keep_blank_values=True, strict_parsing=True)
        target = urlsplit(_one(query.get("returnUrl", []), "detail return URL"))
    except ValueError as exc:
        raise Infeasible("invalid detail return URL") from exc
    guard(
        not switch.scheme
        and not switch.netloc
        and switch.path == "/Language/SetLanguage"
        and not target.scheme
        and not target.netloc
        and target.path == f"/Home/Details/{payment}",
        "detail payment ID mismatch",
    )


def _date(value):
    guard(type(value) is str, "invalid date")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise Infeasible("invalid date") from exc
    guard(parsed.isoformat() == value, "date must use YYYY-MM-DD")
    return parsed


def cohort(graph, folder: Path, index: dict, ids: list[str], close: str) -> list[dict]:
    """Verify ten distinct payments and return the joined records in UUID order.

    Buyer registrations and total contract values may be absent. A supplier
    registration is mandatory and is never inferred from a name match.
    """
    cutoff = _date(close)
    guard(
        type(index) is dict and type(ids) is list and len(ids) == 10,
        "expected ten payments",
    )
    payments = {_uuid(k) for k in ids}
    guard(len(payments) == 10, "duplicate cohort payment")
    records = []
    for payment in sorted(payments):
        row = index.get(payment)
        guard(
            type(row) is dict
            and row.keys() == _INDEX
            and row["id"] == payment
            and type(row["pence"]) is int
            and row["pence"] > 0,
            "unknown or invalid index entry",
        )
        raw = _read(folder / "details" / f"{payment}.html")
        _identity(raw, payment, row["title"])
        detail = parse_detail(raw)
        guard(
            all(row[k] == detail[k] for k in _INDEX - {"id", "title"}),
            "payment detail drift",
        )
        guard(
            _date(row["paid"]) <= _date(row["published"]) <= cutoff,
            "payment outside reporting period",
        )
        records.append({**row, **detail})

    for field in ("ocid", "supplier", "supplier_number", "buyer", "buyer_number"):
        guard(len({row[field] for row in records}) == 1, f"inconsistent cohort {field}")
    first = records[0]
    number = first["supplier_number"]
    guard(number, "supplier registration missing")
    supplier, buyer = key(first["supplier"]), key(first["buyer"])
    guard(
        supplier
        and buyer
        and supplier != buyer
        and number.upper() != (first["buyer_number"] or "").upper(),
        "invalid or overlapping parties",
    )
    firm = graph.resolve(number)
    guard(
        firm
        and firm.get("number") == number
        and firm.get("status") == "Active"
        and isinstance(firm.get("name"), str)
        and key(firm["name"]) == supplier,
        "supplier registration mismatch or inactive",
    )
    return records
