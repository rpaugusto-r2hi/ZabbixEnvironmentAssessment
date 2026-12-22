import argparse
import subprocess
import sys

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent

VERSION = "2.0.0-alpha.3"

ASSESSMENTS = {
    "environment": "environment.py",
    "maintenance": "maintenance.py",
    "recurrence": "recurrence.py",
    "migration": "migration.py"
}


# ========================================
# APPLICATION ENTRY POINT
# ========================================

def main():

    parser = argparse.ArgumentParser(
        description="Zabbix Environment Assessment",
        epilog="Reporting: maintenance or recurrence --report / --send"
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

    if "--report" in remaining or "--send" in remaining:
        if args.assessment not in ("maintenance", "recurrence"):
            parser.error("Reporting is available for maintenance and recurrence only.")
        report_parser = argparse.ArgumentParser(prog="main.py " + args.assessment)
        report_parser.add_argument("--report", action="store_true")
        report_parser.add_argument("--send", action="store_true")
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