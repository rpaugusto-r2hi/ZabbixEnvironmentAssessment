# modules/report_service.py

from datetime import datetime
from pathlib import Path
from reports.common import parse_timestamp

from modules.config_service import ConfigService
from modules.recipient_service import RecipientService
from modules.email_service import EmailService

BASE_DIR = Path(__file__).resolve().parents[1]


class ReportService:
    """Shared report generation and distribution; maintenance adapter."""

    def run(self, report_name, send=False, mode=None):
        ConfigService.load_env(BASE_DIR / ".env")
        config = ConfigService.load_report(report_name)

        if config.get("enabled") is not True:
            raise RuntimeError("Report is disabled.")

        recipients = None
        email_config = config.get("email", {})
        if send:
            if email_config.get("enabled") is not True:
                raise RuntimeError("Email sending is disabled in reports.json.")
            groups = email_config.get("recipients")
            if not isinstance(groups, list) or not groups:
                raise ValueError("Recipient groups must be configured.")
            recipients = RecipientService().resolve(groups)
            if not recipients["to"]:
                raise ValueError("No TO recipients configured.")

        if report_name == "maintenance":
            from maintenance import collect
            from reports.maintenance import generate
            data = collect(detailed=True)
            metadata = data.get("metadata", {})
            if metadata.get("collection_status") != "success":
                error = data.get("error") or {}
                raise RuntimeError("Collection failed: {} - {}".format(
                    error.get("code", "UNKNOWN_ERROR"),
                    error.get("message", "Collection not successful.")
                ))
            if metadata.get("metrics_missing") != 0:
                raise RuntimeError("Collection contains missing metrics.")
            if not isinstance(data.get("details"), dict):
                raise RuntimeError("Detailed inventory missing.")
            stamp = parse_timestamp(metadata["collected_at"])
            year, week, _ = stamp.isocalendar()
            subject = "[SRE] {} | Weekly Maintenance Report | {:04d}-W{:02d}".format(
                metadata["environment_id"], year, week
            )
            if mode == "simple":
                from reports.maintenance_simple import generate as generate_simple
                subject = "[SRE] {} | Weekly Zabbix Maintenance Report | {:04d}-W{:02d}".format(metadata["environment_id"], year, week)
                body_path, attachment_path = generate_simple(data, BASE_DIR / "data" / "reports")
            elif mode == "annual":
                from reports.maintenance_annual import generate as generate_annual
                subject = "[SRE] {} | Annual Maintenance Report | {:04d}".format(metadata["environment_id"], stamp.year)
                body_path, attachment_path = generate_annual(data, BASE_DIR / "data" / "reports")
            else:
                body_path, attachment_path = generate(data, BASE_DIR / "data" / "reports")
            body_path, attachment_path = Path(body_path), Path(attachment_path)
        elif report_name == "recurrence":
            from recurrence import collect
            from reports.recurrence import generate
            mode = mode or config.get("mode", "simple")
            if mode not in ("simple", "complete"):
                raise ValueError("Invalid recurrence mode.")
            limit = config.get("top_limit", 50) if mode == "simple" else config.get("complete_top_limit", 20)
            threshold = config.get("recurrence_threshold", 5)
            if type(limit) is not int or limit <= 0 or type(threshold) is not int or threshold <= 0:
                raise ValueError("Invalid recurrence limits.")
            if config.get("report_days", 7) != 7:
                raise ValueError("Recurrence requires a seven-day period.")
            data = collect(top_limit=limit, recurrence_threshold=threshold)
            metadata = data.get("metadata", {})
            if metadata.get("collection_status") != "success":
                error = data.get("error") or {}
                raise RuntimeError("Collection failed: {} - {}".format(error.get("code", metadata.get("collection_status")), error.get("message", "Incomplete recurrence inventory.")))
            start = datetime.strptime(data["period"]["start"][:10], "%Y-%m-%d")
            year, week, _ = start.isocalendar()
            subject = "[SRE] {} | Weekly Trigger Recurrence Report | {:04d}-W{:02d}".format(metadata["environment_id"], year, week)
            body_path, attachment_path = generate(data, BASE_DIR / "data" / "reports", report_mode=mode, top_limit=limit, simple_csv=False)
        elif report_name in ("operational", "governance"):
            from recurrence import collect
            from reports.weekly_management import generate
            if config.get("report_days", 7) != 7:
                raise ValueError("Weekly reports require seven days.")
            data = collect(rolling=False)
            metadata = data.get("metadata", {})
            if metadata.get("collection_status") != "success":
                raise RuntimeError("Weekly collection failed.")
            start = datetime.strptime(data["period"]["start"][:10], "%Y-%m-%d")
            year, week, _ = start.isocalendar()
            title = "Weekly Operational & ITSM Assessment" if report_name == "operational" else "Weekly Monitoring Governance"
            subject = "[SRE] {} | {} | {:04d}-W{:02d}".format(metadata["environment_id"], title, year, week)
            body_path, attachment_path = generate(data, BASE_DIR / "data" / "reports", report_name)
        else:
            raise ValueError("Report adapter not implemented: " + report_name)

        attachments = [attachment_path] if attachment_path is not None and email_config.get("attachment", True) is True else []
        if not body_path.is_file() or (attachment_path is not None and not attachment_path.is_file()):
            raise RuntimeError("Report files were not generated.")

        if send:
            body = body_path.read_text(encoding="utf-8-sig")
            if attachment_path is not None and not attachments:
                # Existing maintenance generator references the attachment in its body.
                raise ValueError("This report requires its attachment.")
            if EmailService().send(
                subject=subject, body=body,
                to_emails=recipients["to"], cc_emails=recipients["cc"],
                attachments=attachments
            ) is not True:
                raise RuntimeError("SMTP delivery was not confirmed.")

        return {
            "status": "sent" if send else "generated",
            "report": report_name,
            "collection_id": metadata["collection_id"],
            "subject": subject,
            "html": str(body_path),
            "attachment": str(attachment_path) if attachment_path is not None else None
        }
