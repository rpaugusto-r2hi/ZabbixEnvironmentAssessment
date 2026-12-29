import argparse
import subprocess
import sys

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent

VERSION = "2.0.0-alpha.4"

ASSESSMENTS = {
    "environment": "environment.py",
    "maintenance": "maintenance.py",
    "recurrence": "recurrence.py",
    "migration": "migration.py",
    "operational": "recurrence.py",
    "governance": "recurrence.py"
}


# ========================================
# APPLICATION ENTRY POINT
# ========================================

def main():

    parser = argparse.ArgumentParser(
        description="Zabbix Environment Assessment",
        epilog="Reporting: maintenance or recurrence --report / --send; recurrence --D14 / --D28 (JSON only)"
    )

    parser.add_argument(
        "--version",
        action="version",
        version=VERSION
    )

    parser.add_argument(
        "assessment",
        nargs="?",
        default="environment",
        choices=ASSESSMENTS.keys(),
        help="Assessment to execute"
    )

    args, remaining = parser.parse_known_args()

    if any(flag in remaining for flag in ('--D14', '--D28')):
        if args.assessment != 'recurrence':
            parser.error('Period flags require recurrence.')
        if '--report' in remaining or '--send' in remaining:
            parser.error('Period flags are for historical JSON only; weekly reports remain unchanged.')

    if args.assessment in ("operational", "governance") and not any(x in remaining for x in ("--report", "--send", "--help", "-h")):
        parser.error("Use --report or --send for this assessment.")

    if "--report" in remaining or "--send" in remaining or args.assessment in ("operational", "governance"):
        if args.assessment not in ("maintenance", "recurrence", "operational", "governance"):
            parser.error("Reporting is not available for this assessment.")
        report_parser = argparse.ArgumentParser(prog="main.py " + args.assessment)
        report_parser.add_argument("--report", action="store_true")
        report_parser.add_argument("--send", action="store_true")
        if args.assessment == "maintenance":
            modes = report_parser.add_mutually_exclusive_group()
            modes.add_argument("--simple", dest="mode", action="store_const", const="simple")
            modes.add_argument("--annual", dest="mode", action="store_const", const="annual")
        if args.assessment == "recurrence":
            modes = report_parser.add_mutually_exclusive_group()
            modes.add_argument("--simple", dest="mode", action="store_const", const="simple")
            modes.add_argument("--complete", dest="mode", action="store_const", const="complete")
        options = report_parser.parse_args(remaining)
        try:
            import json
            from modules.report_service import ReportService
            result = ReportService().run(args.assessment, send=options.send, mode=getattr(options, "mode", None))
            print(json.dumps(result, ensure_ascii=True))
            return 0
        except Exception as error:
            print("Report execution failed: {}".format(error), file=sys.stderr)
            return 1

    script = BASE_DIR / ASSESSMENTS[args.assessment]

    if not script.is_file():

        print(
            "Assessment not found: {}".format(script.name),
            file=sys.stderr
        )

        return 1

    # ========================================
    # EXECUTE ASSESSMENT
    # ========================================

    command = [
        sys.executable,
        str(script)
    ] + remaining

    try:

        result = subprocess.run(
            command,
            cwd=str(BASE_DIR)
        )

        return result.returncode

    except OSError as error:

        print(
            "Assessment execution failed: {}".format(error),
            file=sys.stderr
        )

        return 1


if __name__ == "__main__":

    sys.exit(main())