import json

from pathlib import Path

from modules.event_classifier import EventClassifier
from modules.itsm_correlation import ITSMCorrelation


BASE_DIR = Path(__file__).resolve().parent


classifier = EventClassifier(
    BASE_DIR / "config" / "classification_rules.json"
)


events = [
    {
        "eventid": "10001",
        "objectid": "50001",
        "name": "High CPU utilization",
        "severity": "3",
        "clock": "1798459200",
        "hosts": [
            {
                "hostid": "101",
                "host": "SERVER01"
            }
        ],
        "tags": [
            {
                "tag": "owner",
                "value": "BR TS WINDOWS"
            },
            {
                "tag": "company",
                "value": "ATENTO"
            },
            {
                "tag": "component",
                "value": "CPU"
            },
            {
                "tag": "incident_number",
                "value": "INC1000001"
            }
        ],
        "acknowledges": [
            {
                "message": (
                    "incident_number: INC1000001"
                )
            }
        ]
    },
    {
        "eventid": "10002",
        "objectid": "50001",
        "name": "High CPU utilization",
        "severity": "3",
        "clock": "1798459300",
        "hosts": [
            {
                "hostid": "101",
                "host": "SERVER01"
            }
        ],
        "tags": [
            {
                "tag": "owner",
                "value": "BR TS WINDOWS"
            },
            {
                "tag": "company",
                "value": "ATENTO"
            },
            {
                "tag": "component",
                "value": "cpu"
            }
        ],
        "acknowledges": [
            {
                "message": (
                    "incident_number: INC1000001"
                )
            },
            {
                "message": (
                    "incident_number: INC1000002"
                )
            }
        ]
    },
    {
        "eventid": "10003",
        "objectid": "50002",
        "name": "Low disk space",
        "severity": "4",
        "clock": "1798459400",
        "hosts": [
            {
                "hostid": "102",
                "host": "SERVER02"
            }
        ],
        "tags": [
            {
                "tag": "owner",
                "value": "TS-BR UNIX"
            },
            {
                "tag": "company",
                "value": "INTERFILE"
            },
            {
                "tag": "component",
                "value": "storage"
            }
        ],
        "acknowledges": [
            {
                "message": (
                    "Related to previous INC9999999"
                )
            }
        ]
    },
    {
        "eventid": "10004",
        "objectid": "50003",
        "name": "Network unavailable",
        "severity": "4",
        "clock": "1798459500",
        "hosts": [
            {
                "hostid": "103",
                "host": "SERVER03"
            }
        ],
        "tags": [
            {
                "tag": "component",
                "value": "network"
            },
            {
                "tag": "component",
                "value": "health"
            },
            {
                "tag": "incident_number",
                "value": "INC1000003"
            }
        ],
        "acknowledges": []
    }
]


# ========================================
# NORMALIZATION
# ========================================

events = classifier.enrich(events)


# ========================================
# ITSM CORRELATION
# ========================================

correlation = ITSMCorrelation()

result = correlation.analyze(
    events,
    previous_period_incidents=4
)


# ========================================
# ASSERTIONS
# ========================================

assert result["status"] == "success"

assert result["total_events"] == 4

assert result["correlated_events"] == 3

assert result["non_correlated_events"] == 1

assert result["unique_incidents"] == 3

assert result["event_incident_links"] == 4

assert result["multi_incident_events"] == 1

assert result["shared_incidents"] == 1

assert result["correlated_hosts"] == 2

assert result["correlation_rate_pct"] == 75.0

assert result["events_per_incident"] == 1.33

assert result["incident_variation_pct"] == -25.0


quality = result["correlation_quality"]

assert quality["events_with_references"] == 1

assert quality["unique_referenced_incidents"] == 1

assert quality["source_distribution"] == {
    "tag_only": 1,
    "comment_only": 1,
    "both": 1,
    "neither": 1
}


# ========================================
# DIMENSION VALIDATION
# ========================================

owners = {
    row["value"]: row
    for row in result["by_owner"]
}

assert owners["br ts windows"]["events"] == 2

assert owners["br ts windows"][
    "unique_incidents"
] == 2

assert owners["ts-br unix"][
    "unique_incidents"
] == 0

assert owners["unclassified"][
    "unique_incidents"
] == 1


components = {
    row["value"]: row
    for row in result["by_component"]
}

assert components["network"][
    "unique_incidents"
] == 1

assert components["health"][
    "unique_incidents"
] == 1


# ========================================
# EMPTY COLLECTION
# ========================================

empty = correlation.analyze([])

assert empty["total_events"] == 0

assert empty["unique_incidents"] == 0

assert empty["correlation_rate_pct"] is None


# ========================================
# DUPLICATE EVENT VALIDATION
# ========================================

duplicated = correlation.analyze(
    events + [events[0]]
)

assert duplicated["total_events"] == 4

assert duplicated["unique_incidents"] == 3

assert duplicated["event_incident_links"] == 4


# ========================================
# OUTPUT
# ========================================

output_dir = BASE_DIR / "output"

output_dir.mkdir(
    parents=True,
    exist_ok=True
)

output_file = (
    output_dir / "itsm_correlation_test.json"
)

with output_file.open(
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        result,
        file,
        ensure_ascii=False,
        indent=4
    )

print(json.dumps(
    result,
    ensure_ascii=False,
    indent=4
))

print("\nAll assertions passed.")

print("ITSM Correlation validation: SUCCESS")

print("Output: {}".format(output_file))