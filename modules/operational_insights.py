from modules.event_classifier import alert_group
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta


class OperationalInsights:

    SCHEMA_VERSION = "2.0"

    DIMENSIONS = (
        "owner",
        "company",
        "component",
        "subcomponent",
        "alert_classification"
    )

    SEVERITY_MAP = {
        "0": "not_classified",
        "1": "information",
        "2": "warning",
        "3": "average",
        "4": "high",
        "5": "disaster"
    }

    def __init__(
        self,
        minimum_occurrences=2,
        top_limit=20,
        utc_offset_hours=-3
    ):

        if minimum_occurrences < 2:
            raise ValueError(
                "minimum_occurrences must be >= 2"
            )

        self.minimum_occurrences = minimum_occurrences
        self.top_limit = top_limit
        self.utc_offset_hours = utc_offset_hours

    # ========================================
    # HELPERS
    # ========================================

    @staticmethod
    def percentage(value, total):

        if not total:
            return None

        return round(value / total * 100, 2)

    @staticmethod
    def variation(current, previous):

        if previous is None or previous <= 0:
            return None

        return round(
            (current - previous) / previous * 100,
            2
        )

    @staticmethod
    def new_bucket():

        return {
            "events": set(),
            "hosts": set(),
            "triggers": Counter(),
            "recovered_events": 0,
            "active_events": 0,
            "unknown_recovery_events": 0
        }

    def update_bucket(
        self,
        bucket,
        eventid,
        triggerid,
        hostids,
        recovery_status
    ):

        if eventid in bucket["events"]:
            return

        bucket["events"].add(eventid)

        bucket["hosts"].update(hostids)

        if triggerid:
            bucket["triggers"][triggerid] += 1

        bucket[recovery_status] += 1

    def summarize_bucket(self, bucket):

        total_events = len(bucket["events"])

        recurring = {
            triggerid: count
            for triggerid, count
            in bucket["triggers"].items()
            if count >= self.minimum_occurrences
        }

        recurring_events = sum(
            recurring.values()
        )

        return {
            "events": total_events,
            "affected_hosts": len(
                bucket["hosts"]
            ),
            "unique_triggers": len(
                bucket["triggers"]
            ),
            "recurring_triggers": len(recurring),
            "recurring_events": recurring_events,
            "recurrence_rate_pct": self.percentage(
                recurring_events,
                total_events
            ),
            "recovered_events": (
                bucket["recovered_events"]
            ),
            "active_events": (
                bucket["active_events"]
            ),
            "unknown_recovery_events": (
                bucket["unknown_recovery_events"]
            )
        }

    def build_dimension(self, buckets):

        result = []

        for value, bucket in buckets.items():

            row = {"value": value}

            row.update(
                self.summarize_bucket(bucket)
            )

            result.append(row)

        return sorted(
            result,
            key=lambda row: (
                -row["events"],
                row["value"]
            )
        )

    def build_trend(self, buckets, field):

        result = []

        for value in sorted(buckets):

            row = {field: value}

            row.update(
                self.summarize_bucket(
                    buckets[value]
                )
            )

            result.append(row)

        return result

    # ========================================
    # RECOVERY STATUS
    # ========================================

    @staticmethod
    def get_recovery_status(event):

        recovery_id = event.get("r_eventid")

        if recovery_id is None:
            return "unknown_recovery_events"

        recovery_id = str(recovery_id).strip()

        if recovery_id == "0":
            return "active_events"

        if recovery_id.isdigit():
            return "recovered_events"

        return "unknown_recovery_events"

    # ========================================
    # OPERATIONAL ANALYSIS
    # ========================================

    def analyze(
        self,
        events,
        period_days,
        previous_period_events=None,
        utc_offset_hours=None
    ):

        offset = (
            self.utc_offset_hours
            if utc_offset_hours is None
            else utc_offset_hours
        )

        unique_events = {
            str(event["eventid"]): event
            for event in events
        }

        global_bucket = self.new_bucket()

        dimensions = {
            dimension: defaultdict(self.new_bucket)
            for dimension in self.DIMENSIONS
        }

        severity_buckets = defaultdict(
            self.new_bucket
        )

        host_buckets = defaultdict(
            self.new_bucket
        )

        trigger_buckets = defaultdict(
            self.new_bucket
        )

        daily_buckets = defaultdict(
            self.new_bucket
        )

        monthly_buckets = defaultdict(
            self.new_bucket
        )

        host_names = {}
        trigger_names = {}

        unknown_timestamp_events = 0

        # ====================================
        # EVENT PROCESSING
        # ====================================

        for eventid, event in unique_events.items():

            triggerid = event.get(
                "objectid",
                event.get("triggerid")
            )

            triggerid = (
                str(triggerid)
                if triggerid
                else None
            )

            recovery_status = (
                self.get_recovery_status(event)
            )

            hostids = set()

            for host in event.get("hosts", []) or []:

                hostid = str(
                    host.get("hostid", "")
                ).strip()

                if not hostid:
                    continue

                hostids.add(hostid)

                host_names[hostid] = (
                    host.get("name")
                    or host.get("host")
                    or hostid
                )

            # Global metrics

            self.update_bucket(
                global_bucket,
                eventid,
                triggerid,
                hostids,
                recovery_status
            )

            # Operational dimensions

            for dimension in self.DIMENSIONS:

                values = event.get(
                    dimension,
                    []
                ) or ["unclassified"]

                if dimension == "alert_classification":
                    values = [alert_group(event)]

                for value in set(values):

                    self.update_bucket(
                        dimensions[dimension][value],
                        eventid,
                        triggerid,
                        hostids,
                        recovery_status
                    )

            # Severity

            severity = self.SEVERITY_MAP.get(
                str(event.get("severity", "")),
                "unknown"
            )

            self.update_bucket(
                severity_buckets[severity],
                eventid,
                triggerid,
                hostids,
                recovery_status
            )

            # Hosts

            for hostid in hostids:

                self.update_bucket(
                    host_buckets[hostid],
                    eventid,
                    triggerid,
                    {hostid},
                    recovery_status
                )

            # Triggers

            if triggerid:

                trigger_names[triggerid] = (
                    event.get("name", "Unknown")
                )

                self.update_bucket(
                    trigger_buckets[triggerid],
                    eventid,
                    triggerid,
                    hostids,
                    recovery_status
                )

            # Historical trend

            try:

                event_date = (
                    datetime.utcfromtimestamp(
                        int(event["clock"])
                    )
                    + timedelta(hours=offset)
                )

            except (
                KeyError,
                TypeError,
                ValueError,
                OverflowError,
                OSError
            ):

                unknown_timestamp_events += 1
                continue

            day = event_date.strftime("%Y-%m-%d")

            month = event_date.strftime("%Y-%m")

            self.update_bucket(
                daily_buckets[day],
                eventid,
                triggerid,
                hostids,
                recovery_status
            )

            self.update_bucket(
                monthly_buckets[month],
                eventid,
                triggerid,
                hostids,
                recovery_status
            )

        # ====================================
        # GLOBAL SUMMARY
        # ====================================

        summary = self.summarize_bucket(
            global_bucket
        )

        total_events = summary.pop("events")

        # ====================================
        # HOST RANKING
        # ====================================

        top_hosts = []

        for hostid, bucket in host_buckets.items():

            row = {
                "hostid": hostid,
                "hostname": host_names[hostid]
            }

            row.update(
                self.summarize_bucket(bucket)
            )

            top_hosts.append(row)

        top_hosts.sort(
            key=lambda row: (
                -row["events"],
                row["hostid"]
            )
        )

        # ====================================
        # TRIGGER RANKING
        # ====================================

        top_triggers = []

        for triggerid, bucket in (
            trigger_buckets.items()
        ):

            row = {
                "triggerid": triggerid,
                "trigger": trigger_names[triggerid]
            }

            row.update(
                self.summarize_bucket(bucket)
            )

            top_triggers.append(row)

        top_triggers.sort(
            key=lambda row: (
                -row["events"],
                row["triggerid"]
            )
        )

        # ====================================
        # RESULT
        # ====================================

        result = {
            "schema_version": self.SCHEMA_VERSION,
            "status": "success",
            "total_events": total_events,
            "minimum_occurrences": (
                self.minimum_occurrences
            ),
            "daily_average": round(
                total_events / period_days,
                2
            ) if period_days > 0 else None,
            "previous_period_events": (
                previous_period_events
            ),
            "period_variation_pct": self.variation(
                total_events,
                previous_period_events
            ),
            "unknown_timestamp_events": (
                unknown_timestamp_events
            ),
            "by_severity": self.build_dimension(
                severity_buckets
            ),
            "top_hosts": top_hosts[
                :self.top_limit
            ],
            "top_triggers": top_triggers[
                :self.top_limit
            ],
            "daily_trend": self.build_trend(
                daily_buckets,
                "date"
            ),
            "monthly_trend": self.build_trend(
                monthly_buckets,
                "month"
            )
        }

        result.update(summary)

        for dimension in self.DIMENSIONS:

            result["by_" + dimension] = (
                self.build_dimension(
                    dimensions[dimension]
                )
            )

        for row in result['by_alert_classification']:
            components, details, status = json.loads(row['value'])
            row.update(component=components, subcomponent=details, classification_status=status)
        return result