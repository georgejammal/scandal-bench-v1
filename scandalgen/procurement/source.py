"""Offline extraction of factual fields from English UK Payments Register pages.

A UUID identifies a payment. Equal financial records with distinct IDs stay
distinct. Compare IDs across pages before counting payments because a paginated
search need not be a snapshot. Contract labels and legal IDs remain strings.
"""

import re
from datetime import date
from decimal import Decimal, localcontext

from lxml import etree, html

from ..support import Infeasible, guard

_PATH = re.compile(
    r"/Home/Details/([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})"
    r"(?:\?[^\s#\\]+)?"
)
_MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
_PAYMENT = "Payment value (excluding VAT)"
_CONTRACT = "Contract value (excluding VAT)"
_BUYER = "Contracting authority who made the payment"


def _document(raw):
    guard(isinstance(raw, bytes) and raw.strip(), "empty register page")
    try:
        parser = html.HTMLParser(encoding="utf-8", no_network=True)
        root = html.document_fromstring(raw, parser=parser)
    except (etree.ParserError, etree.XMLSyntaxError) as exc:
        raise Infeasible("invalid register page") from exc
    for hidden in root.find_class("govuk-visually-hidden"):
        hidden.drop_tree()
    return root


def _text(node):
    return " ".join(node.text_content().split())


def _one(nodes, label):
    guard(len(nodes) == 1, f"expected exactly one {label}")
    return nodes[0]


def _required(value, label):
    guard(value and "\ufffd" not in value, f"missing or invalid {label}")
    return value


def _date(value):
    match = re.fullmatch(r"([0-9]{1,2}) ([A-Za-z]+) ([0-9]{4})", value)
    guard(match and match[2] in _MONTHS, "invalid register date")
    try:
        return date(
            int(match[3]), _MONTHS.index(match[2]) + 1, int(match[1])
        ).isoformat()
    except ValueError as exc:
        raise Infeasible("invalid calendar date") from exc


def _pence(value):
    guard(
        re.fullmatch(r"£ ?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]{1,2})?", value),
        "invalid GBP amount",
    )
    with localcontext() as context:
        context.prec = max(context.prec, len(value) + 2)
        return int(Decimal(value[1:].replace(",", "")) * 100)


def _payment(ocid, amount, paid, published):
    guard(
        re.fullmatch(r"ocds-[A-Za-z0-9]{6}-[A-Za-z0-9][A-Za-z0-9_.-]*", ocid),
        "invalid OCID",
    )
    return {
        "ocid": ocid,
        "pence": _pence(amount),
        "paid": _date(paid),
        "published": _date(published),
    }


def parse_index(raw: bytes) -> list[dict]:
    """Read one results page in source order, preserving the relative detail URL."""
    root = _document(raw)
    cards = root.find_class("app-payment-card")
    guard(
        cards and len(cards) == len(root.find_class("app-payment-card__link")),
        "incomplete register index",
    )
    rows = []
    seen = set()
    for card in cards:
        link = _one(card.find_class("app-payment-card__link"), "payment link")
        path = link.get("href", "")
        match = _PATH.fullmatch(path)
        guard(link.tag == "a" and match, "invalid payment detail path")
        identifier = match[1].lower()
        guard(identifier not in seen, "duplicate payment on index page")
        seen.add(identifier)
        buyer = _one(card.find_class("app-payment-card__organization"), "buyer")
        fields = {}
        for field in card.find_class("app-payment-card__field"):
            label = _one(field.xpath("./strong"), "card label")
            key = _text(label).removesuffix(":").strip()
            guard(key not in fields, "duplicate register field")
            label.drop_tree()
            fields[key] = _text(field)

        def read(label, values=fields):
            return _required(values.get(label), label)

        rows.append(
            {
                "id": identifier,
                "title": _required(_text(link), "title"),
                "buyer": _required(_text(buyer), "buyer"),
                "supplier": read("Supplier"),
                "contract": read("Contract"),
                "path": path,
                **_payment(
                    read("OCID"),
                    read(_PAYMENT),
                    read("Date payment was made"),
                    read("Published payment date"),
                ),
            }
        )
    return rows


def _section(root, name):
    heading = _one([h for h in root.iter("h2") if _text(h) == name], name)
    return _one(heading.xpath("following-sibling::*[1][self::dl]"), "summary list")


def _field(section, label, *, optional=False):
    keys = [key for key in section.iter("dt") if _text(key) == label]
    if not keys and optional:
        return None
    key = _one(keys, label)
    return _one(key.xpath("following-sibling::*[1][self::dd]"), label)


def _value(section, label):
    return _required(_text(_field(section, label)), label)


def _number(section):
    # Only Companies House numbers in the named party's identifiers qualify.
    # PPONs, other registers and the lead authority cannot fill a missing ID.
    ids = _field(section, "Unique identifier(s)", optional=True)
    if ids is None:
        return None
    numbers = set()
    for node in ids.xpath(".//li") or [ids]:
        label, _, value = _text(node).partition(":")
        if label.strip() == "Companies House number":
            number = value.strip()
            guard(
                re.fullmatch(r"[A-Za-z0-9]{8}", number) and re.search("[0-9]", number),
                "invalid Companies House number",
            )
            numbers.add(number)
    guard(len(numbers) <= 1, "ambiguous Companies House numbers")
    return next(iter(numbers), None)


def parse_detail(raw: bytes) -> dict:
    """Read payment, contract and party facts. Unreported optional facts are None."""
    root = _document(raw)
    procurement = _section(root, "Procurement")
    payment = _section(root, "Payment")
    supplier = _section(root, "Supplier")
    buyer = _section(root, _BUYER)
    total = _field(procurement, _CONTRACT, optional=True)
    return {
        **_payment(
            _value(procurement, "Procurement identifier (OCID)"),
            _value(payment, _PAYMENT),
            _value(payment, "Date payment made"),
            _value(payment, "Date payment was published"),
        ),
        "contract": _value(procurement, "Contract"),
        "value_pence": None
        if total is None or _text(total) == "No data"
        else _pence(_text(total)),
        "supplier": _value(supplier, "Name"),
        "supplier_number": _number(supplier),
        "buyer": _value(buyer, "Organisation"),
        "buyer_number": _number(buyer),
    }
