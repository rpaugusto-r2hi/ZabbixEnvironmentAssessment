class MaintenanceHostCollector:
    def __init__(self, service):
        self.service = service

    def collect(self, detailed=False):
        params = {
            'output': ['hostid', 'status', 'maintenance_status',
                       'maintenance_type', 'maintenanceid', 'maintenance_from'],
            'filter': {'status': 0}
        }
        if detailed:
            params['output'] += ['host', 'name']
        rows = self.service.call('host.get', params)
        if not isinstance(rows, list):
            raise ValueError('Invalid host.get response')
        hosts = {}
        for row in rows:
            hostid = str(row['hostid'])
            if int(row['status']) != 0:
                raise ValueError('Unexpected disabled host')
            state = int(row['maintenance_status'])
            kind = int(row['maintenance_type'])
            if state not in (0, 1) or (state == 1 and kind not in (0, 1)):
                raise ValueError('Invalid maintenance state')
            hosts[hostid] = dict(row)
        return list(hosts.values())
