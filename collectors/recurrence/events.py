from collections import Counter


class RecurrenceEventCollector:

    def __init__(self, service):

        self.service = service

    # ========================================
    # COLLECT PROBLEM EVENTS
    # ========================================

    def collect(self, time_from, time_till):

        params = {
            "source": 0,
            "object": 0,
            "value": 1,
            "time_from": int(time_from),
            "time_till": int(time_till),
            "output": ["objectid"]
        }

        result = self.service.call(
            method="event.get",
            params=params
        )

        # ========================================
        # VALIDATE API RESPONSE
        # ========================================

        if not isinstance(result, list):

            raise RuntimeError(
                "Invalid event collection response."
            )

        # ========================================
        # GROUP EVENTS BY TRIGGER
        # ========================================

        counter = Counter()

        for row in result:

            if not isinstance(row, dict) or "objectid" not in row:

                raise RuntimeError(
                    "Invalid event structure."
                )

            triggerid = str(row["objectid"])

            counter[triggerid] += 1

        # ========================================
        # BUILD RECURRENCE INVENTORY
        # ========================================

        events = [
            {
                "triggerid": triggerid,
                "occurrences": occurrences
            }
            for triggerid, occurrences in counter.items()
        ]

        # ========================================
        # SORT BY RECURRENCE
        # ========================================

        events.sort(
            key=lambda row: (
                -row["occurrences"],
                int(row["triggerid"])
            )
        )

        return events