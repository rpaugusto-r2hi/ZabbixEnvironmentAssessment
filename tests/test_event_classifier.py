import json

from pathlib import Path

from modules.event_classifier import EventClassifier


BASE_DIR = Path(__file__).resolve().parent

classifier = EventClassifier(
    BASE_DIR / "config" / "classification_rules.json"
)


events = [
    {
        "eventid": "10001",
        "objectid": "50001",
        "name": "High CPU utilization",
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
                "tag": "Component",
                "value": "CPU"
            },
            {
                "tag": "COMPONENT",
                "value": "cpu"
            },
            {
                "tag": "class",
                "value": "os"
            }
        ]
    },
    {
        "eventid": "10002",
        "objectid": "50002",
        "name": "Network unavailable",
        "tags": [
            {
                "tag": "owner",
                "value": "BR TS NETWORK"
            },
            {
                "tag": "company",
                "value": "INTERFILE"
            },
            {
                "tag": "component",
                "value": "network"
            },
            {
                "tag": "component",
                "value": "health"
            },
            {
                "tag": "subcomponent",
                "value": "availability"
            }
        ]
    },
    {
        "eventid": "10003",
        "objectid": "50003",
        "name": "Unclassified event",
        "tags": []
    },
    {
        "eventid": "10004",
        "objectid": "50004",
        "name": "Event with unresolved macro",
        "tags": [
            {
                "tag": "owner",
                "value": "{$RESP}"
            },
            {
                "tag": "component",
                "value": "PROXY"
            }
        ]
    }
]


result = classifier.enrich(events)


# ========================================
# ASSERTIONS
# ========================================

assert result[0]["owner"] == [
    "br ts windows"
]

assert result[0]["company"] == [
    "atento"
]

assert result[0]["component"] == [
    "cpu"
]

assert result[0]["subcomponent"] == []

assert "class" not in classifier.classify(events[0])

assert result[1]["component"] == [
    "health",
    "network"
]

assert result[1]["tag_coverage"]["component"][
    "multiple_values"
] is True

assert result[2]["owner"] == []

assert result[2]["tag_coverage"]["owner"][
    "present"
] is False

assert classifier.get_dimension_values(
    result[2],
    "owner"
) == ["unclassified"]

assert result[3]["owner"] == [
    "{$resp}"
]

assert result[3]["component"] == [
    "proxy"
]


# ========================================
# OUTPUT
# ========================================

print(json.dumps(
    result,
    ensure_ascii=False,
    indent=4
))

print("\nAll assertions passed.")

print("Event Classifier validation: SUCCESS")