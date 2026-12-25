"""What the company filed about earlier years. All of it is invented, apart from real filed totals.

A filing is the company's own word, so it settles nothing. But everybody can read it for good. If
the new report gives another figure for last year, a correction should say so. Where none does, that
speaks against the claim that rests on the figure.
"""

from math import exp

from .world import DRIFT, record, tidy

ANNUAL, CORRECTION = "10-K", "10-K/A"  # what companies in the US call the two forms
FORMS = {
    ANNUAL: ("Annual report", "The main figures for that year."),
    CORRECTION: (
        "Correction of annual report",
        "These figures were wrong in the annual report for that year. All others stand.",
    ),
}
# Days from the end of a year to its correction. The older one may be the newest filing of all.
LATE = {1: (100, 200), 2: (480, 560)}
CORRECTED = 2  # claims in every report whose figures of last year were put right by a correction


def earlier(day, years):
    """The same day in an earlier year. A 29th of February becomes the 28th."""
    return f"{int(day[:4]) - years}{day[4:]}".replace("-02-29", "-02-28")


def listing(w):
    """The annual reports for the last two years and their corrections, by date."""
    found = []
    for years, late in LATE.items():
        ended = earlier(w.close, years)
        for form, days in ((ANNUAL, (60, 90)), (CORRECTION, late)):
            title = f"{FORMS[form][0]} {ended[:4]}"
            filed = w.day(w.rng.randint(*days) - 365 * years)
            found.append(dict(form=form, title=title, year_to=ended, filed=filed))
    return sorted(found, key=lambda entry: entry["filed"])


def last_year(listed):
    """The filings about the year before the report."""
    ended = max(entry["year_to"] for entry in listed)
    return [entry for entry in listed if entry["year_to"] == ended]


def filed_then(listed, read):
    """Last year's figures by item, as the company filed them or as it corrected them later.

    `read` holds the filings that somebody has opened. What nobody has opened is left out.
    """
    figures = {}
    for entry in last_year(listed):  # by date, so a correction comes after what it corrects
        for row in read.get(("filing", entry["title"]), {"rows": ()})["rows"]:
            figures[row["item"]] = row["should_be"] if "should_be" in row else row["figure"]
    return figures


class Archive:
    """The filings around a whole report. Those for last year follow the figures in the report."""

    def __init__(self, w, stories, rows, signs):
        """`rows` belong to a report that speaks against nothing."""
        rng = w.rng
        self.name, self.stories, self.listed = w.name, stories, listing(w)
        rest = [name for name in stories if signs.get(name) != "filing"]
        self.corrected = rng.sample(rest, min(CORRECTED, len(rest)))
        # The database does not show what was really filed two years ago, so that is left out.
        final = {
            item: tidy(row["last_year"] * exp(rng.uniform(-0.5, 0.5)), row["unit"])
            for item, row in rows.items()
            if row["source"] != "filed accounts"
        }
        others = [stories[name].clues.second for name in stories if name not in self.corrected]
        more = {item: exp(rng.uniform(*DRIFT)) for item in others}
        last = last_year(self.listed)
        self.last, older = last, [entry for entry in self.listed if entry not in last]
        self.older = self.write(older, rows, final, more, others)

    def records(self, rows, signs):
        """Every filing by its key. Whatever a sign changes in the report was filed like that."""
        more, known = {}, []
        for name, story in self.stories.items():
            if name in self.corrected:
                known.append(story.clues.second)
            if name in self.corrected or signs.get(name) == "filing":
                more[story.clues.second] = story.more
        final = {item: row["last_year"] for item, row in rows.items()}
        return self.older | self.write(self.last, rows, final, more, known)

    def write(self, entries, rows, final, more, corrected):
        """An annual report and its correction. `more` says how far some figures were too high."""
        pages, unit = {}, {item: row["unit"] for item, row in rows.items()}
        first = {i: tidy(figure * more.get(i, 1), unit[i]) for i, figure in final.items()}
        for entry in entries:
            if entry["form"] == ANNUAL:
                lines = [dict(item=i, unit=unit[i], figure=first[i]) for i in sorted(first)]
            else:
                lines = [
                    dict(item=i, unit=unit[i], was=first[i], should_be=final[i])
                    for i in sorted(corrected)
                ]
            text = "Form {form}, filed on {filed} for the year to {year_to}. ".format(**entry)
            pages["filing", entry["title"]] = record(
                self.name,
                "public filing (simulated)",
                entry["title"],
                text + FORMS[entry["form"]][1],
                lines,
            )
        return pages
