DAY = 86400
PERMANENT_DAYS = 31


def settings():
    from modules.config_service import ConfigService
    config = ConfigService.load_report('maintenance')
    values = {k: int(config.get(k, v)) for k, v in [
        ('report_days', 7), ('standard_days', 7), ('expiring_days', 7),
        ('permanent_days', PERMANENT_DAYS)]}
    if values != dict(report_days=7, standard_days=7, expiring_days=7, permanent_days=31):
        raise ValueError('Invalid maintenance policy: expected 7/31 days')
    return values


def classify(row, standard_days=7, permanent_days=31):
    span = int(row['active_till']) - int(row['active_since'])
    if span <= 0:
        raise ValueError('Invalid maintenance validity')
    category = ('permanent' if span > permanent_days * DAY else
                'exception' if span > standard_days * DAY else 'standard')
    periods = row.get('timeperiods') or []
    durations = [int(p['period']) for p in periods]
    recurring = any(int(p['timeperiod_type']) != 0 for p in periods)
    return {'policy': category, 'is_recurring': recurring,
            'max_window_seconds': max(durations) if durations else None,
            'review_required': category != 'standard' or not periods,
            'authorization_status': 'unverified'}
