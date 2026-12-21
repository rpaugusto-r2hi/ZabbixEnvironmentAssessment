import argparse
import json

from pathlib import Path
from reports.recurrence import generate


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Zabbix Recurrence Report Generator"
    )

    parser.add_argument("input")

    parser.add_argument(
        "--output",
        default=str(
            Path(__file__).resolve().parent
            / "reports"
            / "output"
        )
    )

    # ========================================
    # REPORT MODE
    # ========================================

    mode = parser.add_mutually_exclusive_group()

    mode.add_argument(
        "--simple",
        dest="report_mode",
        action="store_const",
        const="simple",
        help="Generate simplified recurrence report"
    )

    mode.add_argument(
        "--complete",
        dest="report_mode",
        action="store_const",
        const="complete",
        help="Generate complete recurrence report"
    )

    parser.set_defaults(report_mode="simple")

    args = parser.parse_args()

    # ========================================
    # LOAD JSON
    # ========================================

    with open(args.input, encoding="utf-8-sig") as f:
        data = json.load(f)

    # ========================================
    # GENERATE REPORT
    # ========================================

    for path in generate(
        data,
        args.output,
        report_mode=args.report_mode
    ):
        print(path)