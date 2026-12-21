import re
import time

from datetime import datetime, timezone

from modules.exceptions import ZabbixAPIError


class EnvironmentCollector:

    SCHEMA_VERSION = "1.1"

    # ========================================
    # ADMINISTRATIVE PROXY CLASSIFICATION
    # ========================================

    ADMINISTRATIVE_PROXY_PATTERN = re.compile(
        r"DECOMMISSION",
        re.IGNORECASE
    )

    PROXY_METRICS = (

        "operational_proxies",
        "administrative_proxies",
        "administrative_hosts",
        "administrative_enabled_hosts",
        "administrative_disabled_hosts"

    )

    # ========================================
    # FATAL ERRORS
    # ========================================

    FATAL_ERRORS = {

        "TOKEN_EXPIRED",
        "AUTH_INVALID",
        "CONNECTION_ERROR",
        "CONNECTION_TIMEOUT",
        "SSL_ERROR",
        "HTTP_ERROR",
        "INVALID_RESPONSE"

    }

    # ========================================
    # METRIC DEFINITIONS
    # ========================================

    METRICS = {

        "hosts": (
            "host.get", {}
        ),

        "enabled_hosts": (
            "host.get",
            {
                "filter": {
                    "status": 0
                }
            }
        ),

        "disabled_hosts": (
            "host.get",
            {
                "filter": {
                    "status": 1
                }
            }
        ),

        "hostgroups": (
            "hostgroup.get", {}
        ),

        "proxies": (
            "proxy.get", {}
        ),

        "templates": (
            "template.get", {}
        ),

        "items": (
            "item.get", {}
        ),

        "enabled_items": (
            "item.get",
            {
                "filter": {
                    "status": 0
                }
            }
        ),

        "disabled_items": (
            "item.get",
            {
                "filter": {
                    "status": 1
                }
            }
        ),

        "unsupported_items": (
            "item.get",
            {
                "monitored": True,
                "filter": {
                    "state": 1,
                    "status": 0
                }
            }
        ),

        "triggers": (
            "trigger.get", {}
        ),

        "enabled_triggers": (
            "trigger.get",
            {
                "filter": {
                    "status": 0
                }
            }
        ),

        "disabled_triggers": (
            "trigger.get",
            {
                "filter": {
                    "status": 1
                }
            }
        ),

        "discovery_rules": (
            "discoveryrule.get", {}
        ),

        "actions": (
            "action.get", {}
        )

    }

    # ========================================
    # INITIALIZATION
    # ========================================

    def __init__(self, service, environment_id):

        self.service = service
        self.environment_id = environment_id

    # ========================================
    # COUNT OBJECTS
    # ========================================

    def count(self, method, params=None):

        query = {

            **(params or {}),

            "countOutput": True

        }

        result = self.service.call(
            method,
            query
        )

        try:

            if isinstance(result, bool):
                raise ValueError("Invalid count")

            if isinstance(result, str):

                if not result.isdigit():
                    raise ValueError("Invalid count")

            elif not isinstance(result, int):

                raise ValueError("Invalid count")

            value = int(result)

            if value < 0:

                raise ValueError("Negative count")

            return value

        except (ValueError, TypeError) as e:

            raise ZabbixAPIError(
                code="INVALID_RESPONSE",
                message=f"Invalid count returned by {method}."
            ) from e

    # ========================================
    # ADMINISTRATIVE PROXY VALIDATION
    # ========================================

    def is_administrative_proxy(self, name):

        return bool(
            self.ADMINISTRATIVE_PROXY_PATTERN.search(
                name or ""
            )
        )

    # ========================================
    # PROXY CLASSIFICATION
    # ========================================

    def collect_proxy_classification(self, version):

        try:

            major_version = int(
                str(version).split(".")[0]
            )

        except (ValueError, TypeError):

            raise ZabbixAPIError(
                code="INVALID_RESPONSE",
                message="Invalid Zabbix version."
            )

        # ====================================
        # VERSION COMPATIBILITY
        # ====================================

        name_field = (
            "name" if major_version >= 7 else "host"
        )

        proxies = self.service.call(
            "proxy.get",
            {
                "output": [
                    "proxyid",
                    name_field
                ]
            }
        )

        if not isinstance(proxies, list):

            raise ZabbixAPIError(
                code="INVALID_RESPONSE",
                message="Invalid proxy inventory."
            )

        operational = []
        administrative = []

        # ====================================
        # CLASSIFY PROXIES
        # ====================================

        for proxy in proxies:

            if not isinstance(proxy, dict):

                raise ZabbixAPIError(
                    code="INVALID_RESPONSE",
                    message="Invalid proxy object."
                )

            proxy_id = proxy.get("proxyid")

            proxy_name = proxy.get(name_field)

            if not proxy_id or not isinstance(
                proxy_name, str
            ) or not proxy_name.strip():

                raise ZabbixAPIError(
                    code="INVALID_RESPONSE",
                    message="Invalid proxy identification."
                )

            if self.is_administrative_proxy(proxy_name):

                administrative.append(proxy_id)

            else:

                operational.append(proxy_id)

        # ====================================
        # ADMINISTRATIVE HOSTS
        # ====================================

        enabled_hosts = 0
        disabled_hosts = 0

        if administrative:

            enabled_hosts = self.count(
                "host.get",
                {
                    "proxyids": administrative,
                    "filter": {
                        "status": 0
                    }
                }
            )

            disabled_hosts = self.count(
                "host.get",
                {
                    "proxyids": administrative,
                    "filter": {
                        "status": 1
                    }
                }
            )

        # ====================================
        # CLASSIFICATION SUMMARY
        # ====================================

        return {

            "proxies": len(proxies),

            "operational_proxies": len(
                operational
            ),

            "administrative_proxies": len(
                administrative
            ),

            "administrative_hosts": (
                enabled_hosts + disabled_hosts
            ),

            "administrative_enabled_hosts": (
                enabled_hosts
            ),

            "administrative_disabled_hosts": (
                disabled_hosts
            )

        }

    # ========================================
    # ENVIRONMENT COLLECTION
    # ========================================

    def collect(self):

        started = time.perf_counter()

        now = datetime.now(timezone.utc)

        # ====================================
        # INITIALIZE METRICS
        # ====================================

        summary = {

            metric: None

            for metric in self.METRICS

        }

        summary.update({

            metric: None

            for metric in self.PROXY_METRICS

        })

        errors = []

        fatal_error = None

        # ====================================
        # METADATA
        # ====================================

        metadata = {

            "collection_id": now.strftime(
                "%Y%m%dT%H%M%SZ"
            ),

            "environment_id": self.environment_id,

            "zabbix_version": None,

            "collected_at": now.strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),

            "collection_status": "success",

            "collection_duration": 0,

            "schema_version": self.SCHEMA_VERSION

        }

        # ====================================
        # API VERSION
        # ====================================

        try:

            metadata["zabbix_version"] = (
                self.service.get_version()
            )

        except ZabbixAPIError as e:

            fatal_error = e.to_dict()

        # ====================================
        # COLLECT METRICS
        # ====================================

        if fatal_error is None:

            for metric, definition in self.METRICS.items():

                method, params = definition

                try:

                    summary[metric] = self.count(
                        method,
                        params
                    )

                except ZabbixAPIError as e:

                    errors.append({

                        "metric": metric,

                        **e.to_dict()

                    })

                    if e.code in self.FATAL_ERRORS:

                        fatal_error = e.to_dict()

                        break

        # ====================================
        # COLLECT PROXY CLASSIFICATION
        # ====================================

        if fatal_error is None:

            try:

                proxy_summary = (
                    self.collect_proxy_classification(
                        metadata["zabbix_version"]
                    )
                )

                summary.update(proxy_summary)

            except ZabbixAPIError as e:

                errors.append({

                    "metric": "proxy_classification",

                    **e.to_dict()

                })

                if e.code in self.FATAL_ERRORS:

                    fatal_error = e.to_dict()

        # ====================================
        # COLLECTION STATUS
        # ====================================

        collected = sum(

            value is not None

            for value in summary.values()

        )

        if collected == 0:

            metadata["collection_status"] = "failed"

        elif fatal_error or errors:

            metadata["collection_status"] = "partial"

        else:

            metadata["collection_status"] = "success"

        # ====================================
        # COLLECTION DURATION
        # ====================================

        metadata["collection_duration"] = round(

            time.perf_counter() - started,

            3

        )

        # ====================================
        # COLLECTION STATISTICS
        # ====================================

        metadata["metrics_total"] = len(
            summary
        )

        metadata["metrics_collected"] = collected

        metadata["metrics_missing"] = (
            len(summary) - collected
        )

        # ====================================
        # FINAL RESPONSE
        # ====================================

        result = {

            "metadata": metadata,

            "summary": summary

        }

        if fatal_error:

            result["error"] = fatal_error

        if errors:

            result["errors"] = errors

        return result