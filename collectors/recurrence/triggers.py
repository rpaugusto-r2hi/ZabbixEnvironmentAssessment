class RecurrenceTriggerCollector:

    SEVERITIES = {
        0: "Not classified",
        1: "Information",
        2: "Warning",
        3: "Average",
        4: "High",
        5: "Disaster"
    }

    def __init__(self, service):
        self.service = service

    def collect(self, triggerids):

        if not triggerids:
            return {}

        params = {
            "triggerids": list(set(triggerids)),
            "output": [
                "triggerid",
                "description",
                "priority",
                "status",
                "value",
                "lastchange"
            ],
            "expandDescription": True,
            "selectHosts": [
                "hostid",
                "host",
                "name"
            ],
            "selectTags": [
                "tag",
                "value"
            ]
        }

        result = self.service.call(
            method="trigger.get",
            params=params
        )

        triggers = {}

        for row in result:

            triggerid = str(row["triggerid"])

            severity = int(row["priority"])

            triggers[triggerid] = {
                "triggerid": triggerid,
                "name": row["description"],
                "severity": severity,
                "severity_name": self.SEVERITIES.get(
                    severity,
                    "Unknown"
                ),
                "status": int(row["status"]),
                "value": int(row["value"]),
                "lastchange": int(row["lastchange"]),
                "hosts": row.get("hosts", []),
                "tags": row.get("tags", [])
            }

        return triggers