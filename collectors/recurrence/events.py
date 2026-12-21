class RecurrenceEventCollector:

    def __init__(self, service):
        self.service = service

    def collect(self, time_from, time_till):

        params = {
            "source": 0,
            "object": 0,
            "value": 1,
            "time_from": int(time_from),
            "time_till": int(time_till),
            "countOutput": True,
            "groupBy": "objectid",
            "sortfield": ["rowscount"],
            "sortorder": "DESC"
        }

        result = self.service.call(
            method="event.get",
            params=params
        )

        return [
            {
                "triggerid": str(row["objectid"]),
                "occurrences": int(row["rowscount"])
            }
            for row in result
        ]