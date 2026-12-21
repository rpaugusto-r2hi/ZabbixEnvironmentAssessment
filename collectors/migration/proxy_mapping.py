
from collections import Counter


class ProxyMapping:

    # ========================================
    # MANUAL MAPPING
    # Proxy ID -> Monitoring Host ID
    # ========================================

    MANUAL_MAPPING = {

        # "14640": "12995",

    }

    # ========================================
    # COLLECTION
    # ========================================

    @classmethod
    def collect(cls, proxies, technical):

        server_map = {}
        host_map = {}
        inventory = []

        # ====================================
        # INDEX TECHNICAL INVENTORY
        # ====================================

        for server in technical["inventory"]:

            hostid = str(server["hostid"])

            proxyid = str(
                server["monitored_by_proxyid"]
            )

            host_map[hostid] = server

            server_map.setdefault(
                proxyid, []
            ).append(server)

        # ====================================
        # MAP PROXIES TO SERVERS
        # ====================================

        for proxy in proxies["inventory"]:

            proxyid = str(proxy["proxyid"])

            matches = server_map.get(
                proxyid, []
            )

            record = dict(proxy)

            record.update({

                "mapping_status": "NOT_FOUND",
                "mapping_method": None,
                "mapping_candidates": len(matches),
                "mapping_warning": None,

                "monitoring_hostid": None,
                "monitoring_hostname": None,
                "monitoring_status": None,

                "self_monitored": None,

                "technical": None,
                "technical_coverage": None,
                "metric_details": {},

                "candidate_servers": []

            })

            server = None

            # ================================
            # MANUAL MAPPING
            # ================================

            if proxyid in cls.MANUAL_MAPPING:

                hostid = str(
                    cls.MANUAL_MAPPING[proxyid]
                )

                server = host_map.get(hostid)

                record["mapping_method"] = "manual"

                if server is not None:

                    record["mapping_status"] = (
                        "CONFIRMED"
                    )

                else:

                    record["mapping_warning"] = (
                        "Manual host ID not found."
                    )

            # ================================
            # AUTOMATIC MAPPING
            # ================================

            elif len(matches) == 1:

                server = matches[0]

                record["mapping_status"] = (
                    "CANDIDATE"
                )

                record["mapping_method"] = (
                    "self_monitoring"
                )

            # ================================
            # AMBIGUOUS MAPPING
            # ================================

            elif len(matches) > 1:

                record["mapping_status"] = (
                    "AMBIGUOUS"
                )

                record["mapping_method"] = (
                    "self_monitoring"
                )

                record["candidate_servers"] = [

                    {
                        "hostid": host["hostid"],
                        "hostname": host["hostname"]
                    }

                    for host in matches

                ]

                record["mapping_warning"] = (
                    "Multiple monitoring hosts found."
                )

            # ================================
            # TECHNICAL INFORMATION
            # ================================

            if server is not None:

                record["monitoring_hostid"] = (
                    server["hostid"]
                )

                record["monitoring_hostname"] = (
                    server["hostname"]
                )

                record["monitoring_status"] = (
                    server.get("monitoring_status")
                )

                record["technical"] = (
                    server.get("technical")
                )

                record["metric_details"] = (
                    server.get("metric_details", {})
                )

                record["technical_coverage"] = (
                    server.get("collection_coverage")
                )

                # ============================
                # SELF MONITORING VALIDATION
                # ============================

                record["self_monitored"] = (

                    str(
                        server["monitored_by_proxyid"]
                    ) == proxyid

                )

                if not record["self_monitored"]:

                    record["mapping_warning"] = (
                        "Server monitored by another "
                        "proxy or directly by server."
                    )

            inventory.append(record)

        # ====================================
        # VALIDATE DUPLICATE ASSOCIATIONS
        # ====================================

        assigned_hosts = Counter(

            str(proxy["monitoring_hostid"])

            for proxy in inventory

            if proxy["monitoring_hostid"] is not None

        )

        for proxy in inventory:

            hostid = proxy["monitoring_hostid"]

            if (
                hostid is not None
                and assigned_hosts[str(hostid)] > 1
            ):

                proxy["mapping_status"] = (
                    "AMBIGUOUS"
                )

                proxy["mapping_warning"] = (
                    "Server associated with "
                    "multiple proxies."
                )

        # ====================================
        # MAPPING STATISTICS
        # ====================================

        statuses = Counter(

            proxy["mapping_status"]

            for proxy in inventory

        )

        total = len(inventory)

        mapped = (
            statuses["CONFIRMED"]
            + statuses["CANDIDATE"]
        )

        # ====================================
        # MAPPING SUMMARY
        # ====================================

        summary = {

            "total_proxies": total,

            "confirmed": statuses["CONFIRMED"],

            "candidates": statuses["CANDIDATE"],

            "ambiguous": statuses["AMBIGUOUS"],

            "not_found": statuses["NOT_FOUND"],

            "self_monitored": sum(

                proxy["mapping_status"] in (
                    "CONFIRMED", "CANDIDATE"
                )

                and proxy["self_monitored"] is True

                for proxy in inventory

            ),

            "externally_monitored": sum(

                proxy["mapping_status"] in (
                    "CONFIRMED", "CANDIDATE"
                )

                and proxy["self_monitored"] is False

                for proxy in inventory

            ),

            "mapping_coverage": round(

                mapped / total * 100,

                2

            ) if total else None,

            "mapping_consistent": (

                sum(statuses.values()) == total

                and statuses["AMBIGUOUS"] == 0

            )

        }

        # ====================================
        # FINAL RESPONSE
        # ====================================

        return {

            "collection_status": "success",

            "mapping_method": (
                "manual_and_self_monitoring"
            ),

            "summary": summary,

            "inventory": inventory

        }
