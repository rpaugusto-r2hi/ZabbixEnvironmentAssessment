from collections import Counter, defaultdict

from modules.itsm_correlation import ITSMCorrelation


class EventTagAssessment:

    SCHEMA_VERSION = "1.2"

    def __init__(
        self,
        component_tags=None,
        subcomponent_tags=None
    ):

        self.component_tags = set(
            component_tags or [
                "component",
                "componente"
            ]
        )

        self.subcomponent_tags = set(
            subcomponent_tags or [
                "subcomponent",
                "subcomponente",
                "sub_component",
                "sub-component"
            ]
        )

    @staticmethod
    def normalize(value):

        return str(value).strip().lower()

    @staticmethod
    def percentage(value, total):

        if not total:
            return None

        return round(value / total * 100, 2)

    def analyze(self, events):

        events = {
            str(event["eventid"]): event
            for event in events
        }

        total = len(events)

        tag_names = Counter()

        component_values = Counter()
        subcomponent_values = Counter()

        combinations = Counter()

        combination_incidents = defaultdict(set)

        combination_correlated = Counter()

        component_tagged = 0
        subcomponent_tagged = 0

        fully_tagged = 0
        partially_tagged = 0
        untagged = 0

        multiple_components = 0
        multiple_subcomponents = 0

        missing_component = 0
        missing_subcomponent = 0

        correlated_events = 0

        unique_incidents = set()

        missing_tags_by_trigger = Counter()

        discovery_names = {"owner", "company", "component", "subcomponent"}
        discovery_multiple = Counter()
        raw_values = defaultdict(Counter)
        dimension_events = defaultdict(Counter)
        dimension_incidents = defaultdict(lambda: defaultdict(set))
        dimension_correlated = defaultdict(Counter)
        discovery_values = defaultdict(Counter)
        discovery_presence = Counter()
        raw_component_values = Counter()
        raw_subcomponent_values = Counter()
        incident_sources = Counter()
        incident_count_distribution = Counter()
        incident_events = defaultdict(set)
        multi_incident_events = 0

        for event in events.values():

            components = set()
            subcomponents = set()

            event_tag_names = set()
            observed = defaultdict(set)
            raw_observed = defaultdict(set)
            raw_components = set()
            raw_subcomponents = set()

            for tag in event.get("tags", []):

                raw_name = str(
                    tag.get("tag", "")
                ).strip()

                name = self.normalize(raw_name)

                value = str(
                    tag.get("value", "")
                ).strip()

                if name in discovery_names or name == "incident_number" or name in self.component_tags or name in self.subcomponent_tags:
                    event_tag_names.add(raw_name)

                if not value:
                    continue

                canonical = ("component" if name in self.component_tags else
                             "subcomponent" if name in self.subcomponent_tags else name)
                if canonical in discovery_names:
                    observed[canonical].add(self.normalize(value))
                    raw_observed[canonical].add(value)

                if name in self.component_tags:
                    raw_components.add(value)
                    components.add(self.normalize(value))

                if name in self.subcomponent_tags:
                    raw_subcomponents.add(value)
                    subcomponents.add(self.normalize(value))

            tag_names.update(event_tag_names)
            raw_component_values.update(raw_components)
            raw_subcomponent_values.update(raw_subcomponents)
            for name, values in observed.items():
                discovery_presence[name] += 1
                discovery_values[name].update(values)
                raw_values[name].update(raw_observed[name])
                if len(values) > 1:
                    discovery_multiple[name] += 1

            incidents = ITSMCorrelation.extract_incidents(
                event
            )

            tag_ids = set(ITSMCorrelation.extract_incidents({"tags": event.get("tags", [])}))
            comment_ids = set(ITSMCorrelation.extract_incidents({"acknowledges": event.get("acknowledges", [])}))
            incident_sources["both" if tag_ids and comment_ids else "tag_only" if tag_ids else "comment_only" if comment_ids else "neither"] += 1
            incident_count_distribution[str(len(incidents))] += 1
            if len(incidents) > 1:
                multi_incident_events += 1
            for incident in incidents:
                incident_events[incident].add(str(event["eventid"]))

            if incidents:

                correlated_events += 1

                unique_incidents.update(incidents)

            for name in discovery_names:
                values = observed.get(name) or {"unclassified"}
                for value in values:
                    dimension_events[name][value] += 1
                    if incidents:
                        dimension_correlated[name][value] += 1
                        dimension_incidents[name][value].update(incidents)

            # Component coverage
            if components:

                component_tagged += 1

                component_values.update(components)

            else:

                missing_component += 1

            # Subcomponent coverage
            if subcomponents:

                subcomponent_tagged += 1

                subcomponent_values.update(subcomponents)

            else:

                missing_subcomponent += 1

            # Tag quality
            if components and subcomponents:

                fully_tagged += 1

            elif components or subcomponents:

                partially_tagged += 1

            else:

                untagged += 1

            if len(components) > 1:

                multiple_components += 1

            if len(subcomponents) > 1:

                multiple_subcomponents += 1

            # Missing tag analysis
            if not components or not subcomponents:

                trigger_name = event.get(
                    "name",
                    "Unknown"
                )

                missing_tags_by_trigger[
                    trigger_name
                ] += 1

            # Component / Subcomponent mapping
            # Only unambiguous combinations
            if (
                len(components) == 1
                and len(subcomponents) == 1
            ):

                component = next(iter(components))

                subcomponent = next(
                    iter(subcomponents)
                )

                pair = (
                    component,
                    subcomponent
                )

                combinations[pair] += 1

                if incidents:

                    combination_correlated[pair] += 1

                    combination_incidents[pair].update(
                        incidents
                    )

        mapping = []

        for pair, count in combinations.most_common():

            component, subcomponent = pair

            correlated = combination_correlated[pair]

            mapping.append({
                "component": component,
                "subcomponent": subcomponent,
                "events": count,
                "correlated_events": correlated,
                "unique_incidents": len(
                    combination_incidents[pair]
                ),
                "correlation_rate_pct": self.percentage(
                    correlated,
                    count
                )
            })

        return {
            "schema_version": self.SCHEMA_VERSION,
            "status": "success",
            "summary": {
                "total_active_problems": total,
                "unique_tag_names": len(tag_names),
                "unique_owners": len(discovery_values["owner"]),
                "unique_companies": len(discovery_values["company"]),
                "unique_components": len(
                    component_values
                ),
                "unique_subcomponents": len(
                    subcomponent_values
                ),
                "unique_combinations": len(
                    combinations
                ),
                "correlated_events": correlated_events,
                "unique_incidents": len(
                    unique_incidents
                ),
                "correlation_rate_pct": self.percentage(
                    correlated_events,
                    total
                )
            },
            "tag_quality": {
                **{key: value for name in ("owner", "company") for key, value in ((name + "_tagged_events", discovery_presence[name]), ("missing_" + name, total - discovery_presence[name]), ("multiple_" + name + "_events", discovery_multiple[name]), (name + "_coverage_pct", self.percentage(discovery_presence[name], total)))},
                "component_tagged_events": (
                    component_tagged
                ),
                "subcomponent_tagged_events": (
                    subcomponent_tagged
                ),
                "fully_tagged_events": fully_tagged,
                "partially_tagged_events": (
                    partially_tagged
                ),
                "untagged_events": untagged,
                "missing_component": missing_component,
                "missing_subcomponent": (
                    missing_subcomponent
                ),
                "multiple_component_events": (
                    multiple_components
                ),
                "multiple_subcomponent_events": (
                    multiple_subcomponents
                ),
                "component_coverage_pct": self.percentage(
                    component_tagged,
                    total
                ),
                "subcomponent_coverage_pct": (
                    self.percentage(
                        subcomponent_tagged,
                        total
                    )
                ),
                "full_tag_coverage_pct": self.percentage(
                    fully_tagged,
                    total
                )
            },
            "tag_discovery": {
                name: {
                    "events": discovery_presence[name],
                    "coverage_pct": self.percentage(discovery_presence[name], total),
                    "values": dict(discovery_values[name].most_common()),
                    "raw_values": dict(raw_values[name].most_common()),
                    "missing_events": total - discovery_presence[name],
                    "multiple_value_events": discovery_multiple[name]
                }
                for name in sorted(discovery_names)
            },
            "by_dimension": {
                name: [{"value": value, "events": count,
                        "correlated_events": dimension_correlated[name][value],
                        "unique_incidents": len(dimension_incidents[name][value]),
                        "correlation_rate_pct": self.percentage(dimension_correlated[name][value], count)}
                       for value, count in dimension_events[name].most_common()]
                for name in sorted(discovery_names)
            },
            "raw_component_values": dict(raw_component_values.most_common()),
            "raw_subcomponent_values": dict(raw_subcomponent_values.most_common()),
            "incident_quality": {
                "source_distribution": dict(incident_sources),
                "incidents_per_event_distribution": dict(incident_count_distribution),
                "multi_incident_events": multi_incident_events,
                "shared_incidents": sum(len(ids) > 1 for ids in incident_events.values()),
                "event_incident_links": sum(len(ids) for ids in incident_events.values())
            },
            "tag_inventory": dict(
                tag_names.most_common()
            ),
            "component_values": dict(
                component_values.most_common()
            ),
            "subcomponent_values": dict(
                subcomponent_values.most_common()
            ),
            "component_subcomponent_mapping": mapping,
            "missing_tags_by_trigger": [
                {
                    "trigger": name,
                    "events": count
                }
                for name, count in
                missing_tags_by_trigger.most_common(50)
            ]
        }