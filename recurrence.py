import argparse
import os
import json
import time
import sys
import traceback

from pathlib import Path

from datetime import (
    datetime,
    timedelta,
    timezone
)

from modules.config_service import ConfigService
from modules.zabbix_service import ZabbixService
from modules.exceptions import ZabbixAPIError

from collectors.recurrence.events import (
    RecurrenceEventCollector
)

from collectors.recurrence.triggers import (
    RecurrenceTriggerCollector
)

from collectors.recurrence.hosts import (
    RecurrenceHostCollector
)

from collectors.recurrence.comparison import (
    RecurrenceComparison
)

BASE_DIR = Path(__file__).resolve().parent

SCHEMA_VERSION = "1.0"

TOP_LIMIT = 50

RECURRENCE_THRESHOLD = 5


def collect(top_limit=TOP_LIMIT, recurrence_threshold=RECURRENCE_THRESHOLD,
            period_days=7, rolling=False):

    started = time.perf_counter()

    service = None

    now = datetime.now(timezone.utc)

    metadata = {
        "collection_id": now.strftime(
            "%Y%m%dT%H%M%SZ"
        ),
        "environment_id": None,
        "zabbix_version": None,
        "collector": "recurrence",
        "schema_version": SCHEMA_VERSION,
        "collected_at": now.strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        ),
        "collection_status": "success"
    }

    result = {
        "metadata": metadata
    }

    try:

        # ========================================
        # CONFIGURATION
        # ========================================

        ConfigService.load_env(BASE_DIR / ".env")

        metadata["environment_id"] = os.environ[
            "ENVIRONMENT_ID"
        ]

        required = ("ZABBIX_URL", "ZABBIX_TOKEN", "ENVIRONMENT_ID")
        if any(not os.getenv(key, "").strip() for key in required):
            raise ValueError("Missing required configuration")
        timeout = int(os.getenv("ZABBIX_TIMEOUT", "60"))
        if timeout <= 0:
            raise ValueError("Invalid timeout")

        service = ZabbixService(
            url=os.environ["ZABBIX_URL"],
            token=os.environ["ZABBIX_TOKEN"],
            timeout=timeout,
            verify_ssl=True,
            read_only=True
        )

        metadata["zabbix_version"] = (
            service.get_version()
        )

        # ========================================
        # COLLECTION PERIOD
        # ========================================

        local_tz = timezone(timedelta(hours=-3))
        if rolling:
            from modules.period_manager import PeriodManager
            periods = PeriodManager.build(period_days, now=int(now.timestamp()))
            time_from = periods['current']['time_from']
            time_till = periods['current']['time_till']
            comparison_time_from = periods['previous']['time_from']
            comparison_time_till = periods['previous']['time_till']
            previous_week = datetime.fromtimestamp(time_from, local_tz)
            current_week = datetime.fromtimestamp(time_till + 1, local_tz)
            comparison_week = datetime.fromtimestamp(comparison_time_from, local_tz)
        else:
            if period_days != 7:
                raise ValueError('Closed weekly reports require 7 days')

            local_now = datetime.now(local_tz)

            current_week = (
                local_now - timedelta(
                    days=local_now.weekday()
                )
            ).replace(
                hour=0,
                minute=0,
                second=0,
                microsecond=0
            )

            previous_week = (
                current_week - timedelta(days=7)
            )
        
            comparison_week = (
                previous_week - timedelta(days=7)
            )

            comparison_time_from = int(
                comparison_week.timestamp()
            )

            comparison_time_till = int(
                previous_week.timestamp()
            ) - 1

            time_from = int(
                previous_week.timestamp()
            )

            time_till = int(
                current_week.timestamp()
            ) - 1

        # ========================================
        # INITIALIZE COLLECTORS
        # ========================================

        event_collector = RecurrenceEventCollector(
            service
        )

        trigger_collector = RecurrenceTriggerCollector(
            service
        )

        host_collector = RecurrenceHostCollector(
            service
        )

        # ========================================
        # COLLECT EVENTS
        # ========================================

        raw_events = event_collector.collect_raw(
            comparison_time_from, time_till
        )
        current_raw = [row for row in raw_events if int(row['clock']) >= time_from]
        previous_raw = [row for row in raw_events if int(row['clock']) < time_from]
        events = event_collector.aggregate(current_raw)
        previous_events = event_collector.aggregate(previous_raw)
        result['historical_collection'] = dict(event_collector.quality)
        result['historical_collection'].update({
            'current_events': len(current_raw),
            'previous_events': len(previous_raw),
            'retention_verified': False
        })

        comparison = RecurrenceComparison.compare(
            current_events=events,
            previous_events=previous_events
        )

        events.sort(
            key=lambda row: (
                -row["occurrences"],
                int(row["triggerid"])
            )
        )

        top_events = events[:top_limit]

        # ========================================
        # COLLECT TRIGGERS
        # ========================================

        triggerids = [
            row["triggerid"]
            for row in top_events
        ]

        triggers = trigger_collector.collect(
            triggerids
        )

        # ========================================
        # COLLECT HOSTS
        # ========================================

        hostids = set()

        for trigger in triggers.values():

            for host in trigger["hosts"]:

                hostids.add(
                    str(host["hostid"])
                )

        hosts = host_collector.collect(
            list(hostids)
        )

        # ========================================
        # ENRICH TOP TRIGGERS
        # ========================================

        top_triggers = []

        missing_triggers = 0

        missing_hosts = set()

        for rank, event in enumerate(
            top_events,
            start=1
        ):

            triggerid = event["triggerid"]

            trigger = triggers.get(triggerid)

            if trigger is None:

                missing_triggers += 1

                top_triggers.append({
                    "rank": rank,
                    "triggerid": triggerid,
                    "name": None,
                    "occurrences": event["occurrences"],
                    "enrichment_status": "missing"
                })

                continue

            trigger_hosts = []

            for host in trigger["hosts"]:

                hostid = str(host["hostid"])

                host_data = hosts.get(hostid)

                if host_data is None:

                    missing_hosts.add(hostid)

                    host_data = {
                        "hostid": hostid,
                        "hostname": host.get("host"),
                        "name": host.get("name"),
                        "hostgroups": None,
                        "tags": None
                    }

                trigger_hosts.append(host_data)

            enrichment_status = (
                "partial"
                if not trigger_hosts or any(
                    host["hostid"] in missing_hosts
                    for host in trigger_hosts
                )
                else "success"
            )

            top_triggers.append({
                "rank": rank,
                "triggerid": triggerid,
                "name": trigger["name"],
                "severity": trigger["severity"],
                "severity_name": trigger["severity_name"],
                "trigger_status": trigger["status"],
                "current_value": trigger["value"],
                "lastchange": trigger["lastchange"],
                "occurrences": event["occurrences"],
                "hosts": trigger_hosts,
                "tags": trigger["tags"],
                "enrichment_status": enrichment_status
            })
        
        for trigger in top_triggers:
            trigger["comparison"] = comparison.get(
                trigger["triggerid"]
            )

        # ========================================
        # COLLECTION STATUS
        # ========================================

        if any(
            row["enrichment_status"] != "success"
            for row in top_triggers
        ):

            metadata["collection_status"] = "partial"
        
        current_total = sum(row["occurrences"]
            for row in events
        )

        previous_total = sum(row["occurrences"]
            for row in previous_events
        )

        total_difference = current_total - previous_total

        total_variation = (
            round(total_difference / previous_total * 100,2)
            if previous_total > 0
            else None
        )

        trend_summary = {
            "new": 0,
            "no_new_events": 0,
            "increased": 0,
            "decreased": 0,
            "stable": 0
        }

        for row in comparison.values():
        
            trend_summary[row["trend"]] += 1

        # ========================================
        # FINAL RESULT
        # ========================================

        result.update({

            "period": {
                "type": "rolling" if rolling else "previous_week",
                "start": previous_week.isoformat(),
                "end_exclusive": current_week.isoformat(),
                "time_from": time_from,
                "time_till": time_till,
                "days": period_days
            },

            "comparison_period": {
                "start": comparison_week.isoformat(),
                "end_exclusive": previous_week.isoformat(),
                "time_from": comparison_time_from,
                "time_till": comparison_time_till,
                "days": period_days
            },

            "summary": {
                "total_events": current_total,
                "previous_total_events": previous_total,
                "event_difference": total_difference,
                "event_variation_percent": total_variation,
                "previous_unique_triggers": len(previous_events),
                "previous_recurring_triggers": sum(
                    row["occurrences"] >= recurrence_threshold
                    for row in previous_events
                ),
                "trend": trend_summary,
                "unique_triggers": len(events),
                "recurring_triggers": sum(
                    row["occurrences"] >=
                    recurrence_threshold
                    for row in events
                ),
                "top_triggers": len(top_triggers),
                "top_events": sum(
                    row["occurrences"]
                    for row in top_events
                ),
                "top_affected_hosts": len(hostids)
            },

            "collection": {
                "top_limit": top_limit,
                "recurrence_threshold": (
                    recurrence_threshold
                ),
                "triggers_enriched": len(triggers),
                "triggers_missing": missing_triggers,
                "hosts_enriched": len(hosts),
                "hosts_missing": len(missing_hosts)
            },

            "top_triggers": top_triggers

        })

        # ========================================
        # MANAGEMENT ASSESSMENT
        # ========================================

        from modules.management_json import ManagementJSON

        ManagementJSON().integrate(
            result,
            current_raw,
            previous_raw,
            BASE_DIR / "config" / "classification_rules.json"
        )

    except ZabbixAPIError as e:

        metadata["collection_status"] = "failed"

        result["error"] = {
            "code": e.code,
            "message": e.message,
            "api_code": e.api_code
        }

    except (KeyError, ValueError, OSError):

        if os.getenv("DEBUG", "false").lower() == "true":
            traceback.print_exc(file=sys.stderr)

        metadata["collection_status"] = "failed"

        result["error"] = {
            "code": "CONFIG_ERROR",
            "message": "Invalid project configuration."
        }

    except Exception:

        if os.getenv("DEBUG", "false").lower() == "true":
            traceback.print_exc(file=sys.stderr)

        metadata["collection_status"] = "failed"

        result["error"] = {
            "code": "INTERNAL_ERROR",
            "message": "Unexpected collector error."
        }

    finally:

        if service is not None:

            service.close()

        metadata["collection_duration"] = round(
            time.perf_counter() - started,
            3
        )

    return result


def main():
    parser = argparse.ArgumentParser(description="Historical recurrence assessment")
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--D14', dest='period_days', action='store_const', const=14)
    group.add_argument('--D28', dest='period_days', action='store_const', const=28)
    parser.set_defaults(period_days=7)
    args = parser.parse_args()
    result = collect(period_days=args.period_days, rolling=True)
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if sys.platform == "win32" and hasattr(sys.stdout, "buffer"):
        sys.stdout.buffer.write((payload + "\n").encode("utf-8"))
        sys.stdout.buffer.flush()
    else:
        print(payload)
    return 0 if result["metadata"]["collection_status"] == "success" else 1


if __name__ == "__main__":
    sys.exit(main())