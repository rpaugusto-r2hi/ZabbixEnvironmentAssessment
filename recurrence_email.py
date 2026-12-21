import os
import sys
import json
import argparse

from pathlib import Path
from datetime import datetime

from modules.config_service import ConfigService
from modules.email_service import EmailService


BASE_DIR = Path(__file__).resolve().parent


def get_recipients(variable):

    return [
        email.strip()
        for email in os.getenv(variable, "").split(",")
        if email.strip()
    ]


def main():

    parser = argparse.ArgumentParser(
        description="Zabbix Recurrence Email Report"
    )

    parser.add_argument(
        "json_file",
        help="Recurrence assessment JSON file"
    )

    parser.add_argument(
        "--send",
        action="store_true",
        help="Send report via SMTP"
    )

    parser.add_argument(
        "--output",
        default=str(BASE_DIR / "reports" / "output"),
        help="Report output directory"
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
        help="Send simplified recurrence report"
    )

    mode.add_argument(
        "--complete",
        dest="report_mode",
        action="store_const",
        const="complete",
        help="Send complete recurrence report"
    )

    parser.set_defaults(report_mode="simple")

    args = parser.parse_args()

    try:

        ConfigService.load_env(BASE_DIR / ".env")

        # ========================================
        # LOAD ASSESSMENT
        # ========================================

        json_path = Path(args.json_file)

        with json_path.open(
            "r",
            encoding="utf-8-sig"
        ) as file:

            data = json.load(file)

        metadata = data["metadata"]

        if metadata["collection_status"] != "success":

            raise RuntimeError(
                "Report blocked: collection is not successful."
            )

        environment = metadata["environment_id"]

        if not environment or any(
            not (char.isalnum() or char in "_-")
            for char in environment
        ):
            raise ValueError(
                "Invalid environment identifier."
            )

        period_start = datetime.strptime(
            data["period"]["start"][:10],
            "%Y-%m-%d"
        )

        year, week, _ = period_start.isocalendar()

        week_id = "{}-W{:02d}".format(
            year,
            week
        )

        filename = "{}_Recurrence_{}".format(
            environment,
            week_id
        )

        report_mode = args.report_mode

        # ========================================
        # REPORT FILES
        # ========================================

        output_dir = Path(args.output)

        html_path = output_dir / (
            "{}_{}.html".format(
                filename,
                report_mode
            )
        )

        csv_path = output_dir / (
            filename + ".csv"
        )

        if not html_path.is_file():

            raise FileNotFoundError(
                "HTML report not found: {}".format(
                    html_path
                )
            )

        attachments = []

        if report_mode == "complete":
        
            if not csv_path.is_file():
            
                raise FileNotFoundError(
                    "CSV report not found: {}".format(
                        csv_path
                    )
                )

            attachments.append(csv_path)

        # ========================================
        # EMAIL CONFIGURATION
        # ========================================

        to_emails = get_recipients(
            "RECURRENCE_EMAIL_TO"
        )

        cc_emails = get_recipients(
            "RECURRENCE_EMAIL_CC"
        )

        subject = (
            "[SRE] {} | Weekly Trigger "
            "Recurrence Report | {}"
        ).format(
            environment,
            week_id
        )

        body = html_path.read_text(
            encoding="utf-8-sig"
        )

        enabled = (
            os.getenv(
                "RECURRENCE_EMAIL_ENABLED",
                "false"
            ).strip().lower() == "true"
        )

        # ========================================
        # DRY RUN
        # ========================================

        if not args.send:

            print(json.dumps({
                "status": "dry_run",
                "environment": environment,
                "week": week_id,
                "report_mode": report_mode,
                "subject": subject,
                "to": to_emails,
                "cc": cc_emails,
                "html": str(html_path),
                "attachment": str(csv_path),
                "email_enabled": enabled
            }, indent=2))

            return 0

        # ========================================
        # SEND VALIDATION
        # ========================================

        if not enabled:

            raise RuntimeError(
                "Email sending is disabled in .env"
            )

        if not to_emails:

            raise RuntimeError(
                "Email recipients not configured."
            )

        # ========================================
        # SEND EMAIL
        # ========================================

        service = EmailService()

        service.send(
            subject=subject,
            body=body,
            to_emails=to_emails,
            cc_emails=cc_emails,
            attachments=attachments
        )

        print(json.dumps({
            "status": "success",
            "environment": environment,
            "week": week_id,
            "report_mode": report_mode,
            "subject": subject,
            "html": html_path.name,
            "attachment": csv_path.name
        }, indent=2))

        return 0

    except Exception as error:

        print(json.dumps({
            "status": "failed",
            "report_mode": args.report_mode,
            "error": str(error)
        }, indent=2))

        return 1


if __name__ == "__main__":

    sys.exit(main())