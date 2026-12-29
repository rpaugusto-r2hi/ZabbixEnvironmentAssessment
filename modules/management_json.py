# modules/management_json.py

import json

from datetime import datetime, timezone


class ManagementJSON:

    SCHEMA_VERSION = "1.0"

    COLLECTOR_VERSION = "2.0.0-alpha.1"

    def build(
        self,
        environment_id,
        zabbix_version,
        period,
        period_start,
        period_end,
        collection_duration,
        operational,
        itsm,
        recurrence=None
    ):

        recurrence = recurrence or {}

        statuses = [
            operational.get("status"),
            itsm.get("status")
        ]

        if recurrence:
            statuses.append(
                recurrence.get("status")
            )

        if all(s == "success" for s in statuses):

            collection_status = "success"

        elif any(s == "success" for s in statuses):

            collection_status = "partial"

        else:

            collection_status = "failed"

        return {
            "metadata": {
                "schema_version": self.SCHEMA_VERSION,
                "collector_version": self.COLLECTOR_VERSION,
                "environment_id": environment_id,
                "zabbix_version": zabbix_version,
                "collected_at": datetime.now(
                    timezone.utc
                ).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "collection_status": collection_status,
                "collection_duration": round(
                    collection_duration, 3
                ),
                "timezone": "America/Sao_Paulo",
                "period": period,
                "period_start": period_start,
                "period_end": period_end
            },
            "summary": {
                "total_events": operational.get(
                    "total_events"
                ),
                "unique_triggers": operational.get(
                    "unique_triggers"
                ),
                "recurring_triggers": operational.get(
                    "recurring_triggers"
                ),
                "affected_hosts": operational.get(
                    "affected_hosts"
                ),
                "recurrence_rate_pct": operational.get(
                    "recurrence_rate_pct"
                ),
                "period_variation_pct": operational.get(
                    "period_variation_pct"
                ),
                "correlated_events": itsm.get(
                    "correlated_events"
                ),
                "non_correlated_events": itsm.get(
                    "non_correlated_events"
                ),
                "unique_incidents": itsm.get(
                    "unique_incidents"
                ),
                "correlation_rate_pct": itsm.get(
                    "correlation_rate_pct"
                )
            },
            "recurrence": recurrence,
            "operational_insights": operational,
            "itsm_correlation": itsm
        }

    def integrate(self, payload, current, previous, config_path):
        from modules.event_classifier import EventClassifier
        from modules.operational_insights import OperationalInsights
        from modules.itsm_correlation import ITSMCorrelation
        from modules.monitoring_governance import MonitoringGovernance

        classifier = EventClassifier(config_path)
        current = classifier.enrich(current)
        previous = classifier.enrich(previous)
        days = payload['period']['days']
        legacy = payload['summary']
        for rows, expected in ((current, legacy['total_events']),
                               (previous, legacy['previous_total_events'])):
            if len({str(e['eventid']) for e in rows}) != expected:
                raise ValueError('Event totals mismatch')
        itsm = ITSMCorrelation()
        previous_itsm = itsm.analyze(previous)
        operational = OperationalInsights(minimum_occurrences=2).analyze(
            current, period_days=days, previous_period_events=len(previous))
        correlation = itsm.analyze(current, previous_period_incidents=
                                   previous_itsm['unique_incidents'])
        governance = MonitoringGovernance().analyze(current)
        previous_governance = MonitoringGovernance().analyze(previous)
        if previous_governance["status"] != "success" or previous_governance["total_events"] != legacy["previous_total_events"]:
            raise ValueError("Previous governance totals or status mismatch")
        governance["previous_coverage"] = {}
        governance["coverage_variation_pp"] = {}
        for key in ("owner", "company", "component", "subcomponent", "full_tag", "complete_tag", "classification", "governance"):
            field = key + "_coverage_pct"
            old = previous_governance[field]
            new = governance[field]
            governance["previous_coverage"][field] = old
            governance["coverage_variation_pp"][key] = round(new - old, 2) if new is not None and old is not None else None
        blocks = (operational, correlation, governance)
        if any(b['status'] != 'success' or b['total_events'] != legacy['total_events']
               for b in blocks):
            raise ValueError('Assessment totals or status mismatch')
        summary = dict(legacy)
        summary['high_recurrence_triggers'] = legacy['recurring_triggers']
        summary['high_recurrence_threshold'] = payload['collection']['recurrence_threshold']
        for key in ('affected_hosts', 'recurring_triggers', 'recurring_events',
                    'recurrence_rate_pct', 'minimum_occurrences', 'daily_average',
                    'active_events', 'recovered_events', 'unknown_recovery_events'):
            summary[key] = operational[key]
        for key in ('correlated_events', 'non_correlated_events', 'unique_incidents',
                    'correlation_rate_pct', 'incident_variation_pct', 'previous_period_incidents'):
            summary[key] = correlation[key]
        for key in ('owner_coverage_pct', 'company_coverage_pct', 'component_coverage_pct',
                    'subcomponent_coverage_pct', 'full_tag_coverage_pct', 'complete_tag_coverage_pct',
                    'classification_coverage_pct', 'classification_detail_pct', 'governance_coverage_pct',
                    'classified_events', 'classified_basic_events', 'classified_detailed_events',
                    'unclassified_events', 'ambiguous_classification_events', 'governance_tagged_events'):
            summary[key] = governance[key]
        payload.update(operational_insights=operational, itsm_correlation=correlation,
                       monitoring_governance=governance, management_summary=summary)
        payload['metadata']['management_schema_version'] = '2.0'
        return payload

    @staticmethod
    def serialize(payload, pretty=False):

        return json.dumps(
            payload,
            ensure_ascii=False,
            indent=4 if pretty else None,
            separators=None if pretty else (",", ":")
        )