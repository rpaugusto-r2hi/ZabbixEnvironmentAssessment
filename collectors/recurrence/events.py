from collections import Counter
import time


class RecurrenceEventCollector:
    def __init__(self, service):
        self.service = service
        self.quality = {}

    def collect_raw(self, time_from, time_till, batch_seconds=86400):
        start, end = int(time_from), int(time_till)
        if start > end or batch_seconds <= 0:
            raise ValueError('Invalid collection window')
        started = time.perf_counter()
        events = {}
        
        self.quality = {
            'status': 'running',
            'batches_completed': 0,
            'duplicates': 0,
            'missing_acknowledges': 0,
            'batches': []
        }
        
        try:
            while start <= end:
                stop = min(start + batch_seconds - 1, end)
                params = {
                    'source': 0, 'object': 0, 'value': 1,
                    'time_from': start, 'time_till': stop,
                    'output': ['eventid', 'objectid', 'clock', 'name',
                               'severity', 'value', 'r_eventid'],
                    'selectHosts': ['hostid', 'host', 'name'],
                    'selectTags': ['tag', 'value'],
                    'selectAcknowledges': ['clock', 'message'],
                    'sortfield': ['eventid'], 'sortorder': 'ASC'
                }
                rows = self.service.call(method='event.get', params=params)
                if not isinstance(rows, list):
                    raise RuntimeError('Invalid event collection response')
                for row in rows:
                    if not isinstance(row, dict) or not all(
                        str(row.get(k, '')).isdigit() for k in
                        ('eventid', 'objectid', 'clock')
                    ):
                        raise RuntimeError('Invalid event structure')
                    if not start <= int(row['clock']) <= stop or str(row.get('value')) != '1':
                        raise RuntimeError('Unexpected event outside batch or not PROBLEM')
                    
                                        # Required event enrichment
                    for key in ('hosts', 'tags'):
                        if not isinstance(row.get(key), list):
                            raise RuntimeError(
                                'Missing event enrichment: ' + key
                            )

                    # Optional acknowledgement enrichment
                    if 'acknowledges' not in row:
                        self.quality['missing_acknowledges'] = (
                            self.quality.get('missing_acknowledges', 0) + 1
                        )
                        row['acknowledges'] = []

                    elif not isinstance(row['acknowledges'], list):
                        raise RuntimeError(
                            'Invalid event enrichment: acknowledges'
                        )
                    
                    eventid = str(row['eventid'])
                    if eventid in events:
                        self.quality['duplicates'] += 1
                    events[eventid] = row
                self.quality['batches_completed'] += 1
                self.quality['batches'].append({'time_from': start, 'time_till': stop, 'events': len(rows)})
                start = stop + 1
            self.quality['status'] = 'success'
            return list(events.values())
        except Exception:
            self.quality['status'] = 'failed'
            self.quality['failed_batch_start'] = start
            raise
        finally:
            self.quality['total_unique_events'] = len(events)
            self.quality['duration_seconds'] = round(time.perf_counter() - started, 3)

    @staticmethod
    def aggregate(events):
        unique = {str(row['eventid']): row for row in events}
        counts = Counter(str(row['objectid']) for row in unique.values())
        return sorted([{'triggerid': key, 'occurrences': count}
                       for key, count in counts.items()],
                      key=lambda row: (-row['occurrences'], int(row['triggerid'])))

    def collect(self, time_from, time_till):
        return self.aggregate(self.collect_raw(time_from, time_till))
