class RecurrenceHostCollector:

    def __init__(self, service):
        self.service = service

    def collect(self, hostids):

        if not hostids:
            return {}

        params = {
            "hostids": list(set(hostids)),
            "output": [
                "hostid",
                "host",
                "name",
                "status"
            ],
            "selectHostGroups": [
                "groupid",
                "name"
            ],
            "selectTags": [
                "tag",
                "value"
            ]
        }

        result = self.service.call(
            method="host.get",
            params=params
        )

        hosts = {}

        for row in result:

            hostid = str(row["hostid"])

            hosts[hostid] = {
                "hostid": hostid,
                "hostname": row["host"],
                "name": row["name"],
                "status": int(row["status"]),
                "hostgroups": row.get("hostgroups", []),
                "tags": row.get("tags", [])
            }

        return hosts