"""Compile linked sources into independently filed records. No solver or answer in the view."""

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta, timezone
from random import Random

from ..investigation.resolve import digest
from ..support import guard
from .clearance import separate
from .contract import BRIEF, TERMS
from .reconcile import ROLES, candidates, gross, unique


def filings(r, records, log_id, day, bay, reserve):
    doc = records[log_id]
    histories, registers = [], []
    cursor = doc["index"]
    minutes = sorted(r.sample(range(8 * 60, 17 * 60), 4))
    local = timezone(timedelta(hours=r.choice([-5, 0, 1, 2])))
    while records[cursor]["form"] == "handover":
        h = records[cursor]
        signed = datetime.fromisoformat(day).replace(tzinfo=local) + timedelta(
            minutes=minutes.pop()
        )
        # Different capture systems record the same instant with different offsets.
        histories.append(
            {
                "signed": signed.isoformat(),
                "standing": h["standing"],
                "amendment": h["amendment"],
            }
        )
        registers.append(
            dict(utc=signed.astimezone(UTC).isoformat(), **records[h["journal"]])
        )
        cursor = h["previous"]
    r.shuffle(histories)
    r.shuffle(registers)
    serial = records[cursor]["serial"]
    if r.randrange(2):
        serial = serial.upper()
    card = r.choice("-/ ").join((serial[:4], serial[4:]))
    return {
        "citation": "L-" + r.randbytes(9).hex(),
        "role": doc["form"],
        "work": date.fromisoformat(day).strftime("%d/%m/%Y"),
        "bay": bay,
        "reserve_pence": reserve,
        "rows": doc["rows"],
        "marked": doc["marked"],
        "card": card,
        "handovers": histories,
        "journals": registers,
    }


def descriptor(name):
    return "".join(
        c for c in name.upper() if c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    )[:8]


def make_dates(r, groups, monday, pages):
    """Rejection sample only observable calendars with a unique reconciliation."""

    for payer, rows in sorted(groups.items()):
        for _ in range(24):
            advice = []
            for pos, p in enumerate(rows):
                for _ in range(40):
                    day = monday + timedelta(days=r.randrange(7))
                    p["service"] = day.isoformat()
                    a = {
                        "payer": payer[:4].lower() + "-" + payer[4:],
                        "posted": (day + timedelta(days=r.randrange(3))).isoformat(),
                        "net_pence": gross(p)
                        - 100 * r.randint(1, gross(p) * 8 // 10000),
                        "slip": "A-" + r.randbytes(9).hex(),
                    }
                    domains = candidates(
                        rows[: pos + 1], advice + [a], pages.__getitem__
                    )
                    try:
                        unique(domains)
                    except ValueError:
                        continue
                    advice.append(a)
                    break
                else:
                    break
            if len(advice) == len(rows):
                yield from zip(rows, advice)
                break
        else:
            raise ValueError("cannot draw unique service calendar")


def routes(r, units, count):
    """Local centres share high-volume processing offices and low-volume satellite desks."""
    n = r.choice((6, 7))
    centres = units[:n]
    processing = units[n : n + 3]
    satellites = units[n + 3 :]
    # Each centre serves a local catchment. The same pooled offices process
    # work across catchments, so the largest page need not be the best choice.
    pairs = [(unit, satellites[i]) for i, unit in enumerate(centres)]
    pairs.extend((unit, other) for unit in centres for other in processing)
    pairs.extend(zip(r.sample(centres, len(satellites) - n), satellites[n:]))
    if count > len(pairs):
        pairs.append(tuple(r.sample(centres, 2)))
    while len(pairs) < count:
        unit = r.choice(centres)
        # Local files recur at the same outstation. Processing offices accept
        # work across the whole region.
        office = (
            r.choice(processing)
            if r.random() < 0.78
            else satellites[centres.index(unit)]
        )
        pairs.append((unit, office))
    r.shuffle(pairs)
    return [r.sample(pair, 2) for pair in pairs[:count]]


def project(case, seed):
    r = Random(digest(["linkage-2", seed, case.base.id, case.start["seller"]]))
    records = case.records
    packet_ids = sorted(k for k, v in records.items() if v["form"] == "packet")
    r.shuffle(packet_ids)
    # End the last complete service week before the closing date.
    close = date.fromisoformat(case.start["close"])
    last = close - timedelta(days=close.weekday() + 7)
    count = min(12, max(2, len(packet_ids) // 44))
    start = {
        k: case.start[k]
        for k in (
            "seller",
            "close",
            "evidence_date",
            "notice",
            "filing",
            "outstanding_gbp",
        )
    }
    start.update(last_monday=last.isoformat(), week_count=count, mandate=BRIEF)
    view = {"start": start, "terms": TERMS, "book": {}, "advice": {}, "tray": {}}
    expected = {}
    for i in range(count):
        monday = last - timedelta(weeks=i)
        week = monday.isoformat()
        book = []
        groups = defaultdict(list)
        advice = []
        for key in packet_ids[i::count]:
            packet = records[key]
            row = {
                "packet": "B-" + key[2:],
                "account": packet["account"],
                "invoices": packet["invoices"],
            }
            groups[descriptor(case.pages[row["account"]]["name"])].append(row)
            book.append(row)
        units = [f"{j:02d}" for j in range(1, 19)]
        r.shuffle(units)
        routing = routes(r, units, len(book))
        trays = {unit: [] for unit in units}
        allocated = set()
        for n, (p, a) in enumerate(make_dates(r, groups, monday, case.pages)):
            route = routing[n]
            reserve = gross(p) - a["net_pence"]
            eligible = [
                b for b in range(1, 33) if (p["service"], b, reserve) not in allocated
            ]
            guard(eligible, "no vacant service bay")
            bay = r.choice(eligible[:6])
            allocated.add((p["service"], bay, reserve))
            p["site"] = f"{route[0]}/{bay:02d}"
            a["branch"] = "RC-" + route[1]
            advice.append(a)
            original = records["D:" + p["packet"][2:]]
            logs = [
                filings(r, records, original[role], p["service"], bay, reserve)
                for role in ROLES
            ]
            expected[p["packet"]] = [a["slip"], *(log["citation"] for log in logs)]
            for u in route:
                trays[u].extend(logs)
        r.shuffle(book)
        r.shuffle(advice)
        view["book"][week] = book
        view["advice"][week] = advice
        for u, page in trays.items():
            r.shuffle(page)
            view["tray"][week + "/" + u] = page
    guard(
        len({v for row in expected.values() for v in row}) == 4 * len(expected),
        "citation collision",
    )
    separate(view, expected, seed)
    return view, expected


def translate(packets, records):
    """Crosswalk for operator comparison only. Public serials are independent of document keys."""
    return {
        "B-" + k[2:]: dict(
            p,
            keys=[
                tuple((records[m]["serial"], v) for m, v in row) for row in p["keys"]
            ],
        )
        for k, p in packets.items()
    }
