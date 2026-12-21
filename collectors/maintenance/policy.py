
DAY = 86400


def settings():
    from modules.config_service import ConfigService
    config = ConfigService.load_report('maintenance')
    values = {k: int(config.get(k, v)) for k, v in [
        ('report_days', 7), ('standard_days', 7), ('exception_days', 30),
        ('expiring_days', 7), ('long_term_days', 30)]}
    if values['report_days'] != 7 or values['expiring_days'] != 7:
        raise ValueError('Schema 1.1 requires seven-day report and expiry windows')
    if min(values.values()) <= 0 or values['exception_days'] < values['standard_days']:
        raise ValueError('Invalid maintenance policy limits')
    return values


def classify(row, standard_days=7, exception_days=30):
    periods = row.get('timeperiods')
    if not periods:
        return {'policy': 'unknown', 'review_required': True, 'max_window_seconds': None}
    kinds = [int(p['timeperiod_type']) for p in periods]
    durations = [int(p['period']) for p in periods]
    if any(k not in (0, 2, 3, 4) for k in kinds) or min(durations) <= 0:
        return {'policy': 'unknown', 'review_required': True, 'max_window_seconds': None}
    duration = max(durations)
    recurring = any(k != 0 for k in kinds)
    if recurring:
        category = 'recurring'
    else:
        # Conservative: also flag long validity even with short individual windows.
        span = int(row['active_till']) - int(row['active_since'])
        effective = max(span, duration)
        category = ('standard' if effective <= standard_days * DAY else
                    'exception' if effective <= exception_days * DAY else 'extended')
    return {'policy': category, 'max_window_seconds': duration,
            'review_required': category in ('exception', 'extended') or duration > standard_days * DAY,
            'authorization_status': 'unverified'}
