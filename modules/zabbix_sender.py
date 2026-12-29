import json

from modules.event_classifier import EventClassifier
from modules.itsm_correlation import ITSMCorrelation
from modules.operational_insights import OperationalInsights


events = [
    {
        "eventid": "10001",
        "objectid": "50001",
        "name": "High CPU utilization",
        "severity": "3",
        "clock": "1798459200",
        "r_eventid": "20001",
        "hosts": [
            {
                "hostid": "101",
                "host": "SERVER01"
            }
        ],
        "tags": [
            {
                "tag": "component",
                "value": "cpu"
            },
            {
                "tag": "incident_number",
                "value": "INC3135263"
            }
        ],
        "acknowledges": [
            {
                "message": "incident_number: INC3135263"
            }
        ]
    },
    {
        "eventid": "10002",
        "objectid": "50001",
        "name": "High CPU utilization",
        "severity": "3",
        "clock": "1798459300",
        "r_eventid": "20002",
        "hosts": [
            {
                "hostid": "101",
                "host": "SERVER01"
            }
        ],
        "tags": [],
        "acknowledges": [
            {
                "message": "incident_number: INC3135263"
            }
        ]
    },
    {
        "eventid": "10003",
        "objectid": "50002",
        "name": "Low disk space",
        "severity": "4",
        "clock": "1798459400",
        "r_eventid": "0",
        "hosts": [
            {
                "hostid": "102",
                "host": "SERVER02"
            }
        ],
        "tags": [],
        "acknowledges": []
    }
]


classifier = EventClassifier(
    "config/classification_rules.json"
)

events = classifier.enrich(events)


operational = OperationalInsights().analyze(
    events,
    period_days=1
)


itsm = ITSMCorrelation().analyze(events)


assert operational["total_events"] == 3
assert operational["unique_triggers"] == 2
assert operational["recurring_triggers"] == 1
assert operational["affected_hosts"] == 2

assert itsm["correlated_events"] == 2
assert itsm["non_correlated_events"] == 1
assert itsm["unique_incidents"] == 1
assert itsm["shared_incidents"] == 1
assert itsm["multi_incident_events"] == 0
assert itsm["correlation_rate_pct"] == 66.67

print(json.dumps(
    {
        "operational_insights": operational,
        "itsm_correlation": itsm
    },
    indent=4
))

print("\nAll assertions passed.")