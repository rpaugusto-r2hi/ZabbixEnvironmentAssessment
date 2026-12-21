
import time

from modules.exceptions import ZabbixAPIError


class ProxyTechnicalCollector:

    GROUP_PREFIX = "MONITORING/ZABBIX/PROXY"

    METRICS = {
        "proxy_version": "zabbix[version]",
        "agent_version": "agent.version",
        "agent_variant": "agent.variant",
        "operating_system": "system.sw.os",
        "operating_system_full": "system.sw.os[full]",
        "operating_system_name": "system.sw.os[name]",
        "operating_system_short": "system.sw.os[short]",
        "kernel": "system.uname",
        "architecture": "system.sw.arch",
        "cpu_count": "system.cpu.num",
        "memory_total": "vm.memory.size[total]",
        "uptime": "system.uptime"
    }

    NUMERIC_METRICS = {
        "agent_variant",
        "cpu_count",
        "memory_total",
        "uptime"
    }

    def __init__(self, service):

        self.service = service

    # ========================================
    # GET PROXY HOST GROUPS
    # ========================================

    def get_groups(self):

        result = self.service.call(

            "hostgroup.get",

            {
                "output": [
                    "groupid",
                    "name"
                ],

                "search": {
                    "name": self.GROUP_PREFIX
                },

                "startSearch": True,

                "sortfield": "name"
            }

        )

        if not isinstance(result, list):

            raise ZabbixAPIError(
                code="INVALID_RESPONSE",
                message="Invalid proxy host group inventory."
            )

        return [

            group for group in result

            if group["name"] == self.GROUP_PREFIX

            or group["name"].startswith(
                self.GROUP_PREFIX + "/"
            )

        ]

    # ========================================
    # GET PROXY SERVERS
    # ========================================

    def get_hosts(self, groupids):

        if not groupids:

            return []

        return self.service.call(

            "host.get",

            {

                "output": [
                    "hostid",
                    "host",
                    "name",
                    "status",
                    "proxy_hostid"
                ],

                "groupids": groupids,

                "selectGroups": [
                    "groupid",
                    "name"
                ],

                "sortfield": "host"

            }

        )

    # ========================================
    # GET TECHNICAL ITEMS
    # ========================================

    def get_items(self, hostids):

        if not hostids:

            return []

        return self.service.call(

            "item.get",

            {

                "hostids": hostids,

                "output": [
                    "itemid",
                    "hostid",
                    "name",
                    "key_",
                    "lastvalue",
                    "lastclock",
                    "status",
                    "state"
                ],

                "filter": {

                    "key_": list(
                        self.METRICS.values()
                    )

                }

            }

        )

    # ========================================
    # INITIALIZE TECHNICAL DATA
    # ========================================

    def technical_defaults(self):

        return {

            metric: None

            for metric in self.METRICS

        }

    # ========================================
    # NORMALIZE ITEM VALUE
    # ========================================

    def normalize_value(self, metric, item):

        value = item.get("lastvalue")

        lastclock = int(
            item.get("lastclock") or 0
        )

        if lastclock <= 0:

            return None

        if value is None or str(value).strip() == "":

            return None

        if str(item.get("status")) != "0":

            return None

        if str(item.get("state")) != "0":

            return None

        if metric in self.NUMERIC_METRICS:

            try:

                number = int(value)

                return number if number >= 0 else None

            except (ValueError, TypeError):

                return None

        return str(value).strip()

    # ========================================
    # COLLECT TECHNICAL INVENTORY
    # ========================================

    def collect(self):

        started = time.perf_counter()

        now = int(time.time())

        groups = self.get_groups()

        groupids = [
            group["groupid"]
            for group in groups
        ]

        if not groupids:

            raise ZabbixAPIError(
                code="PROXY_GROUPS_NOT_FOUND",
                message="No proxy host groups found."
            )

        hosts = self.get_hosts(groupids)

        if not isinstance(hosts, list):

            raise ZabbixAPIError(
                code="INVALID_RESPONSE",
                message="Invalid proxy server inventory."
            )

        hostids = [
            host["hostid"]
            for host in hosts
        ]

        items = self.get_items(hostids)

        if not isinstance(items, list):

            raise ZabbixAPIError(
                code="INVALID_RESPONSE",
                message="Invalid technical item inventory."
            )

        host_map = {}

        # ====================================
        # BUILD SERVER INVENTORY
        # ====================================

        for host in hosts:

            hostid = str(host["hostid"])

            host_map[hostid] = {

                "hostid": hostid,

                "hostname": host["host"],

                "visible_name": host["name"],

                "monitoring_status": (

                    "enabled"

                    if str(host["status"]) == "0"

                    else "disabled"

                    if str(host["status"]) == "1"

                    else "unknown"

                ),

                "monitored_by_proxyid": str(
                    host.get("proxy_hostid", "0")
                ),

                "groups": [

                    group["name"]

                    for group in host.get("groups", [])

                ],

                "technical": self.technical_defaults(),

                "metric_details": {}

            }

        # ====================================
        # MAP ITEM KEYS
        # ====================================

        key_map = {

            key: metric

            for metric, key in self.METRICS.items()

        }

        # ====================================
        # PROCESS TECHNICAL ITEMS
        # ====================================

        for item in items:

            hostid = str(item["hostid"])

            metric = key_map.get(
                item["key_"]
            )

            if hostid not in host_map or not metric:

                continue

            server = host_map[hostid]

            lastclock = int(
                item.get("lastclock") or 0
            )

            value = self.normalize_value(
                metric,
                item
            )

            server["technical"][metric] = value

            server["metric_details"][metric] = {

                "itemid": item["itemid"],

                "key": item["key_"],

                "lastclock": lastclock or None,

                "age_seconds": (

                    max(0, now - lastclock)

                    if lastclock > 0

                    else None

                ),

                "available": value is not None,

                "item_status": item.get("status"),

                "item_state": item.get("state")

            }

        # ====================================
        # FINAL INVENTORY
        # ====================================

        inventory = list(
            host_map.values()
        )

        for server in inventory:

            collected = sum(

                value is not None

                for value in server["technical"].values()

            )

            total = len(self.METRICS)

            server["metrics_collected"] = collected

            server["metrics_total"] = total

            server["collection_coverage"] = round(

                collected / total * 100,

                2

            )

        # ====================================
        # SUMMARY
        # ====================================

        summary = {

            "total_groups": len(groups),

            "total_servers": len(inventory),

            "enabled_servers": sum(

                server["monitoring_status"] == "enabled"

                for server in inventory

            ),

            "disabled_servers": sum(

                server["monitoring_status"] == "disabled"

                for server in inventory

            ),

            "technical_items_found": len(items),

            "metric_coverage": {}

        }

        # ====================================
        # METRIC COVERAGE
        # ====================================

        for metric in self.METRICS:

            available = sum(

                server["technical"][metric] is not None

                for server in inventory

            )

            summary["metric_coverage"][metric] = {

                "available": available,

                "missing": len(inventory) - available

            }

        # ====================================
        # FINAL RESPONSE
        # ====================================

        return {

            "collection_status": "success",

            "collection_duration": round(
                time.perf_counter() - started,
                3
            ),

            "summary": summary,

            "groups": groups,

            "inventory": inventory

        }
