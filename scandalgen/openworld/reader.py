"""One exact-reference interface for registry, source and simulation records."""

import re
from collections import defaultdict
from functools import lru_cache

from ..investigation.resolve import Registry
from ..support import guard

PAGE = 8
TOKEN = re.compile(r"(?<![A-Za-z0-9])[A-Za-z0-9]{4,48}(?![A-Za-z0-9])")
NUMBER = re.compile(r"[A-Z0-9]{8}")


def page(items, key, offset):
    guard(offset % PAGE == 0 and (not offset or offset < len(items)), "bad page")
    return {
        "items": items[offset : offset + PAGE],
        "next": f"{key}/{offset + PAGE}" if offset + PAGE < len(items) else None,
    }


def tokens(data):
    if isinstance(data, dict):
        for v in data.values():
            yield from tokens(v)
    elif isinstance(data, list):
        for v in data:
            yield from tokens(v)
    elif isinstance(data, str):
        yield from TOKEN.findall(data.upper())


class Reader:
    def __init__(self, graph, view):
        self.g = graph
        self.view = view
        self.reg = Registry(graph, view["start"]["close"])
        self.docs = view["documents"]
        self.c = view["context"]
        self.idx = defaultdict(list)
        self.adj = defaultdict(list)
        self.words = defaultdict(set)
        for a, role, b in self.c["links"]:
            self.adj[a].append(["out", role, b])
            self.adj[b].append(["in", role, a])
            if b.startswith("C:"):
                self.idx[b[2:]].append(a)
        for code, d in self.docs.items():
            no = d["publisher"]
            self.idx[no].append(code)
            self.adj["C:" + no].append(["out", "published", code])
            self.adj[code].append(["in", "published", "C:" + no])
        for source in (self.docs, self.c["nodes"]):
            for code, d in source.items():
                for word in tokens(d):
                    self.words[word].add(code)
        self._company = lru_cache(maxsize=512)(self._company)

    def _company(self, no):
        guard(NUMBER.fullmatch(no), "registration required")
        firm = self.reg.page(no)
        links = []
        for edge in self.g.edges("C:" + no):
            if edge["kind"] == "corporate_psc":
                outgoing = edge["from"] == "C:" + no
                links.append(
                    [
                        "out" if outgoing else "in",
                        edge["kind"],
                        edge["to" if outgoing else "from"],
                    ]
                )
            elif edge["kind"] == "filed":
                links.append(["out", "filed", edge["to"]])
        return firm, links

    def record(self, code):
        if code in self.docs:
            return self.docs[code]
        if code.startswith("C:"):
            return self._company(code[2:])[0]
        if code.startswith("F:"):
            doc = self.g.node(code)
            guard(doc["available"] <= self.view["start"]["close"], "future filing")
            return doc
        return self.c["nodes"][code]

    def header(self, code):
        d = self.record(code)
        return {
            "id": code,
            "kind": d.get("kind", "publication"),
            "title": d.get("title") or d.get("kind", "company"),
            "date": d.get("published")
            or d.get("available")
            or d.get("date")
            or d.get("effective"),
        }

    def ask(self, op, key=None):
        if op == "start" and key is None:
            return self.view["start"]
        if op == "lookup":
            guard(
                key
                and len(key) <= 121
                and key.isascii()
                and key.isprintable()
                and "*" not in key
                and "?" not in key,
                "registered name required",
            )
            firm = self.g.resolve(key)
            guard(firm["name"].upper() == key.upper(), "registered name required")
            return {"name": firm["name"], "number": firm["number"]}
        guard(
            key and re.fullmatch(r"[A-Za-z0-9:_.-]+(?:/[1-9][0-9]{0,6})?", key),
            "exact reference required",
        )
        k, sep, num = key.partition("/")
        i = int(num) if sep else 0
        if op == "company":
            firm, _ = self._company(k)
            controls = page(firm["controls"], k, i)
            return {name: v for name, v in firm.items() if name != "controls"} | {
                "controls": controls["items"],
                "more_controls": controls["next"] is not None,
                "next": controls["next"],
            }
        if op == "document" and not sep and not k.startswith("C:"):
            return self.record(k)
        if op == "links":
            if k.startswith("C:"):
                edges = self._company(k[2:])[1]
            elif k.startswith("F:"):
                edges = [["in", "filed", "C:" + self.record(k)["company"]]]
            else:
                self.record(k)
                edges = []
            return page(sorted(edges + self.adj.get(k, [])), k, i)
        if op == "search":
            guard(TOKEN.fullmatch(k), "single exact token required")
            hits = sorted(self.words.get(k.upper(), ()))
        elif op == "index":
            _, edges = self._company(k)
            hits = sorted(
                set(self.idx.get(k, []))
                | {b for _, role, b in edges if role == "filed"}
            )
        else:
            raise ValueError("unknown operation")
        data = page(hits, k, i)
        return {**data, "items": [self.header(v) for v in data["items"]]}
