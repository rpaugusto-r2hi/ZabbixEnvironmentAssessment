import os
import ssl
import smtplib
import mimetypes

from pathlib import Path
from email.message import EmailMessage


class EmailService:
    
    def __init__(self):
        self.server = (os.getenv("SMTP_HOST") or os.getenv("SMTP_SERVER"))
        self.sender = (os.getenv("SMTP_USERNAME") or os.getenv("SMTP_SENDER"))
        self.port = int(os.getenv("SMTP_PORT", "25"))
        self.timeout = int(os.getenv("SMTP_TIMEOUT", "30"))
        self.starttls = (os.getenv("SMTP_STARTTLS", "true").lower() == "true")
        self.verify_ssl = (os.getenv("SMTP_VERIFY_SSL", "true").lower() == "true")

        # ========================================
        # VALIDATE SMTP CONFIGURATION
        # ========================================
        if not self.server or not self.server.strip():
            raise ValueError("Missing SMTP configuration: SMTP_HOST")

        if not self.sender or not self.sender.strip():
            raise ValueError("Missing SMTP configuration: SMTP_USERNAME")

        if not 1 <= self.port <= 65535:
            raise ValueError("Invalid SMTP port.")

        if self.timeout <= 0:
            raise ValueError("Invalid SMTP timeout.")
    
    def send(self,subject,body,to_emails,cc_emails=None,attachments=None):
        cc_emails = cc_emails or []
        attachments = attachments or []

        recipients = list(dict.fromkeys(to_emails + cc_emails))

        if not to_emails:
            raise ValueError("Email recipients not configured.")

        msg = EmailMessage()

        msg["From"] = self.sender
        msg["To"] = ", ".join(to_emails)
        msg["Subject"] = subject

        if cc_emails:
            msg["Cc"] = ", ".join(cc_emails)

        msg.set_content(
            "Please view this report using an "
            "HTML-compatible email client."
        )

        msg.add_alternative(body,subtype="html")

        # ========================================
        # ATTACHMENTS
        # ========================================
        for attachment in attachments:
            path = Path(attachment)
            if not path.is_file():
                raise FileNotFoundError(str(path))

            content_type, encoding = (mimetypes.guess_type(str(path)))

            if content_type is None or encoding:
                content_type = "application/octet-stream"

            maintype, subtype = content_type.split("/", 1)

            msg.add_attachment(
                path.read_bytes(),
                maintype=maintype,
                subtype=subtype,
                filename=path.name
            )

        # ========================================
        # SMTP CONNECTION
        # ========================================
        with smtplib.SMTP(
            self.server,
            self.port,
            timeout=self.timeout
        ) as server:

            server.ehlo(self.server)

            if self.starttls:
                if self.verify_ssl:              
                    context = ssl.create_default_context()
                else:
                    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                    context.check_hostname = False
                    context.verify_mode = ssl.CERT_NONE

                server.starttls(context=context)
                server.ehlo(self.server)

            refused = server.send_message(msg,from_addr=self.sender,to_addrs=recipients)

            if refused:
                raise RuntimeError(
                    "SMTP refused one or more recipients. "
                    "Other recipients may have received the report."
                )

        return True