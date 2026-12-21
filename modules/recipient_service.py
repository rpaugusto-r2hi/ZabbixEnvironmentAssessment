from pathlib import Path

from modules.config_service import ConfigService


BASE_DIR = Path(__file__).resolve().parents[1]


class RecipientService:

    def __init__(self):

        self.groups = ConfigService.load_json(
            BASE_DIR / "config" / "recipients.json"
        )

    @staticmethod
    def unique(addresses):

        result = {}

        for address in addresses:

            if not isinstance(address, str):

                raise ValueError(
                    "Invalid email address type."
                )

            address = address.strip()

            if address:

                if (
                    "@" not in address
                    or "\r" in address
                    or "\n" in address
                ):
                    raise ValueError(
                        "Invalid email address."
                    )

                result.setdefault(
                    address.casefold(),
                    address
                )

        return list(result.values())

    def resolve(self, group_names):

        to_emails = []
        cc_emails = []

        for name in group_names:

            if name not in self.groups:

                raise ValueError(
                    "Unknown recipient group: {}".format(name)
                )

            group = self.groups[name]

            for field in ("to", "cc"):

                addresses = group.get(field, [])

                if not isinstance(addresses, list):

                    raise ValueError(
                        "Invalid recipient list: {}".format(name)
                    )

                if field == "to":
                    to_emails.extend(addresses)
                else:
                    cc_emails.extend(addresses)

        to_emails = self.unique(to_emails)
        cc_emails = self.unique(cc_emails)

        to_keys = {
            address.casefold()
            for address in to_emails
        }

        cc_emails = [
            address
            for address in cc_emails
            if address.casefold() not in to_keys
        ]

        return {
            "to": to_emails,
            "cc": cc_emails
        }