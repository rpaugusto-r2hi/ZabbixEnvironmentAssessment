from datetime import datetime, timezone


class PeriodManager:

    DEFAULT_DAYS = 7

    SUPPORTED_PERIODS = (7, 14, 28)

    SECONDS_PER_DAY = 86400

    @classmethod
    def build(cls, period_days=7, now=None):

        if period_days not in cls.SUPPORTED_PERIODS:

            raise ValueError(
                "Supported periods: 7, 14 and 28 days"
            )

        if now is None:

            now = int(
                datetime.now(timezone.utc).timestamp()
            )

        now = int(now)

        period_seconds = (
            period_days * cls.SECONDS_PER_DAY
        )

        current_start = now - period_seconds

        previous_start = (
            current_start - period_seconds
        )

        return {
            "period": "{}d".format(period_days),
            "period_days": period_days,
            "comparison_enabled": True,
            "collection_window_days": period_days * 2,

            "current": {
                "time_from": current_start,
                "time_till": now - 1
            },

            "previous": {
                "time_from": previous_start,
                "time_till": current_start - 1
            },

            "collection": {
                "time_from": previous_start,
                "time_till": now - 1
            }
        }

    @staticmethod
    def format_timestamp(timestamp):

        return datetime.fromtimestamp(
            timestamp,
            timezone.utc
        ).strftime("%Y-%m-%dT%H:%M:%SZ")

    @classmethod
    def split_events(cls, events, periods):

        current = []
        previous = []

        outside_period = 0
        invalid_timestamp = 0

        unique_events = {
            str(event["eventid"]): event
            for event in events
        }

        for event in unique_events.values():

            try:

                clock = int(event["clock"])

            except (
                KeyError,
                ValueError,
                TypeError
            ):

                invalid_timestamp += 1
                continue

            if (
                periods["current"]["time_from"]
                <= clock
                <= periods["current"]["time_till"]
            ):

                current.append(event)

            elif (
                periods["previous"]["time_from"]
                <= clock
                <= periods["previous"]["time_till"]
            ):

                previous.append(event)

            else:

                outside_period += 1

        return {
            "current": current,
            "previous": previous,
            "quality": {
                "total_unique_events": len(unique_events),
                "current_events": len(current),
                "previous_events": len(previous),
                "outside_period": outside_period,
                "invalid_timestamp": invalid_timestamp
            }
        }