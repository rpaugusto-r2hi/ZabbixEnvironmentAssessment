
import argparse
import json
import os
import time

from pathlib import Path
from datetime import datetime, timezone

from modules.config_service import ConfigService
from modules.zabbix_service import ZabbixService
from modules.exceptions import ZabbixAPIError

from collectors.migration.proxies import ProxyCollector
from collectors.migration.proxy_technical import ProxyTechnicalCollector
from collectors.migration.proxy_mapping import ProxyMapping
from collectors.migration.proxy_summary import ProxySummary


# ========================================
# CONFIGURATION
# ========================================

BASE_DIR = Path(__file__).resolve().parent

SCHEMA_VERSION = "1.1"

PAYLOAD_WARNING_BYTES = 55000
PAYLOAD_MAX_BYTES = 60000


# ========================================
# COMMAND LINE ARGUMENTS
# ========================================

def get_arguments():
    parser = argparse.ArgumentParser(
        description="Zabbix Migration Assessment"
    )

    parser.add_argument(
        "--mode",
        choices=["compact", "full"],
        default="compact",
        help="Output mode: compact or full"
    )

    return parser.parse_args()


# ========================================
# JSON SERIALIZATION
# ========================================

def serialize(data):
    return json.dumps(
        data,
        ensure_ascii=False,
        separators=(",", ":")
    )


# ========================================
# INITIALIZE RESULT
# ========================================

def initialize_result(mode):
    now = datetime.now(timezone.utc)

    return {
        "metadata": {
            "collection_id": now.strftime("%Y%m%dT%H%M%SZ"),
            "environment_id": None,
            "source_version": None,
            "target_version": "8.0 LTS",
            "migration_strategy": "new_infrastructure",
            "collected_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "collection_status": "failed",
            "collection_duration": 0,
            "schema_version": SCHEMA_VERSION,
            "output_mode": mode
        },
        "target_infrastructure": {
            "database": "provisioned",
            "server": "provisioned",
            "frontend": "provisioned"
        },
        "assessment": {
            "proxies": None
        }
    }


# ========================================
# OUTPUT MODE
# ========================================

def apply_output_mode(result, mode):
    if mode != "compact":
        return

    assessment = result.get("assessment") or {}
    proxies = assessment.get("proxies") or {}

    for proxy in proxies.get("inventory", []):
        proxy.pop("metric_details", None)


# ========================================
# PAYLOAD VALIDATION
# ========================================

def validate_payload(result):
    metadata = result["metadata"]

    metadata["payload"] = {
        "size_bytes": 0,
        "warning_bytes": PAYLOAD_WARNING_BYTES,
        "max_bytes": PAYLOAD_MAX_BYTES,
        "status": "OK"
    }

    payload = metadata["payload"]

    # Stabilize size after metadata insertion.
    for _ in range(10):
        size = len(serialize(result).encode("utf-8"))

        if size > PAYLOAD_MAX_BYTES:
            status = "EXCEEDED"
        elif size > PAYLOAD_WARNING_BYTES:
            status = "WARNING"
        else:
            status = "OK"

        if (
            payload["size_bytes"] == size
            and payload["status"] == status
        ):
            break

        payload["size_bytes"] = size
        payload["status"] = status

    return payload["status"]


# ========================================
# PAYLOAD LIMIT CONTROL
# ========================================

def enforce_payload_limit(result, mode):
    payload_status = validate_payload(result)

    # Full mode is intended for local analysis.
    if mode == "full":
        return

    if payload_status != "EXCEEDED":
        return

    original_size = result["metadata"]["payload"]["size_bytes"]

    result["assessment"] = None
    result["metadata"]["collection_status"] = "failed"

    result["error"] = {
        "code": "PAYLOAD_LIMIT_EXCEEDED",
        "message": "Assessment payload exceeds configured storage limit.",
        "original_size_bytes": original_size,
        "max_bytes": PAYLOAD_MAX_BYTES
    }

    validate_payload(result)


# ========================================
# PROXY ASSESSMENT
# ========================================

def collect_proxy_assessment(service, result):
    # Operational inventory.
    proxies = ProxyCollector(service).collect()

    # Preserve inventory if technical collection fails.
    result["assessment"]["proxies"] = proxies

    try:
        # Technical inventory.
        technical = ProxyTechnicalCollector(service).collect()

        # Proxy and Linux server mapping.
        mapping = ProxyMapping.collect(
            proxies,
            technical
        )

        # Final consolidated inventory.
        result["assessment"]["proxies"] = ProxySummary.collect(
            proxies,
            technical,
            mapping
        )

        result["metadata"]["collection_status"] = "success"

    except ZabbixAPIError as error:
        result["metadata"]["collection_status"] = "partial"
        result["error"] = error.to_dict()

    except Exception as error:
        result["metadata"]["collection_status"] = "partial"

        result["error"] = {
            "code": "PROXY_ASSESSMENT_ERROR",
            "message": type(error).__name__
        }


# ========================================
# MAIN
# ========================================

def main():
    args = get_arguments()
    started = time.perf_counter()

    service = None
    result = initialize_result(args.mode)

    try:
        # ====================================
        # LOAD CONFIGURATION
        # ====================================

        ConfigService.load_env(BASE_DIR / ".env")

        result["metadata"]["environment_id"] = (
            os.environ["ENVIRONMENT_ID"]
        )

        result["metadata"]["target_version"] = os.getenv(
            "ZABBIX_TARGET_VERSION",
            "8.0 LTS"
        )

        # ====================================
        # INITIALIZE API SERVICE
        # ====================================

        service = ZabbixService(
            url=os.environ["ZABBIX_URL"],
            token=os.environ["ZABBIX_TOKEN"],
            timeout=int(os.getenv("ZABBIX_TIMEOUT", "60")),
            verify_ssl=True,
            read_only=True
        )

        # ====================================
        # SOURCE VERSION VALIDATION
        # ====================================

        version = service.get_version()

        result["metadata"]["source_version"] = version

        if not version.startswith("6.0."):
            raise ZabbixAPIError(
                code="UNSUPPORTED_VERSION",
                message=(
                    "Migration collector currently "
                    "supports Zabbix 6.0."
                )
            )

        # ====================================
        # PROXY ASSESSMENT
        # ====================================

        collect_proxy_assessment(service, result)

    # ========================================
    # API ERROR
    # ========================================

    except ZabbixAPIError as error:
        result["error"] = error.to_dict()

    # ========================================
    # CONFIGURATION ERROR
    # ========================================

    except (KeyError, ValueError, OSError):
        result["error"] = {
            "code": "CONFIG_ERROR",
            "message": "Invalid migration configuration."
        }

    # ========================================
    # INTERNAL ERROR
    # ========================================

    except Exception as error:
        result["error"] = {
            "code": "INTERNAL_ERROR",
            "message": type(error).__name__
        }

    # ========================================
    # FINALIZATION
    # ========================================

    finally:
        if service is not None:
            try:
                service.close()
            except Exception as error:
                result["cleanup_error"] = {
                    "code": "SERVICE_CLOSE_ERROR",
                    "message": type(error).__name__
                }

        result["metadata"]["collection_duration"] = round(
            time.perf_counter() - started,
            3
        )

    # ========================================
    # APPLY OUTPUT MODE
    # ========================================

    apply_output_mode(result, args.mode)

    # ========================================
    # VALIDATE PAYLOAD
    # ========================================

    enforce_payload_limit(result, args.mode)

    # ========================================
    # JSON OUTPUT
    # ========================================

    print(serialize(result))


if __name__ == "__main__":
    main()
