from modules.event_classifier import alert_group
import json
import re

from collections import Counter, defaultdict
from datetime import datetime, timedelta


class ITSMCorrelation:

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

    INCIDENT_PATTERN = re.compile(
        r"\bINC\d+\b",
        re.IGNORECASE
    )

    EXPLICIT_PATTERN = re.compile(
        r"\bincident_number\s*:\s*(INC\d+)\b",
        re.IGNORECASE
    )

    def __init__(
        self,
        top_limit=20,
        utc_offset_hours=-3
    ):

        self.top_limit = top_limit
        self.utc_offset_hours = utc_offset_hours

    # ========================================
    # INCIDENT EXTRACTION
    # ========================================

    @classmethod
    def extract_incident_details(cls, event):

        tag_incidents = set()
        explicit_incidents = set()
        comment_incidents = set()

        for tag in event.get("tags", []) or []:

            name = str(
                tag.get("tag", "")
            ).strip().lower()

            if name != "incident_number":
                continue

            value = str(
                tag.get("value", "")
            ).upper()

            tag_incidents.update(
                cls.INCIDENT_PATTERN.findall(value)
            )

        for acknowledge in (
            event.get("acknowledges", []) or []
        ):

            message = str(
                acknowledge.get("message", "")
            ).upper()

            explicit_incidents.update(
                cls.EXPLICIT_PATTERN.findall(message)
            )

            comment_incidents.update(
                cls.INCIDENT_PATTERN.findall(message)
            )

        correlated_incidents = (
            tag_incidents | explicit_incidents
        )

        referenced_incidents = (
            comment_incidents - correlated_incidents
        )

        if tag_incidents and explicit_incidents:
            source = "both"

        elif tag_incidents:
            source = "tag_only"

        elif explicit_incidents:
            source = "comment_only"

        else:
            source = "neither"

        return {
            "incident_numbers": sorted(
                correlated_incidents
            ),
            "tag_incidents": sorted(
                tag_incidents
            ),
            "explicit_comment_incidents": sorted(
                explicit_incidents
            ),
            "referenced_incidents": sorted(
                referenced_incidents
            ),
            "correlation_source": source,
            "itsm_correlated": bool(
                correlated_incidents
            )
        }

    # ========================================
    # BACKWARD COMPATIBILITY
    # ========================================

    @classmethod
    def extract_incidents(cls, event):

        details = cls.extract_incident_details(event)

        return details["incident_numbers"]

    # ========================================
    # HELPERS
    # ========================================

    @staticmethod
    def percentage(value, total):

        if not total:
            return None

        return round(value / total * 100, 2)

    @staticmethod
    def new_bucket():

        return {
            "events": set(),
            "correlated_events": set(),
            "incidents": set()
        }

    @staticmethod
    def update_bucket(
        bucket,
        eventid,
        incidents
    ):

        bucket["events"].add(eventid)

        if incidents:

            bucket["correlated_events"].add(
                eventid
            )

            bucket["incidents"].update(
                incidents
            )

    def summarize_bucket(self, bucket):

        events = len(bucket["events"])

        correlated = len(
            bucket["correlated_events"]
        )

        return {
            "events": events,
            "correlated_events": correlated,
            "non_correlated_events": (
                events - correlated
            ),
            "unique_incidents": len(
                bucket["incidents"]
            ),
            "correlation_rate_pct": self.percentage(
                correlated,
                events
            )
        }

    def build_dimension(self, buckets):

        result = []

        for value, bucket in buckets.items():

            row = {
                "value": value
            }

            row.update(
                self.summarize_bucket(bucket)
            )

            result.append(row)

        return sorted(
            result,
            key=lambda row: (
                -row["unique_incidents"],
                -row["events"],
                row["value"]
            )
        )

    def build_trend(self, buckets, field):

        result = []

        for value in sorted(buckets):

            row = {
                field: value
            }

            row.update(
                self.summarize_bucket(
                    buckets[value]
                )
            )

            result.append(row)

        return result

    # ========================================
    # ITSM ANALYSIS
    # ========================================

    def analyze(
        self,
        events,
        previous_period_incidents=None
    ):

        unique_events = {
            str(event["eventid"]): event
            for event in events
        }

        total_events = len(unique_events)

        correlated_events = 0
        multi_incident_events = 0
        events_with_references = 0

        unique_incidents = set()
        referenced_incidents = set()
        correlated_hosts = set()

        incident_events = defaultdict(set)

        source_distribution = Counter()

        incidents_per_event = Counter()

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

        # ====================================
        # EVENT PROCESSING
        # ====================================

        for eventid, event in unique_events.items():

            details = self.extract_incident_details(
                event
            )

            incidents = set(
                details["incident_numbers"]
            )

            references = set(
                details["referenced_incidents"]
            )

            source_distribution[
                details["correlation_source"]
            ] += 1

            incidents_per_event[
                str(len(incidents))
            ] += 1

            if references:

                events_with_references += 1

                referenced_incidents.update(
                    references
                )

            if incidents:

                correlated_events += 1

                unique_incidents.update(
                    incidents
                )

                if len(incidents) > 1:

                    multi_incident_events += 1

                for incident in incidents:

                    incident_events[incident].add(
                        eventid
                    )

            # ================================
            # DIMENSIONS
            # ================================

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
                        incidents
                    )

            # ================================
            # SEVERITY
            # ================================

            severity = self.SEVERITY_MAP.get(
                str(event.get("severity", "0")),
                "unknown"
            )

            self.update_bucket(
                severity_buckets[severity],
                eventid,
                incidents
            )

            # ================================
            # HOSTS
            # ================================

            for host in event.get("hosts", []) or []:

                hostid = str(
                    host.get("hostid", "")
                )

                if not hostid:
                    continue

                host_names[hostid] = host.get(
                    "name",
                    host.get("host", hostid)
                )

                self.update_bucket(
                    host_buckets[hostid],
                    eventid,
                    incidents
                )

                if incidents:

                    correlated_hosts.add(hostid)

            # ================================
            # TRIGGERS
            # ================================

            triggerid = str(
                event.get(
                    "objectid",
                    event.get("triggerid", "unknown")
                )
            )

            trigger_names[triggerid] = event.get(
                "name",
                "Unknown"
            )

            self.update_bucket(
                trigger_buckets[triggerid],
                eventid,
                incidents
            )

            # ================================
            # HISTORICAL TREND
            # ================================

            if event.get("clock"):

                event_date = (
                    datetime.utcfromtimestamp(
                        int(event["clock"])
                    )
                    + timedelta(
                        hours=self.utc_offset_hours
                    )
                )

                day = event_date.strftime(
                    "%Y-%m-%d"
                )

                month = event_date.strftime(
                    "%Y-%m"
                )

                self.update_bucket(
                    daily_buckets[day],
                    eventid,
                    incidents
                )

                self.update_bucket(
                    monthly_buckets[month],
                    eventid,
                    incidents
                )

        # ====================================
        # GLOBAL METRICS
        # ====================================

        event_incident_links = sum(
            len(value)
            for value in incident_events.values()
        )

        shared_incidents = sum(
            1
            for value in incident_events.values()
            if len(value) > 1
        )

        incident_variation = None

        if (
            previous_period_incidents is not None
            and previous_period_incidents > 0
        ):

            incident_variation = round(
                (
                    len(unique_incidents)
                    - previous_period_incidents
                )
                / previous_period_incidents * 100,
                2
            )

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

            if row["unique_incidents"]:

                top_hosts.append(row)

        top_hosts.sort(
            key=lambda row: (
                -row["unique_incidents"],
                -row["correlated_events"],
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

            if row["unique_incidents"]:

                top_triggers.append(row)

        top_triggers.sort(
            key=lambda row: (
                -row["unique_incidents"],
                -row["correlated_events"],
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
            "correlated_events": correlated_events,
            "non_correlated_events": (
                total_events - correlated_events
            ),
            "unique_incidents": len(
                unique_incidents
            ),
            "correlated_hosts": len(
                correlated_hosts
            ),
            "event_incident_links": (
                event_incident_links
            ),
            "multi_incident_events": (
                multi_incident_events
            ),
            "shared_incidents": shared_incidents,
            "correlation_rate_pct": self.percentage(
                correlated_events,
                total_events
            ),
            "events_per_incident": round(
                event_incident_links
                / len(unique_incidents),
                2
            ) if unique_incidents else None,
            "previous_period_incidents": (
                previous_period_incidents
            ),
            "incident_variation_pct": (
                incident_variation
            ),
            "correlation_quality": {
                "source_distribution": {
                    source: source_distribution[source]
                    for source in (
                        "tag_only",
                        "comment_only",
                        "both",
                        "neither"
                    )
                },
                "events_with_references": (
                    events_with_references
                ),
                "unique_referenced_incidents": len(
                    referenced_incidents
                ),
                "incidents_per_event_distribution": dict(
                    incidents_per_event
                )
            },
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