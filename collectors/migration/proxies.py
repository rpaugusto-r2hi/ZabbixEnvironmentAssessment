
import time

from modules.exceptions import ZabbixAPIError

class ProxyCollector:
    STALE_SECONDS = 900

    def __init__(self, service):
        self.service = service

    # ========================================
    # GET PROXIES - ZABBIX 6.0
    # ========================================
    def get_proxies(self):
        params = {
            "output": [
                "proxyid",
                "host",
                "status",
                "lastaccess"
            ],
            "sortfield": "host"
        }
        return self.service.call("proxy.get",params)

    # ========================================
    # GET HOSTS - ZABBIX 6.0
    # ========================================
    def get_hosts(self):
        params = {
            "output": [
                "hostid",
                "status",
                "proxy_hostid"
            ]
        }
        return self.service.call("host.get",params)

    # ========================================
    # PROXY MODE
    # ========================================
    @staticmethod
    def get_proxy_mode(status):
        mapping = {"5": "active","6": "passive"}
        return mapping.get(str(status),"unknown")

    # ========================================
    # INITIALIZE COUNTERS
    # ========================================
    @staticmethod
    def counters():
        return {
            "hosts": 0,
            "enabled_hosts": 0,
            "disabled_hosts": 0,
            "unknown_status_hosts": 0
        }

    # ========================================
    # INCREMENT HOST COUNTERS
    # ========================================
    @staticmethod
    def add_host(counters, host):
        counters["hosts"] += 1
        status = str(host.get("status", ""))

        if status == "0":
            counters["enabled_hosts"] += 1
        elif status == "1":
            counters["disabled_hosts"] += 1
        else:
            counters["unknown_status_hosts"] += 1

    # ========================================
    # MIGRATION CLASSIFICATION
    # ========================================
    @classmethod
    def classify_proxy(cls, proxy):
        if proxy["hosts"] == 0:
            return "EMPTY_PROXY"

        if proxy["unknown_status_hosts"] > 0:
            return "MANUAL_REVIEW"

        if proxy["enabled_hosts"] == 0:
            return "DECOMMISSION_REVIEW"

        age = proxy["lastaccess_age"]

        if age is None or age > cls.STALE_SECONDS:
            return "COMMUNICATION_REVIEW"

        return "MIGRATION_CANDIDATE"

    # ========================================
    # COLLECTION
    # ========================================
    def collect(self):
        started = time.perf_counter()
        proxies = self.get_proxies()
        hosts = self.get_hosts()

        if (not isinstance(proxies, list) or not isinstance(hosts, list)):
            raise ZabbixAPIError(code="INVALID_RESPONSE",message="Invalid proxy or host inventory.")

        now = int(time.time())
        proxy_map = {}
        server_hosts = self.counters()
        unresolved_hosts = self.counters()

        # ====================================
        # BUILD PROXY INVENTORY
        # ====================================
        for proxy in proxies:
            proxyid = str(proxy["proxyid"])
            lastaccess = int(proxy.get("lastaccess") or 0)
            proxy_map[proxyid] = {
                "proxyid": proxyid,
                "name": proxy["host"],
                "mode": self.get_proxy_mode(proxy.get("status")),
                "lastaccess": lastaccess or None,
                "lastaccess_age": (
                    max(0, now - lastaccess)
                    if lastaccess > 0
                    else None
                ),
                **self.counters()
            }

        # ====================================
        # DISTRIBUTE HOSTS
        # ====================================
        for host in hosts:
            proxyid = str(host.get("proxy_hostid", ""))
            if proxyid == "0":
                self.add_host(server_hosts,host)
            elif proxyid in proxy_map:
                self.add_host(proxy_map[proxyid],host)
            else:
                self.add_host(unresolved_hosts,host)

        # PROXY INVENTORY
        inventory = list(proxy_map.values())

        # MIGRATION CLASSIFICATION
        for proxy in inventory:
            proxy["migration_classification"] = (self.classify_proxy(proxy))
            proxy["migration_status"] = ("NOT_ASSESSED")

        # SORT INVENTORY
        inventory.sort(key=lambda proxy: proxy["enabled_hosts"],reverse=True)

        # HOST STATISTICS
        total_proxy_hosts = sum(
            proxy["hosts"]
            for proxy in inventory
        )
        total_enabled_hosts = sum(
            proxy["enabled_hosts"]
            for proxy in inventory
        )
        total_disabled_hosts = sum(
            proxy["disabled_hosts"]
            for proxy in inventory
        )

        # INITIALIZE SUMMARY
        summary = {
            "total_proxies": len(inventory),
            "active_proxies": sum(
                proxy["mode"] == "active"
                for proxy in inventory
            ),
            "passive_proxies": sum(
                proxy["mode"] == "passive"
                for proxy in inventory
            ),
            "unknown_mode_proxies": sum(
                proxy["mode"] == "unknown"
                for proxy in inventory
            ),
            "proxies_without_hosts": sum(
                proxy["hosts"] == 0
                for proxy in inventory
            ),
            "proxies_without_enabled_hosts": sum(
                proxy["enabled_hosts"] == 0
                for proxy in inventory
            ),
            "proxies_without_lastaccess": sum(
                proxy["lastaccess"] is None
                for proxy in inventory
            ),
            "proxies_stale_15m": sum(
                proxy["lastaccess_age"] is not None
                and proxy["lastaccess_age"] > self.STALE_SECONDS
                for proxy in inventory
            ),
            "total_hosts": len(hosts),
            "hosts_by_proxy": total_proxy_hosts,
            "enabled_hosts_by_proxy": total_enabled_hosts,
            "disabled_hosts_by_proxy": total_disabled_hosts,
            "hosts_by_server": server_hosts["hosts"],
            "enabled_hosts_by_server": server_hosts[
                "enabled_hosts"
            ],
            "disabled_hosts_by_server": server_hosts[
                "disabled_hosts"
            ],
            "unresolved_hosts": unresolved_hosts["hosts"]
        }

        # MIGRATION SUMMARY
        classifications = [
            "MIGRATION_CANDIDATE",
            "COMMUNICATION_REVIEW",
            "DECOMMISSION_REVIEW",
            "EMPTY_PROXY",
            "MANUAL_REVIEW"
        ]

        summary["migration_classification"] = {
            classification.lower(): sum(
                proxy["migration_classification"]
                == classification
                for proxy in inventory
            )
            for classification in classifications
        }

        # INVENTORY VALIDATION
        summary["inventory_consistent"] = (
            summary["total_hosts"] == (
                summary["hosts_by_proxy"]
                + summary["hosts_by_server"]
                + summary["unresolved_hosts"]
            )
        )

        # CLASSIFICATION VALIDATION
        summary["classification_consistent"] = (
            sum(summary["migration_classification"].values())
            == summary["total_proxies"]
        )

        # FINAL RESPONSE
        return {
            "collection_status": "success",
            "collection_duration": round(time.perf_counter() - started,3),
            "summary": summary,
            "server": server_hosts,
            "unresolved": unresolved_hosts,
            "inventory": inventory
        }
