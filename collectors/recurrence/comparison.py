class RecurrenceComparison:

    @staticmethod
    def compare(current_events, previous_events):

        current = {
            row["triggerid"]: row["occurrences"]
            for row in current_events
        }

        previous = {
            row["triggerid"]: row["occurrences"]
            for row in previous_events
        }

        triggerids = set(current) | set(previous)

        comparison = {}

        for triggerid in triggerids:

            current_count = current.get(triggerid, 0)

            previous_count = previous.get(triggerid, 0)

            difference = current_count - previous_count

            variation = None

            if previous_count > 0:

                variation = round(
                    difference / previous_count * 100,
                    2
                )

            if previous_count == 0 and current_count > 0:

                trend = "new"

            elif current_count == 0 and previous_count > 0:

                trend = "no_new_events"

            elif difference > 0:

                trend = "increased"

            elif difference < 0:

                trend = "decreased"

            else:

                trend = "stable"

            comparison[triggerid] = {
                "current_occurrences": current_count,
                "previous_occurrences": previous_count,
                "difference": difference,
                "variation_percent": variation,
                "trend": trend
            }

        return comparison