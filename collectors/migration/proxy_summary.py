
import re
from collections import Counter


class ProxySummary:

    # ========================================
    # KERNEL NORMALIZATION
    # ========================================

    @staticmethod
    def normalize_kernel(value):

        if not value:
            return None

        match = re.search(
            r"Linux version\s+(\S+)",
            str(value)
        )

        return match.group(1) if match else None

    # ========================================
    # ARCHITECTURE NORMALIZATION
    # ========================================

    @staticmethod
    def normalize_architecture(kernel):

        if not kernel:
            return None

        architectures = [
            "x86_64",
            "aarch64",
            "ppc64le",
            "s390x",
            "i686",
            "i386"
        ]

        for architecture in architectures:

            if architecture in kernel:
                return architecture

        return None

    # ========================================
    # VERSION FAMILY
    # ========================================

    @staticmethod
    def version_family(version):

        if not version:
            return "unknown"

        match = re.match(
            r"^(\d+\.\d+)",
            str(version)
        )

        return match.group(1) if match else "unknown"

    # ========================================
    # AGENT VARIANT
    # ========================================

    @staticmethod
    def agent_variant(value):

        mapping = {
            "1": "classic",
            "2": "agent2"
        }

        return mapping.get(
            str(value),
            "unknown"
        )

    # ========================================
    # TECHNICAL NORMALIZATION
    # ========================================

    @classmethod
    def normalize_technical(cls, technical):

        if not technical:
            return None

        kernel = (
            technical.get("kernel")
            or cls.normalize_kernel(
                technical.get("operating_system_full")
            )
        )

        architecture = (
            technical.get("architecture")
            or cls.normalize_architecture(kernel)
        )

        return {

            "proxy_version": technical.get(
                "proxy_version"
            ),

            "agent_version": technical.get(
                "agent_version"
            ),

            "agent_variant": technical.get(
                "agent_variant"
            ),

           "operating_system": (
                technical.get("operating_system_name")
                or technical.get("operating_system_short")
                or technical.get("operating_system")
            ),

            "kernel": kernel,

            "architecture": architecture,

            "cpu_count": technical.get(
                "cpu_count"
            ),

            "memory_total": technical.get(
                "memory_total"
            ),

            "uptime": technical.get(
                "uptime"
            ),

            "database_engine": technical.get(
                "database_engine"
            ),

            "database_version": technical.get(
                "database_version"
            )

        }

    # ========================================
    # COMPACT METRIC DETAILS
    # ========================================

    @staticmethod
    def normalize_metric_details(details):

        result = {}

        for metric, data in details.items():

            result[metric] = {

                "itemid": data.get("itemid"),

                "lastclock": data.get("lastclock"),

                "available": data.get(
                    "available", False
                )

            }

        return result

    # ========================================
    # BUILD PROXY RECORD
    # ========================================

    @classmethod
    def normalize_proxy(cls, proxy):

        technical = cls.normalize_technical(
            proxy.get("technical")
        )

        mapping_status = proxy.get(
            "mapping_status",
            "NOT_FOUND"
        )

        return {

            "proxyid": proxy["proxyid"],

            "name": proxy["name"],

            "mode": proxy["mode"],

            "lastaccess": proxy.get("lastaccess"),

            "lastaccess_age": proxy.get(
                "lastaccess_age"
            ),

            "hosts": proxy["hosts"],

            "enabled_hosts": proxy["enabled_hosts"],

            "disabled_hosts": proxy["disabled_hosts"],

            "unknown_status_hosts": proxy.get(
                "unknown_status_hosts", 0
            ),

            "migration_classification": proxy.get(
                "migration_classification"
            ),

            "migration_status": proxy.get(
                "migration_status",
                "NOT_ASSESSED"
            ),

            "mapping": {

                "status": mapping_status,

                "method": proxy.get(
                    "mapping_method"
                ) or (
                    "self_monitoring"
                    if mapping_status == "CANDIDATE"
                    else None
                ),

                "candidates": proxy.get(
                    "mapping_candidates", 0
                ),

                "hostid": proxy.get(
                    "monitoring_hostid"
                ),

                "hostname": proxy.get(
                    "monitoring_hostname"
                ),

                "self_monitored": proxy.get(
                    "self_monitored"
                ),

                "warning": proxy.get(
                    "mapping_warning"
                ),

                "candidate_servers": proxy.get(
                    "candidate_servers", []
                )

            },

            "technical": technical,

            "metric_details": cls.normalize_metric_details(
                proxy.get("metric_details", {})
            )

        }

    # ========================================
    # DISTRIBUTIONS
    # ========================================

    @classmethod
    def build_distributions(cls, inventory):

        proxy_versions = Counter()

        agent_versions = Counter()

        agent_families = Counter()

        agent_variants = Counter()

        operating_systems = Counter()

        architectures = Counter()

        database_engines = Counter()

        for proxy in inventory:

            mapping = proxy["mapping"]

            technical = (
                proxy.get("technical") or {}
                if mapping["status"] in (
                    "CONFIRMED", "CANDIDATE"
                )
                else {}
            )

            proxy_versions[
                technical.get("proxy_version")
                or "unknown"
            ] += 1

            agent_version = technical.get(
                "agent_version"
            )

            agent_versions[
                agent_version or "unknown"
            ] += 1

            agent_families[
                cls.version_family(agent_version)
            ] += 1

            agent_variants[
                cls.agent_variant(
                    technical.get("agent_variant")
                )
            ] += 1

            operating_systems[
                technical.get("operating_system")
                or "unknown"
            ] += 1

            architectures[
                technical.get("architecture")
                or "unknown"
            ] += 1

            database_engines[
                technical.get("database_engine")
                or "unknown"
            ] += 1

        return {

            "proxy_versions": dict(proxy_versions),

            "agent_versions": dict(agent_versions),

            "agent_version_family": dict(agent_families),

            "agent_variants": dict(agent_variants),

            "operating_systems": dict(operating_systems),

            "architectures": dict(architectures),

            "database_engines": dict(database_engines)

        }

    # ========================================
    # TECHNICAL COVERAGE
    # ========================================

    @staticmethod
    def build_coverage(inventory):

        metrics = [

            "proxy_version",
            "agent_version",
            "agent_variant",
            "operating_system",
            "kernel",
            "architecture",
            "cpu_count",
            "memory_total",
            "uptime",
            "database_engine",
            "database_version"

        ]

        result = {}

        total = len(inventory)

        for metric in metrics:

            available = sum(

                proxy["mapping"]["status"] in (
                    "CONFIRMED", "CANDIDATE"
                )

                and (proxy.get("technical") or {}).get(
                    metric
                ) is not None

                for proxy in inventory

            )

            result[metric] = {

                "available": available,

                "missing": total - available,

                "coverage": round(
                    available / total * 100,
                    2
                ) if total else None

            }

        return result
    
    # ========================================
    # MAPPING SUMMARY
    # ========================================
    @staticmethod
    def build_mapping_summary(inventory):
    
        statuses = Counter(
        
            proxy["mapping"]["status"]
    
            for proxy in inventory
    
        )
    
        total = len(inventory)
    
        mapped = (
            statuses["CONFIRMED"]
            + statuses["CANDIDATE"]
        )
    
        return {
        
            "total_proxies": total,
    
            "confirmed": statuses["CONFIRMED"],
    
            "candidates": statuses["CANDIDATE"],
    
            "ambiguous": statuses["AMBIGUOUS"],
    
            "not_found": statuses["NOT_FOUND"],
    
            "self_monitored": sum(
            
                proxy["mapping"]["status"] in (
                    "CONFIRMED", "CANDIDATE"
                )
    
                and proxy["mapping"]["self_monitored"] is True
    
                for proxy in inventory
    
            ),
    
            "externally_monitored": sum(
            
                proxy["mapping"]["status"] in (
                    "CONFIRMED", "CANDIDATE"
                )
    
                and proxy["mapping"]["self_monitored"] is False
    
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

    # ========================================
    # CONSOLIDATION
    # ========================================

    @classmethod
    def collect(cls, proxies, technical, mapping):

        inventory = [

            cls.normalize_proxy(proxy)

            for proxy in mapping["inventory"]

        ]

        inventory.sort(

            key=lambda proxy: proxy["enabled_hosts"],

            reverse=True

        )

        technical_summary = {

            "total_groups": technical["summary"].get(
                "total_groups"
            ),

            "total_servers": technical["summary"].get(
                "total_servers"
            ),

            "technical_items_found": technical["summary"].get(
                "technical_items_found"
            ),

            "metric_coverage": cls.build_coverage(
                inventory
            )

        }

        return {

            "collection_status": "success",

            "summary": proxies["summary"],

            "server": proxies["server"],

            "unresolved": proxies["unresolved"],

            "technical_summary": technical_summary,

            "mapping_summary": cls.build_mapping_summary(
                inventory
            ),

            "distribution": cls.build_distributions(
                inventory
            ),

            "inventory": inventory

        }
