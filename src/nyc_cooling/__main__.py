"""Command line: python -m nyc_cooling all"""

from __future__ import annotations

import argparse

from nyc_cooling import brief, database, download, gap, options, workbook
from nyc_cooling.audit import run as audit


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m nyc_cooling")
    steps = parser.add_subparsers(dest="step", required=True)
    steps.add_parser("all", help="rebuild everything")
    step = steps.add_parser("audit", help="step 1: audit of the original model")
    step.add_argument("--part", choices=(*audit.PARTS, "summary"), help="run one part only")
    steps.add_parser("data", help="step 2: download public data, build and check the database")
    steps.add_parser("gap", help="step 3: when protection ends and who is missed")
    steps.add_parser("options", help="step 4: cost per death avoided, chart and Excel model")
    steps.add_parser("brief", help="step 5: two-page brief (PDF) from the saved results")
    chosen = parser.parse_args()
    if chosen.step in ("all", "audit"):
        if chosen.step == "audit" and chosen.part == "summary":
            audit.summarise()
        else:
            audit.run(getattr(chosen, "part", None))
    if chosen.step in ("all", "data"):
        download.run()
        database.run()
    if chosen.step in ("all", "gap"):
        gap.run()
    if chosen.step in ("all", "options"):
        options.run()
        workbook.build(options.facts())
        print("Excel model written. Its values appear once Excel opens it, or after "
              "scripts/recalculate_workbook.ps1.")
    if chosen.step in ("all", "brief"):
        brief.build()


if __name__ == "__main__":
    main()
