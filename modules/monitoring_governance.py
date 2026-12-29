from modules.event_classifier import alert_classification
from collections import defaultdict
from datetime import datetime, timedelta


class MonitoringGovernance:
    SCHEMA_VERSION = '1.0'
    DIMENSIONS = ('owner', 'company', 'component', 'subcomponent')

    def __init__(self, utc_offset_hours=-3):
        self.utc_offset_hours = utc_offset_hours

    @staticmethod
    def percentage(count, total):
        return round(count / total * 100, 2) if total else None

    def summarize(self, events):
        total = len(events)
        result = {'total_events': total}
        full = complete = partial = untagged = 0
        for dimension in self.DIMENSIONS:
            counts = [len(set(event[dimension])) for event in events]
            present = sum(count > 0 for count in counts)
            result[dimension + '_tagged_events'] = present
            result['missing_' + dimension] = total - present
            result['multiple_' + dimension + '_events'] = sum(
                count > 1 for count in counts)
            result[dimension + '_coverage_pct'] = self.percentage(present, total)
        for event in events:
            component = bool(event['component'])
            subcomponent = bool(event['subcomponent'])
            full += component and subcomponent
            partial += component != subcomponent
            untagged += not component and not subcomponent
            complete += all(event[d] for d in self.DIMENSIONS)
        result.update({
            'fully_tagged_events': full,
            'partially_tagged_events': partial,
            'untagged_events': untagged,
            'full_tag_coverage_pct': self.percentage(full, total),
            'complete_tagged_events': complete,
            'complete_tag_coverage_pct': self.percentage(complete, total)
        })
        classifications = [alert_classification(e) for e in events]
        classified = sum(a['classified'] for a in classifications)
        detailed = sum(a['detailed'] for a in classifications)
        governed = sum(bool(e['owner'] and e['company'] and e['component']) for e in events)
        result.update(classified_events=classified, classified_detailed_events=detailed,
                      classified_basic_events=classified-detailed,
                      unclassified_events=total-classified,
                      ambiguous_classification_events=sum(a['ambiguous'] for a in classifications),
                      classification_coverage_pct=self.percentage(classified,total),
                      classification_detail_pct=self.percentage(detailed,classified),
                      governance_tagged_events=governed,
                      governance_coverage_pct=self.percentage(governed,total))
        return result

    def analyze(self, events):
        unique = {}
        for event in events:
            for dimension in self.DIMENSIONS:
                values = event.get(dimension)
                if not isinstance(values, list) or any(
                    not isinstance(v, str) or not v.strip() for v in values
                ):
                    raise ValueError('Expected normalized dimension: ' + dimension)
            unique[str(event['eventid'])] = event
        events = list(unique.values())
        daily = defaultdict(list)
        monthly = defaultdict(list)
        unknown = 0
        for event in events:
            try:
                date = datetime.utcfromtimestamp(int(event['clock'])) + timedelta(
                    hours=self.utc_offset_hours)
            except (KeyError, ValueError, TypeError, OverflowError, OSError):
                unknown += 1
                continue
            daily[date.strftime('%Y-%m-%d')].append(event)
            monthly[date.strftime('%Y-%m')].append(event)
        result = self.summarize(events)
        result.update({
            'schema_version': self.SCHEMA_VERSION,
            'status': 'success',
            'unknown_timestamp_events': unknown,
            'daily_trend': [dict(self.summarize(daily[k]), date=k) for k in sorted(daily)],
            'monthly_trend': [dict(self.summarize(monthly[k]), month=k) for k in sorted(monthly)]
        })
        return result
