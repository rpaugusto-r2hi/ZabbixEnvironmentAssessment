class MaintenanceConfigurationCollector:
    def __init__(self, service):
        self.service = service

    def collect(self, detailed=False):
        params = {'output': ['maintenanceid', 'active_since', 'active_till',
                             'maintenance_type'],
                  'selectTimeperiods': ['timeperiod_type', 'period', 'start_date', 'start_time', 'every', 'dayofweek', 'day', 'month']}
        if detailed:
            params['output'] += ['name', 'description', 'tags_evaltype']
            params['selectHosts'] = ['hostid', 'host', 'name', 'status']
            params['selectGroups'] = ['groupid', 'name']
            params['selectTags'] = 'extend'
            params['selectTimeperiods'] = 'extend'
        rows = self.service.call('maintenance.get', params)
        if not isinstance(rows, list):
            raise ValueError('Invalid maintenance.get response')
        result = {}
        for row in rows:
            if int(row['active_till']) <= int(row['active_since']):
                raise ValueError('Invalid maintenance validity interval')
            result[str(row['maintenanceid'])] = dict(row)
        return list(result.values())
