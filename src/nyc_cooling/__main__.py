"""Command line: python -m nyc_cooling all"""

from __future__ import annotations

import argparse

from nyc_cooling import database, download, gap
from nyc_cooling.audit import run as audit


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m nyc_cooling")
    steps = parser.add_subparsers(dest="step", required=True)
    steps.add_parser("all", help="rebuild everything")
    step = steps.add_parser("audit", help="step 1: audit of the original model")
    step.add_argument("--part", choices=(*audit.PARTS, "summary"), help="run one part only")
    steps.add_parser("data", help="step 2: download public data, build and check the database")
    steps.add_parser("gap", help="step 3: when protection ends and who is missed")
    options = parser.parse_args()
    if options.step == "all":
        audit.run()
        download.run()
        database.run()
        gap.run()
    elif options.step == "data":
        download.run()
        database.run()
    elif options.step == "gap":
        gap.run()
    elif options.part == "summary":
        audit.summarise()
    else:
        audit.run(options.part)


if __name__ == "__main__":
    main()
