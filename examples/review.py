"""Produce a self-contained local case review with human checks independent of the solver."""

import json
import sys
from html import escape as esc
from pathlib import Path

CHECKS = {
    "03082062": (
        "Controller concentration",
        "Group receivables",
        "£3,602,000 − £1,399,000 − £48,000",
        2155000,
        "The ownership notification names the immediate parent. Account A is a simulated relationship to that parent. The rest of the group total stays outside this reconciliation.",
    ),
    "11779182": (
        "Liquidity at year end",
        "Cash at bank and in hand",
        "£16,569,747 − £1,237,000 − £1,238,000 + £534,000 − £300,000",
        14328747,
        "Of £534,000 in releases, £300,000 takes effect after the cutoff. Only £234,000 reduces the amount held at year end.",
    ),
    "15218543": (
        "Eligible stock",
        "Inventory",
        "£8,017,477 − £1,023,000 − £607,000 + £54,000",
        6441477,
        "The two excluded pools overlap. Adding £54,000 back once avoids counting those lots twice.",
    ),
}
HEADER = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ScandalBench · Research simulations</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f3ee;color:#142c30;font:16px/1.55 system-ui,sans-serif}
main{max-width:940px;margin:auto;padding:36px 20px 60px}
article{background:white;border:1px solid #d4dedb;padding:clamp(18px,4vw,40px);margin-top:28px;border-radius:12px}
h1,h2{font:normal clamp(34px,5vw,54px)/1.1 Georgia,serif;margin:10px 0 18px;letter-spacing:-.03em}
h2{font-size:32px}h3{font-size:18px;margin:20px 0 8px}
small,nav,label{font:bold 12px/1.5 system-ui;letter-spacing:.09em;text-transform:uppercase;color:#146e64}
aside{padding:14px 20px;background:#fff0d5;border-left:4px solid #c67726}
a{color:inherit;margin-right:19px}nav{margin-top:26px}
.anchor,.row{display:flex;justify-content:space-between;gap:12px;align-items:center;padding:13px 0}
.anchor{background:#e6f2ef;padding:14px;margin-top:14px}strong,b{font-variant-numeric:tabular-nums}
.row{border-bottom:1px solid #dde6e2}.row b,.anchor b{white-space:nowrap}em{display:block;color:#55696a;font-style:normal;font-size:14px}
details{margin-top:20px;background:#f4f6f6;padding:16px;border-radius:6px}summary{cursor:pointer;font-weight:650;color:#0e5f58}
code{overflow-wrap:anywhere;font-size:13px}p{max-width:78ch}footer{font-size:14px;color:#4b6062;margin-top:30px}
@media(max-width:550px){nav a{display:block;margin:8px 0}.anchor{display:block}.row{font-size:14px}}
</style><main><small>ScandalBench &nbsp; / &nbsp; Example review &nbsp; / &nbsp; 01</small><h1>Three reconciliation exercises</h1>
<aside><strong>Research simulations.</strong> The Companies House figures are real. All supplementary schedules, policies, transactions and discrepancies are invented for testing. No allegation is made about any company.</aside>
<nav>"""


def review(folder):
    html = HEADER + "".join(f'<a href="#c{no}">{v[0]}</a>' for no, v in CHECKS.items()) + "</nav>"
    for i, (no, (title, label, calc, total, explain)) in enumerate(CHECKS.items(), 1):
        case = json.loads((Path(folder) / no / "private.json").read_text(encoding="utf-8"))
        p = case["profile"]
        f = p["filing"]
        fact = case["selected"]["fact"]
        nodes = case["views"]["misstatement"]["nodes"]
        report = next(n for n in nodes if "policy" in n)
        claim = report["lines"][0]["amount"]
        error = claim - total
        if error != case["proof"]["signed_error_gbp"]:
            raise ValueError("manual check failed")
        html += f"""<article id="c{no}"><small>Case 0{i} &nbsp; · &nbsp; {f["period"]}</small><h2>{title}</h2>
        <strong>{esc(p["company"]["name"])}</strong> &nbsp; {no}
        <div class="anchor"><span><label>Filed balance</label><br>{label}</span><b>£{fact["value"]:,}</b></div>
        <h3>Simulated policy</h3><p>{esc(report["policy"])}</p>"""
        if p["controllers"]:
            parent = p["controllers"][0]
            html += f"<p>Registered controller &nbsp; <b>{esc(parent['name'])}</b> · {parent['parent']}</p>"
        for n in sorted(nodes, key=lambda n: n["prepared"]):
            for line in n["lines"]:
                html += f"""<div class="row"><span><em>{n["prepared"]} · {esc(n["title"])}</em>{esc(line["item"])}</span><b>£{line["amount"]:,}</b></div>"""
        word = "above" if error > 0 else "below"
        html += f"""<details><summary>Check the simulated discrepancy and controls</summary><p>{explain}</p>
        <strong>{calc} = £{total:,}</strong><p>The simulated claim is £{abs(error):,} {word} the reconciled amount.</p>"""
        for k in ("consistent", "insufficient"):
            for n in case["views"][k]["nodes"]:
                other = next(x for x in nodes if x["id"] == n["id"])
                for a, b in zip(n["lines"], other["lines"]):
                    if a != b:
                        action = "unavailable" if a["amount"] is None else f"£{a['amount']:,}"
                        html += f"<p><b>{k.title()} control</b> &nbsp; {esc(a['item'])} is {action}. The claim stays unchanged.</p>"
        html += f"""</details><details><summary>Inspect the filing reference</summary><p><code>{esc(f["origin"])}</code></p>
        <p><code>{esc(fact["tag"])} · {esc(fact["context"])} · GBP</code></p><p>SHA-256<br><code>{f["sha256"]}</code></p></details></article>"""
    return (
        html
        + "<footer>Companies House public data · Register snapshot dated 22 December 2026 · Generated locally for research review</footer></main></html>"
    )


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(review(sys.argv[1]), encoding="utf-8")
