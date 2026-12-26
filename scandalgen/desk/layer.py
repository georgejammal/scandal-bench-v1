"""The updated graph: everything that a case adds to the real one, as nodes and edges.

Nothing real is changed or repeated here. An entry, a director or an invented company is a node
under the id that the desk shows for it, so an answer and the graph speak of the same nodes. The
other nodes, such as a paper or a person, are never on show. Their ids say what they are.
"""

from ..graph import NOTICE
from .rules import who


class Layer:
    """The nodes and edges of one version of a case."""

    def __init__(self, case):
        self.start, self.web = case.start, case.web
        self.records = {"request": {}, "confirm": {}, "lookup": {}, "filing": {}}
        for (op, name), record in case.records.items():
            self.records[op][name] = record
        self.root = "C:" + self.start["company"]["number"]
        self.nodes, self.edges = {}, []
        self.lines = {}  # the lines behind the claims, by their refs
        self.companies()
        self.papers()
        self.claims()
        self.replies()
        self.surroundings()

    def node(self, key, kind, **parts):
        self.nodes.setdefault(key, {"id": key, "kind": kind, **parts})
        return key

    def edge(self, start, kind, end, **parts):
        self.edges.append({"from": start, "kind": kind, "to": end, **parts})

    def companies(self):
        """The invented companies with their owners, and the directors of the real one."""
        self.firms = {}  # by name and address, which is how a payment names a company
        for number, page in self.records["lookup"].items():
            firm, name = "C:" + number, page["title"].partition(" ")[2]
            if "id" in page:
                self.firms[name, page.get("address")] = firm
                address = {"address": page["address"]} if "address" in page else {}
                self.node(firm, "company", number=number, name=name, **address)
            for row in page["rows"]:
                if "director" in row:
                    self.edge(
                        firm, "has_director", self.node(kind="director", key=row["id"], **row)
                    )
                    self.edge(row["id"], "held_by", self.person(row["director"], row))
                elif "id" in page:  # who owns a real company is in the real graph already
                    dates = dict(since=row["from"], ended=row["to"])
                    self.edge(self.owner(firm, row), "owns", firm, shares=row["shares"], **dates)

    def owner(self, firm, row):
        known = who(row)
        if known is None:
            return self.node("undisclosed:" + firm, "undisclosed owner")
        return "C:" + known if isinstance(known, str) else self.person(row["owner"], row)

    def person(self, name, row):
        """One node for each person, on however many pages they are. A namesake is another one."""
        born = row["born"]
        key = f"person:{name}, born {born}"
        return self.node(key, "person", name=name, born=born, address=row["address"])

    def entries(self, source, rows):
        for row in rows:
            self.edge(source, "lists", self.node(kind="entry", key=row["id"], **row))

    def papers(self):
        for title, record in self.records["request"].items():
            paper = self.node("paper:" + title, record["kind"], title=title, text=record["text"])
            self.edge(self.root, "has_paper", paper)
            self.entries(paper, record["rows"])

    def claims(self):
        """What the company says, where it filed that and which lines stand behind it."""
        one = {"id": self.start["use_case"], **self.start.get("claim", {})}
        for claim in self.start.get("claims") or [one]:
            text, amount = claim["text"], claim["amount"]
            key = self.node("claim:" + claim["id"], "claim", text=text, amount=amount)
            self.edge(self.root, "has_claim", key)
            self.edge(key, "reported_in", claim["filed"]["source"])
            self.edge(key, "rests_on", "paper:" + claim["paper"])
            rows = self.records["request"][claim["paper"]]["rows"]
            self.lines |= {row["ref"]: row for row in rows}
        for line in self.lines.values():
            if "number" in line:
                self.edge(line["id"], "names", "C:" + line["number"])
            for (name, _), firm in self.firms.items():
                if name == line.get("supplier"):
                    self.edge(line["id"], "names", firm)

    def replies(self):
        """What outsiders say, entry by entry, and the line that each entry is about."""
        roles = {contact["name"]: contact["role"] for contact in self.start["contacts"]}
        for name, record in self.records["confirm"].items():
            says = dict(name=name, role=roles[name], text=record["text"])
            reply = self.node("reply:" + name, record["kind"], **says)
            self.edge(self.root, "has_reply", reply)
            self.entries(reply, record["rows"])
            for row in record["rows"]:
                self.edge(row["id"], "about", self.lines[row["ref"]]["id"])
                if firm := self.firms.get((row.get("paid_to"), row.get("address"))):
                    self.edge(row["id"], "paid", firm)

    def surroundings(self):
        """Everything that nobody can cite: the report, the filings and the pretend web."""
        found = {}
        if "report" in self.start:
            found["report"] = "report", dict(kind="internal report", **self.start["report"])
        for title, page in self.records["filing"].items():
            found["filing:" + title] = "filing", {k: v for k, v in page.items() if k != "from"}
        for i, page in enumerate(self.web, 1):
            found[f"web:{i}"] = "web_page", dict(kind="web page", **page)
        for key, (what, parts) in found.items():
            self.edge(self.root, "has_" + what, self.node(key, **parts))


def layer(case):
    """What one version of a case adds to the real graph, in the form that `Graph.apply` takes."""
    found = Layer(case)
    nodes, edges = list(found.nodes.values()), found.edges
    return dict(notice=NOTICE, base=case.base.id, root=found.root, nodes=nodes, edges=edges)
