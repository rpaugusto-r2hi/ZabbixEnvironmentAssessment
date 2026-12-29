import json

from pathlib import Path


class EventClassifier:

    SCHEMA_VERSION = "2.0"

    def __init__(self, config_path):
        path = Path(config_path)

        with path.open("r", encoding="utf-8") as file:
            self.config = json.load(file)

        self.dimensions = self.config["dimensions"]
        self.default_value = self.config.get("default_value","unclassified")
        self.normalization = self.config.get("normalization",{})

    # ========================================
    # NORMALIZATION
    # ========================================

    def normalize(self, value):
        if value is None:
            return ""

        value = str(value)
        if self.normalization.get("strip_whitespace", True):
            value = value.strip()

        if self.normalization.get("lowercase", True):
            value = value.lower()

        return value

    # ========================================
    # TAG EXTRACTION
    # ========================================

    def extract_tags(self, event):
        result = {}

        for tag in event.get("tags", []) or []:
            name = self.normalize(tag.get("tag", ""))
            value = tag.get("value", "")
            if not name or value is None:
                continue

            value = str(value).strip()
            if not value:
                continue

            result.setdefault(name, []).append(value)

        return result

    # ========================================
    # DIMENSION CLASSIFICATION
    # ========================================

    def classify(self, event):
        tags = self.extract_tags(event)
        result = {}
        coverage = {}

        for dimension, config in self.dimensions.items():
            if not config.get("enabled", True):
                continue

            values = []
            aliases = config.get("aliases", {})
            for tag_name in config.get("tags", []):
                tag_name = self.normalize(tag_name)
                for raw_value in tags.get(tag_name, []):
                    value = self.normalize(raw_value)
                    if not value:
                        continue

                    value = aliases.get(value, value)
                    values.append(value)

            if self.normalization.get("deduplicate", True):
                values = sorted(set(values))

            result[dimension] = values
            coverage[dimension] = {"present": bool(values),"multiple_values": len(set(values)) > 1}

        result["alert_classification"] = alert_classification(result)
        result["tag_coverage"] = coverage

        return result

    # ========================================
    # EVENT ENRICHMENT
    # ========================================

    def enrich(self, events):
        result = []

        for event in events:
            normalized_event = dict(event)
            normalized_event.update(self.classify(event))
            result.append(normalized_event)

        return result

    # ========================================
    # AGGREGATION SUPPORT
    # ========================================

    def get_dimension_values(self,event,dimension):
        values = event.get(dimension, [])

        if not values:
            return [self.default_value]

        return values

def alert_classification(event):
    """Canonical classification; never infer relationships between multiple tags."""
    components = sorted(set(event.get('component') or []))
    details = sorted(set(event.get('subcomponent') or [])) if components else []
    ambiguous = bool(details and (len(components) != 1 or len(details) != 1))
    status = ('unclassified' if not components else 'ambiguous' if ambiguous
              else 'classified_detailed' if details else 'classified_basic')
    return dict(component=components, subcomponent=details, classified=bool(components),
                detailed=bool(details), ambiguous=ambiguous, status=status)


def alert_group(event):
    a = alert_classification(event)
    # One lossless group per event, including ambiguous combinations.
    return json.dumps([a['component'], a['subcomponent'], a['status']],
                      ensure_ascii=False, separators=(',', ':'))
