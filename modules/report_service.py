from datetime import datetime
from pathlib import Path

from modules.config_service import ConfigService
from modules.recipient_service import RecipientService
from modules.email_service import EmailService

BASE_DIR = Path(__file__).resolve().parents[1]


class ReportService:
    """Shared report generation and distribution; maintenance adapter."""

    def run(self, report_name, send=False):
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
            stamp = datetime.fromisoformat(metadata["collected_at"].replace("Z", "+00:00"))
            year, week, _ = stamp.isocalendar()
            subject = "[SRE] {} | Weekly Maintenance Report | {:04d}-W{:02d}".format(
                metadata["environment_id"], year, week
            )
            body_path, attachment_path = generate(data, BASE_DIR / "data" / "reports")
            body_path, attachment_path = Path(body_path), Path(attachment_path)
        else:
            raise ValueError("Report adapter not implemented: " + report_name)

        attachments = [attachment_path] if email_config.get("attachment", True) is True else []
        if not body_path.is_file() or not attachment_path.is_file():
            raise RuntimeError("Report files were not generated.")

        if send:
            body = body_path.read_text(encoding="utf-8-sig")
            if not attachments:
                # Existing maintenance generator references the attachment in its body.
                raise ValueError("Maintenance email requires its HTML attachment.")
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
            "attachment": str(attachment_path)
        }
