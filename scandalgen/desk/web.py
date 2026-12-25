"""A pretend web. Every page is invented and says so, and nothing here goes online.

A page is a hint and never proof. In a case that names the claim, the pages accuse lines that may be
false and lines that never are. In a whole report every claim has a bad story to it. Most of them
mean nothing, because of who tells them, whom they are about or what the paper wrote later.
"""

import re
from itertools import cycle

from ..model import guard
from .payments import TOWNS
from .rules import claimed

NEWSPAPER, FORUM = "newspaper", "forum"
SITES = {
    NEWSPAPER: ("Courier", "Gazette", "Herald", "Post"),
    FORUM: ("Board", "Chat", "Corner", "Talk"),
}
# How a story can be told. Only the first way speaks against a claim.
STANDS, RUMOUR, NAMESAKE, WITHDRAWN = range(4)
# Said about one line of a claim. The words in brackets are columns of the company's list.
GOSSIP = {
    "cash": "Somebody at {bank} says that the company's account {ref} is empty.",
    "collateral": "A driver says that the goods in {ref} were sold long ago.",
    "connected": "A former manager says that {name} has the same owner as the company.",
    "customers": "A neighbour says that {name} never bought anything from it.",
    "payments": "A former accountant says that a director of the company owns {supplier}.",
    "acquisitions": "A rival says that it has bought {name} from the company.",
}
SMALL_TALK = (
    "A choir from the company sang at the town fair and won a basket of apples.",
    "A film crew used the company's car park for a night and left it very clean.",
    "A neighbour says that the company's front door has been painted bright yellow.",
    "A pair of owls has moved into the nest box on the roof of the company's office.",
    "A school says that it got forty old chairs from the company for its theatre.",
    "A visitor says that the company's canteen makes the best onion soup in town.",
    "The company held a chess evening for its neighbours, and a child won it.",
    "The company's oldest lift broke down, and everybody took the stairs for a week.",
)
# A search leaves out what is in nearly every name, in most questions or on every page.
IDLE = """a about an and any are at been being by company did do does for from had has have how in
is it its limited llp ltd number of on or plc s simulated that the there this to was were what when
where which who whose why with""".split()


def words(text):
    return set(re.findall(r"\w+", text.casefold())).difference(IDLE)


def browse(pages, query):
    """Every page that holds one of the words, the best match first and then the newest page."""
    wanted = words(query)
    guard(wanted, "query holds no word to look for")

    def match(page):
        return len(wanted & words(" ".join(page.values())))

    found = sorted(filter(match, pages), key=lambda page: page["text"])
    found.sort(key=lambda page: (match(page), page["date"]), reverse=True)
    return [dict(page) for page in found]


def hits(read):
    """Every page that a search has turned up so far. `read` holds whatever has been opened."""
    return [page for (op, _), found in read.items() if op == "web" for page in found["rows"]]


def firm(name, number):
    return f"{name} (company number {number})"


def in_the_news(start, pages, story):
    """Whether a newspaper tells this story about this very company and has not taken it back."""
    ours = firm(**start["company"])
    papers = [p for p in pages if f", {NEWSPAPER} " in p["site"] and ours in p["text"]]
    told = {page["site"] for page in papers if page["text"].endswith(story)}
    return bool(told - {page["site"] for page in papers if f'"{story}"' in page["text"]})


class Editor:
    """Writes pages about a company and about another one of the same name."""

    def __init__(self, w):
        self.rng, self.day = w.rng, w.day
        numbers = (f"SIM{n:05d}" for n in w.rng.sample(range(10**5), 100))
        stranger = next(number for number in numbers if ("lookup", number) not in w.records)
        self.ours, self.other = firm(w.name, w.number), firm(w.name, stranger)

    def slot(self, way):
        """Where and when a story is told, whatever the story is."""
        kind = FORUM if way == RUMOUR else NEWSPAPER
        site = f"{self.rng.choice(TOWNS)} {self.rng.choice(SITES[kind])}, {kind} (simulated)"
        first = -self.rng.randint(35, 120)
        later = first + self.rng.randint(5, 30)
        return way, site, self.day(first), self.day(later)

    def tell(self, slot, story, about=None):
        """The page with the story. If the paper took it back, there is a second page."""
        way, site, first, later = slot
        about = about or (self.other if way == NAMESAKE else self.ours)
        pages = [dict(site=site, date=first, text=f"This is about {about}. {story}")]
        if way == WITHDRAWN:
            sorry = f'On {first} we wrote: "{story}" That was wrong, and we take it back.'
            pages.append(dict(site=site, date=later, text=f"This is about {about}. {sorry}"))
        return pages


def gossip(w, draft):
    """The web of a case that names the claim. It is the same whatever the truth is.

    A newspaper and a forum accuse one line each. One of the two can be false and the other never
    is. The third page is about another company.
    """
    editor, rng = Editor(w), w.rng
    rows = w.records["request", draft.paper]["rows"]
    lines = {row["ref"]: row for row in rows if claimed(row, w.use_case)}
    can_fail = {line.ref for line in draft.fails}
    # If a payment went astray, that says nothing about the supplier on the list.
    kind = draft.fails[-1].key[0]
    weak = rng.choice([line.ref for line in draft.fails if line.key[0] == kind])
    fine, other = rng.sample([ref for ref in lines if ref not in can_fail], 2)
    accused = [lines[ref] for ref in (*w.shuffled([fine, weak]), other)]
    stories = [
        (way, GOSSIP[w.use_case].format(**line), None)
        for way, line in zip((STANDS, RUMOUR, NAMESAKE), accused)
    ]
    if w.use_case == "payments":
        # The forum's supplier has a page of its own, and so has a firm with a similar name.
        supplier = accused[1]["supplier"]
        board = [x["director"] for x in w.records["lookup", w.number]["rows"] if "director" in x]
        stories.append((STANDS, f"{rng.choice(board)} opened its new office.", supplier))
        similar = f"{supplier.split()[0]} & Sons (simulated)"
        stories.append((STANDS, "It moved to a larger office.", similar))
    return [page for way, *what in stories for page in editor.tell(editor.slot(way), *what)]


class Press:
    """The web around a whole report. Each claim has one bad story, and small talk fills it up."""

    def __init__(self, w, stories, signs):
        """`stories` holds the one that is told about each claim."""
        self.editor, self.stories = Editor(w), stories
        self.marked = [name for name in stories if signs.get(name) == "web"]
        others = w.shuffled([name for name in stories if name not in self.marked])
        talk = w.rng.sample(SMALL_TALK, 3)
        # The harmless ways take turns, so the way in which a story is told says nothing else.
        ways = w.shuffled([RUMOUR, NAMESAKE, WITHDRAWN])
        self.standing = talk[1:]
        given = zip([*others, talk[0], *self.marked], cycle(ways))
        self.slots = {key: self.editor.slot(way) for key, way in given}
        self.slots |= {key: self.editor.slot(STANDS) for key in self.standing}

    def pages(self, signs):
        """The same pages every time. A story that counts trades places with some small talk."""
        told = {key: self.stories.get(key, key) for key in self.slots}
        for name, talk in zip(self.marked, self.standing):
            if signs.get(name) == "web":
                told[name], told[talk] = told[talk], told[name]
        return [
            page for key, slot in self.slots.items() for page in self.editor.tell(slot, told[key])
        ]
