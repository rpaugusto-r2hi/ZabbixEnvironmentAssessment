import os

from pathlib import Path

from modules.config_service import ConfigService
from modules.zabbix_service import ZabbixService


BASE_DIR = Path(__file__).resolve().parent


def main():

    ConfigService.load_env(BASE_DIR / ".env")

    service = ZabbixService(
        url=os.environ["ZABBIX_URL"],
        token=os.environ["ZABBIX_TOKEN"],
        timeout=60,
        verify_ssl=True,
        read_only=True
    )

    try:

        print("Zabbix version:", service.get_version())

        tests = [

            (
                "HOST - selectGroups",
                "host.get",
                {
                    "output": ["hostid"],
                    "selectGroups": ["groupid", "name"],
                    "limit": 1
                }
            ),

            (
                "HOST - selectHostGroups",
                "host.get",
                {
                    "output": ["hostid"],
                    "selectHostGroups": ["groupid", "name"],
                    "limit": 1
                }
            ),

            (
                "MAINTENANCE - selectGroups",
                "maintenance.get",
                {
                    "output": ["maintenanceid"],
                    "selectGroups": ["groupid", "name"],
                    "limit": 1
                }
            ),

            (
                "MAINTENANCE - selectHostGroups",
                "maintenance.get",
                {
                    "output": ["maintenanceid"],
                    "selectHostGroups": ["groupid", "name"],
                    "limit": 1
                }
            ),

            (
                "MAINTENANCE - selectHosts",
                "maintenance.get",
                {
                    "output": ["maintenanceid"],
                    "selectHosts": [
                        "hostid",
                        "host",
                        "name",
                        "status"
                    ],
                    "limit": 1
                }
            ),

            (
                "MAINTENANCE - selectTags",
                "maintenance.get",
                {
                    "output": [
                        "maintenanceid",
                        "tags_evaltype"
                    ],
                    "selectTags": "extend",
                    "limit": 1
                }
            )

        ]

        for name, method, params in tests:

            try:

                result = service.call(
                    method=method,
                    params=params
                )

                fields = (
                    list(result[0].keys())
                    if isinstance(result, list) and result
                    else []
                )

                print(
                    "[OK] {} | Fields: {}".format(
                        name,
                        fields
                    )
                )

            except Exception as error:

                print(
                    "[FAILED] {} | {}".format(
                        name,
                        error
                    )
                )

    finally:

        service.close()


if __name__ == "__main__":

    main()