import os
import json

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]


class ConfigService:

    # ========================================
    # LOAD ENVIRONMENT CONFIGURATION
    # ========================================

    @staticmethod
    def load_env(file_path):

        path = Path(file_path)

        if not path.is_file():

            raise FileNotFoundError(
                "Configuration file not found: {}".format(path)
            )

        with path.open(
            mode="r",
            encoding="utf-8-sig"
        ) as file:

            for line in file:

                line = line.strip()

                if not line or line.startswith("#"):
                    continue

                if "=" not in line:
                    continue

                key, value = line.split("=", 1)

                key = key.strip()
                value = value.strip()

                if not key:
                    continue

                if (
                    len(value) >= 2
                    and value[0] == value[-1]
                    and value[0] in ("'", '"')
                ):

                    value = value[1:-1]

                os.environ.setdefault(key, value)

    # ========================================
    # LOAD JSON CONFIGURATION
    # ========================================

    @staticmethod
    def load_json(file_path):

        path = Path(file_path)

        if not path.is_file():

            raise FileNotFoundError(
                "Configuration file not found: {}".format(path)
            )

        with path.open(
            mode="r",
            encoding="utf-8-sig"
        ) as file:

            data = json.load(file)

        if not isinstance(data, dict):

            raise ValueError(
                "Invalid JSON configuration: {}".format(path)
            )

        return data

    # ========================================
    # LOAD REPORT CONFIGURATION
    # ========================================

    @staticmethod
    def load_report(report_name):

        reports = ConfigService.load_json(
            BASE_DIR / "config" / "reports.json"
        )

        if report_name not in reports:

            raise ValueError(
                "Unknown report: {}".format(report_name)
            )

        config = reports[report_name]

        if not isinstance(config, dict):

            raise ValueError(
                "Invalid report configuration: {}".format(
                    report_name
                )
            )

        return config