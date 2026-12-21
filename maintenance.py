import argparse
import json
import os
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from modules.config_service import ConfigService
from modules.zabbix_service import ZabbixService
from modules.exceptions import ZabbixAPIError
from collectors.maintenance.hosts import MaintenanceHostCollector
from collectors.maintenance.maintenances import MaintenanceConfigurationCollector
from collectors.maintenance.summary import METRICS, summarize

from collectors.maintenance.policy import settings, classify

BASE_DIR = Path(__file__).resolve().parent


def collect(detailed=False):
    started = time.perf_counter()
    now = datetime.now(timezone.utc)
    metadata = {'collection_id': now.strftime('%Y%m%dT%H%M%SZ'),
                'environment_id': None, 'zabbix_version': None,
                'collector': 'maintenance', 'schema_version': '1.1',
                'collected_at': now.strftime('%Y-%m-%dT%H:%M:%SZ'),
                'collection_status': 'failed'}
    result = {'metadata': metadata, 'summary': dict.fromkeys(METRICS)}
    service = None
    stage = 'configuration'
    try:
        ConfigService.load_env(BASE_DIR / '.env')
        metadata['environment_id'] = os.getenv('ENVIRONMENT_ID')
        for key in ('ENVIRONMENT_ID', 'ZABBIX_URL', 'ZABBIX_TOKEN'):
            if not os.getenv(key, '').strip():
                raise ValueError('Missing configuration: ' + key)
        timeout = int(os.getenv('ZABBIX_TIMEOUT', '60'))
        policy = settings()
        days = policy['long_term_days']
        metadata['policy'] = policy
        if timeout <= 0 or days <= 0:
            raise ValueError('Timeout and long-term days must be positive')
        service = ZabbixService(url=os.environ['ZABBIX_URL'], token=os.environ['ZABBIX_TOKEN'], timeout=timeout, verify_ssl=True, read_only=True)
        stage = 'collection'
        metadata['zabbix_version'] = service.get_version()
        hosts = MaintenanceHostCollector(service).collect(detailed)
        configs = MaintenanceConfigurationCollector(service).collect(detailed)
        result['summary'] = summarize(hosts, configs, int(now.timestamp()), **policy)
        metadata['long_term_days'] = days
        if detailed:
            for config in configs:
                config.update(classify(config, policy['standard_days'], policy['exception_days']))
            result['details'] = {'hosts_in_blackout': [h for h in hosts if int(h['maintenance_status']) == 1], 'maintenance_configurations': configs}
        metadata['collection_status'] = 'success'
    except ZabbixAPIError as e:
        result['error'] = {'code': e.code, 'message': e.message, 'api_code': e.api_code}
    except Exception as e:
        result['error'] = {'code': 'CONFIG_ERROR' if stage == 'configuration' else 'COLLECTION_ERROR', 'message': str(e) if isinstance(e, ValueError) else 'Maintenance assessment failed.'}
        if os.getenv('DEBUG', '').lower() == 'true':
            traceback.print_exc(file=sys.stderr)
    finally:
        if service is not None:
            service.close()
        metadata['collection_duration'] = round(time.perf_counter() - started, 3)
        metadata['metrics_total'] = len(METRICS)
        metadata['metrics_collected'] = sum(v is not None for v in result['summary'].values())
        metadata['metrics_missing'] = len(METRICS) - metadata['metrics_collected']
    return result


def main():
    parser = argparse.ArgumentParser(description='Zabbix Maintenance Assessment')
    parser.add_argument('--detailed', action='store_true')
    args = parser.parse_args()
    result = collect(args.detailed)
    print(json.dumps(result, ensure_ascii=True, separators=(',', ':')))
    return 0 if result['metadata']['collection_status'] == 'success' else 1


if __name__ == '__main__':
    sys.exit(main())
