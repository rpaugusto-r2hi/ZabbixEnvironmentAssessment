import os
import json
import time
import sys
from pathlib import Path
from datetime import datetime, timezone

from modules.config_service import ConfigService
from modules.zabbix_service import ZabbixService
from modules.exceptions import ZabbixAPIError
from modules.event_tag_assessment import EventTagAssessment

BASE_DIR = Path(__file__).resolve().parent


def collect_active_problems(service):
    result = service.call(method='problem.get', params={
        'output': ['eventid', 'objectid', 'clock', 'name', 'severity', 'acknowledged', 'suppressed'],
        'source': 0, 'object': 0, 'recent': False,
        'selectTags': ['tag', 'value'],
        'selectAcknowledges': ['clock', 'message'],
        'sortfield': ['eventid'], 'sortorder': 'ASC'
    })
    if not isinstance(result, list) or any(not isinstance(row, dict) or not row.get('eventid') or not isinstance(row.get('tags'), list) or not isinstance(row.get('acknowledges'), list) for row in result):
        raise RuntimeError('Invalid or incomplete problem collection response.')
    return result


def main():
    service = None
    started = time.monotonic()
    try:
        ConfigService.load_env(BASE_DIR / '.env')
        required = ('ZABBIX_URL', 'ZABBIX_TOKEN', 'ENVIRONMENT_ID')
        if any(not os.getenv(key, '').strip() for key in required):
            raise ValueError('Missing required configuration.')
        timeout = int(os.getenv('ZABBIX_TIMEOUT', '60'))
        if timeout <= 0:
            raise ValueError('Invalid timeout.')
        service = ZabbixService(url=os.environ['ZABBIX_URL'].strip(), token=os.environ['ZABBIX_TOKEN'].strip(), timeout=timeout, verify_ssl=True, read_only=True)
        print('Connecting to Zabbix API...')
        version = service.get_version()
        print('Zabbix version: {}'.format(version))
        print('Collecting active problems...')
        events = collect_active_problems(service)
        result = EventTagAssessment().analyze(events)
        result['metadata'] = {
            'environment_id': os.environ['ENVIRONMENT_ID'],
            'zabbix_version': version,
            'collected_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'collection_method': 'problem.get',
            'collection_scope': 'active_problems',
            'collection_duration': round(time.monotonic() - started, 3)
        }
        output = BASE_DIR / 'output' / 'event_tag_assessment.json'
        output.parent.mkdir(parents=True, exist_ok=True)
        temporary = output.with_suffix('.tmp')
        temporary.write_text(json.dumps(result, ensure_ascii=False, indent=4), encoding='utf-8')
        temporary.replace(output)
        print(json.dumps(result['summary'], indent=4))
        print(json.dumps(result['tag_quality'], indent=4))
        print('Output: {}'.format(output))
        return 0
    except ZabbixAPIError as error:
        print('Assessment failed: {}'.format(error.code), file=sys.stderr)
        return 1
    except Exception as error:
        print('Assessment failed: {}'.format(type(error).__name__), file=sys.stderr)
        return 1
    finally:
        if service is not None:
            service.close()


if __name__ == '__main__':
    sys.exit(main())
