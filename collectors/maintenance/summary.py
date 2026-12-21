from .policy import classify, DAY

METRICS = ('monitored_hosts', 'hosts_in_blackout', 'hosts_outside_blackout',
           'blackout_ratio', 'hosts_with_data_collection',
           'hosts_without_data_collection', 'associated_maintenances',
           'total_maintenance_configurations', 'valid_configurations',
           'long_term_configurations', 'future_configurations',
           'expired_configurations', 'standard_configurations', 'exception_configurations',
           'extended_configurations', 'recurring_configurations', 'unknown_policy_configurations',
           'expired_last_7_days', 'expiring_next_7_days', 'policy_review_configurations')


def summarize(hosts, maintenances, now, long_term_days=30, standard_days=7, exception_days=30, report_days=7, expiring_days=7):
    active = [h for h in hosts if int(h['maintenance_status']) == 1]
    ids = {str(h['maintenanceid']) for h in active} - {'0', ''}
    valid = [m for m in maintenances
             if int(m['active_since']) <= now < int(m['active_till'])]
    future = [m for m in maintenances if int(m['active_since']) > now]
    expired = [m for m in maintenances if int(m['active_till']) <= now]
    policies = [classify(m, standard_days, exception_days) for m in valid]
    return {
        'monitored_hosts': len(hosts),
        'hosts_in_blackout': len(active),
        'hosts_outside_blackout': len(hosts) - len(active),
        'blackout_ratio': round(100.0 * len(active) / len(hosts), 2) if hosts else None,
        'hosts_with_data_collection': sum(int(h['maintenance_type']) == 0 for h in active),
        'hosts_without_data_collection': sum(int(h['maintenance_type']) == 1 for h in active),
        'associated_maintenances': len(ids),
        'total_maintenance_configurations': len(maintenances),
        'valid_configurations': len(valid),
        'long_term_configurations': sum(int(m['active_till']) - int(m['active_since']) > long_term_days * 86400 for m in valid),
        'future_configurations': len(future),
        'expired_configurations': len(expired),
        'standard_configurations': sum(p['policy'] == 'standard' for p in policies),
        'exception_configurations': sum(p['policy'] == 'exception' for p in policies),
        'extended_configurations': sum(p['policy'] == 'extended' for p in policies),
        'recurring_configurations': sum(p['policy'] == 'recurring' for p in policies),
        'unknown_policy_configurations': sum(p['policy'] == 'unknown' for p in policies),
        'expired_last_7_days': sum(now - report_days * DAY < int(m['active_till']) <= now for m in expired),
        'expiring_next_7_days': sum(now < int(m['active_till']) <= now + expiring_days * DAY for m in valid),
        'policy_review_configurations': sum(p['review_required'] for p in policies)
    }
