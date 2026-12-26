"""Adaptive live-evidence baselines for an operator's frozen reader.json.

Run each method independently with up to 13 distinct requests per ledger.
The optional unrestricted counts measure the cost of identifying the live
option. Neither measure certifies a policy against counterfactual replies.
"""

import argparse
import json
from pathlib import Path

from scandalgen.confirmation.greedy import costs, report

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reader", type=Path, help="operator's reader.json")
    parser.add_argument(
        "--costs", action="store_true", help="report unrestricted query costs"
    )
    args = parser.parse_args()
    data = json.loads(args.reader.read_text(encoding="utf-8"))
    print(json.dumps((costs if args.costs else report)(data), sort_keys=True))
