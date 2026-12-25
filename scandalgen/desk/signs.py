"""What can speak against a claim of a whole report, and how to notice it.

A sign is a reason to check a claim and never proof that it is false. Five signs are in the report
and two outside it, in the filings and on the web. Each sign has a harmless double: figures that
came apart for a stated reason, figures that jump together, a limit that is kept, a remark that
sounds much the same, an event that was over by then or came later, a figure that a filing corrects
and a story that nobody stands by.
"""

from typing import NamedTuple

from ..model import guard
from .filings import filed_then, last_year
from .web import hits, in_the_news

IN_STEP, APART = 1.1, 1.4  # up to where two measures agree, and from where on they raise a doubt
FITS = {  # every sign, with the most that it may weigh where it does not speak against a claim
    "apart": IN_STEP,
    "late": IN_STEP,
    "limit": 1 / IN_STEP,
    "remark": 0,
    "event": 0,
    "filing": IN_STEP,
    "web": 0,
}
SIGNS = tuple(FITS)


class Clues(NamedTuple):
    """Everything that bears on one claim in a report and on the web. A # stands for a number."""

    first: str  # two measures that normally rise and fall together
    second: str
    more: str  # why the second one may have risen without the first, by so many percent
    less: str  # why it may have fallen
    limit: str  # what the claim cannot exceed
    event: tuple[str, str]  # what speaks against the claim while it goes on, and what ends it
    stories: tuple[str, str]  # what the web may say about it, whether it counts or not
    remarks: tuple[tuple[str, str], ...]  # each harmless one with one that speaks against the claim


CLUES = {
    "cash": Clues(
        first="Cash at bank",
        second="Interest received from banks",
        more="This year banks paid #% more interest on the same balance.",
        less="This year banks paid #% less interest on the same balance.",
        limit="The banks accept deposits of at most £# from the company.",
        event=(
            "The company announced that it could not pay its bills.",
            "The company announced that it could pay its bills again.",
        ),
        stories=(
            "A former clerk says that the company's bank accounts are almost empty.",
            "A restaurant says that the bank turned down the company's card.",
        ),
        remarks=(
            (
                "The finance team asked the auditors to write to the banks early.",
                "The finance team asked the auditors not to write to the banks.",
            ),
            (
                "The staff got their last pay of the year late because of a public holiday.",
                "The staff got their last pay of the year late because the bank accounts were "
                "empty.",
            ),
            (
                "A bank returned two of the company's cheques for lack of a signature.",
                "A bank returned two of the company's cheques for lack of money.",
            ),
        ),
    ),
    "stock_on_site": Clues(
        first="Stock",
        second="Fees paid to warehouses",
        more="This year warehouses charged #% more for the same goods.",
        less="This year warehouses charged #% less for the same goods.",
        limit="The warehouses have room for goods worth at most £#.",
        event=(
            "The warehouses moved goods out because of a flood.",
            "The warehouses took the goods back after the flood.",
        ),
        stories=(
            "A driver says that the company's warehouses were emptied one night.",
            "A guard says that most boxes in the company's warehouses are empty.",
        ),
        remarks=(
            (
                "Orders could not be filled in the last week of the year because the drivers were "
                "ill.",
                "Orders could not be filled in the last week of the year because goods were "
                "missing.",
            ),
            (
                "The auditors were let into the warehouses and took photographs of the goods.",
                "The auditors were not let into the warehouses and got photographs of the goods.",
            ),
            (
                "Neighbours saw lights in a warehouse at night because a switch was broken.",
                "Neighbours saw goods leave a warehouse at night in the last week of the year.",
            ),
        ),
    ),
    "stock_unpledged": Clues(
        first="Stock pledged to lenders",
        second="Interest paid on loans against stock",
        more="This year lenders charged #% more interest on the same loan.",
        less="This year lenders charged #% less interest on the same loan.",
        limit="The loan contracts let the company keep goods worth at most £# unpledged.",
        event=(
            "The company promised a lender its goods as security.",
            "The lender gave up its right to the company's goods.",
        ),
        stories=(
            "A lender says that the company's goods are its security for an old loan.",
            "A banker says that the company promised the same goods to several lenders.",
        ),
        remarks=(
            (
                "A lender offered the company a loan against goods that the company calls free.",
                "A lender asked the company not to sell goods that the company calls free.",
            ),
            (
                "The company asked the auditors to tell its lenders which goods it calls free.",
                "The company asked the auditors not to tell its lenders which goods it calls free.",
            ),
            (
                "A loan contract that the company had not mentioned came to an end years ago.",
                "A loan contract that the company had not mentioned names goods that it calls "
                "free.",
            ),
        ),
    ),
    "private_customers": Clues(
        first="Owed by private customers",
        second="Parcels delivered to private customers",
        more="This year private customers got smaller parcels, so the same goods took #% more of "
        "them.",
        less="This year private customers got larger parcels, so the same goods took #% fewer of "
        "them.",
        limit="No private customer may owe more than £#.",
        event=(
            "The company handed its private customers over to another company.",
            "The company took its private customers back from the other company.",
        ),
        stories=(
            "A family says that it got a bill as a private customer and never bought anything.",
            "A letter carrier says that some of the private customers' addresses do not exist.",
        ),
        remarks=(
            (
                "People on the list of private customers complained that nobody answers the "
                "telephone.",
                "People on the list of private customers complained that they never bought "
                "anything.",
            ),
            (
                "Letters to private customers went out late because nobody had bought stamps.",
                "Letters to private customers came back because nobody of that name lived there.",
            ),
            (
                "The sales team called private customers on the last night of the year to thank "
                "them.",
                "The sales team added private customers on the last night of the year to look "
                "better.",
            ),
        ),
    ),
    "trade_customers": Clues(
        first="Average discount for private customers",
        second="Average discount for trade customers",
        more="This year trade customers paid in advance, which made their discount #% larger.",
        less="This year trade customers paid in instalments, which made their discount #% smaller.",
        limit="No trade customer may get a discount of more than #%.",
        event=(
            "The company took over the management of a trade customer.",
            "The company handed back the management of the trade customer.",
        ),
        stories=(
            "A former manager says that a trade customer has the same owner as the company.",
            "A neighbour says that a trade customer is run from the company's own office.",
        ),
        remarks=(
            (
                "A manager of the company checks the orders that it gets from trade customers.",
                "A manager of the company signs orders on behalf of one of its trade customers.",
            ),
            (
                "Calls to a trade customer are answered by a machine at night and at weekends.",
                "Calls to a trade customer are answered at the company's own front desk.",
            ),
            (
                "Letters to a trade customer are delivered to the office that it moved to in "
                "spring.",
                "Letters to a trade customer are delivered to the home of the company's owner.",
            ),
        ),
    ),
    "fixed_assets": Clues(
        first="Items rented from leasing firms",
        second="Rent paid to leasing firms",
        more="This year leasing firms charged #% more rent for the same item.",
        less="This year leasing firms charged #% less rent for the same item.",
        limit="The company may own equipment worth at most £# and has to lease the rest.",
        event=(
            "The company agreed to sell its machines to a leasing firm.",
            "The company and the leasing firm called off the sale of the machines.",
        ),
        stories=(
            "A leasing firm says that machines in the company's hall are still its own.",
            "A mechanic says that a leasing firm pays for repairs of the company's machines.",
        ),
        remarks=(
            (
                "A leasing firm offered to buy machines that the company calls its own.",
                "A leasing firm asked for the return of machines that the company calls its own.",
            ),
            (
                "Machines that the company calls its own carry the labels of the firm that made "
                "them.",
                "Machines that the company calls its own carry the labels of a leasing firm.",
            ),
            (
                "The company asked a leasing firm to repair a rented machine before the audit.",
                "The company asked a leasing firm to take its labels off machines before the "
                "audit.",
            ),
        ),
    ),
    "payments": Clues(
        first="Average list price of equipment bought",
        second="Average price paid for equipment",
        more="This year the price paid for equipment included service, which made it #% higher.",
        less="This year the price paid for equipment left out delivery, which made it #% lower.",
        limit="The company may pay at most £# for one piece of equipment.",
        event=(
            "A director of the company joined the board of an equipment supplier.",
            "The director left the board of the equipment supplier.",
        ),
        stories=(
            "A former accountant says that a director owns one of the equipment suppliers.",
            "A visitor says that a director opened the new office of an equipment supplier.",
        ),
        remarks=(
            (
                "A director could not say when one of the equipment suppliers was founded.",
                "A director would not say who owns one of the equipment suppliers.",
            ),
            (
                "Staff say that one of the equipment suppliers is run by two brothers.",
                "Staff say that one of the equipment suppliers is run from a director's home.",
            ),
            (
                "The website of an equipment supplier names the company as one of its oldest "
                "customers.",
                "The website of an equipment supplier names a director of the company as its "
                "contact.",
            ),
        ),
    ),
    "acquisitions": Clues(
        first="Owed by group companies",
        second="Interest received from group companies",
        more="This year group companies paid #% more interest on the same debt.",
        less="This year group companies paid #% less interest on the same debt.",
        limit="The company may lend its group companies at most £#.",
        event=(
            "The company agreed to sell its group companies.",
            "The company called off the sale of its group companies.",
        ),
        stories=(
            "The former owner of a group company says that it was never sold to the company.",
            "A rival says that it has bought one of the company's group companies.",
        ),
        remarks=(
            (
                "The company could not say when it first met the former owner of a group company.",
                "The company could not show a contract with the former owner of a group company.",
            ),
            (
                "The manager of a group company had not been told about the new letterhead.",
                "The manager of a group company had not been told about any change of owner.",
            ),
            (
                "A group company has kept the name that its former owner had given it.",
                "A group company has sent all of its profits to its former owner.",
            ),
        ),
    ),
}
# What counts towards the limit of each claim. `at` gives an item in one year or one quarter.
USED = {
    "cash": lambda at, lines: at("Cash at bank"),
    "stock_on_site": lambda at, lines: at("Stock"),
    "stock_unpledged": lambda at, lines: at("Stock") - at("Stock pledged to lenders"),
    "private_customers": lambda at, lines: at("Owed by private customers") / lines,
    "trade_customers": lambda at, lines: at("Average discount for trade customers"),
    "fixed_assets": lambda at, lines: at("Fixed assets"),
    "payments": lambda at, lines: at("Average price paid for equipment"),
    "acquisitions": lambda at, lines: at("Owed by group companies"),
}


def say(sentence, number):
    return sentence.replace("#", f"{number:,}")


def heard(remarks, sentence):
    """The number that somebody said in this sentence. None if nobody did."""
    before, after = sentence.split("#")
    for remark in remarks:
        if remark.startswith(before) and remark.endswith(after):
            return int(remark[len(before) : -len(after)].replace(",", ""))
    return None


def gap(one, other):
    return max(one / other, other / one)


def growth(row):
    return row["this_year"] / row["last_year"]


def jump(row):
    """The last quarter against the average of the others."""
    *before, last = row["quarters"]
    return last * len(before) / sum(before)


def going_on(start, event):
    """Whether something had begun by the reporting date and had not ended yet."""
    past = [row["event"] for row in start["report"]["events"] if row["date"] <= start["close"]]
    begun, over = (text in past for text in event)
    return begun and not over


def table(start):
    return {row["item"]: row for row in start["report"]["rows"]}


def sources(start):
    """What lies open to everybody and bears on a whole report: last year's filings and the web."""
    if "filings" not in start:
        return []
    titles = [entry["title"] for entry in last_year(start["filings"])]
    return [*(("filing", title) for title in titles), ("web", start["company"]["name"])]


def weigh(start, read):
    """How strongly each sign speaks against each claim.

    `read` holds the filings and the searches of the web that somebody has opened. Whatever is not
    in there speaks against nothing.
    """
    rows, remarks, found = table(start), start["report"]["remarks"], {}
    then = {item: row["last_year"] for item, row in rows.items()}
    then |= filed_then(start["filings"], read)
    pages = hits(read)
    for claim in start["claims"]:
        name = claim["id"]
        clues = CLUES[name]
        first, second = rows[clues.first], rows[clues.second]
        more, less = (heard(remarks, sentence) or 0 for sentence in (clues.more, clues.less))
        used = USED[name](lambda item: rows[item]["this_year"], claim["lines"])
        found[name] = dict(
            apart=gap(growth(second), growth(first) * (100 + more - less) / 100),
            late=gap(jump(second), jump(first)),
            limit=used / heard(remarks, clues.limit),
            remark=APART * any(telling in remarks for _, telling in clues.remarks),
            event=APART * going_on(start, clues.event),
            filing=max(gap(row["last_year"], then[row["item"]]) for row in (first, second)),
            web=APART * any(in_the_news(start, pages, story) for story in clues.stories),
        )
    return found


def doubts(start, read):
    """The claims that something speaks against, each with the sign that does."""
    found = {}
    for name, weights in weigh(start, read).items():
        against = [sign for sign, weight in weights.items() if weight >= APART]
        others = all(weights[sign] <= FITS[sign] for sign in SIGNS if sign not in against)
        guard(others and len(against) < 2, "it is not clear what to doubt")
        found |= {name: sign for sign in against}
    return found


def skim(start):
    """The claims whose yearly figures came apart, whatever the remarks say about it."""
    rows = table(start)
    return [
        claim["id"]
        for claim in start["claims"]
        if gap(*(growth(rows[item]) for item in CLUES[claim["id"]][:2])) >= APART
    ]
