
import os
import json
import time
import sys
import traceback

from pathlib import Path
from datetime import datetime, timezone

from modules.config_service import ConfigService

from modules.zabbix_service import ZabbixService
from modules.exceptions import ZabbixAPIError
from collectors.environment import EnvironmentCollector

BASE_DIR = Path(__file__).resolve().parent

def error_response(
    code,
    message,
    started,
    api_code=None,
    version=None
):

    now = datetime.now(timezone.utc)

    return {

        "metadata": {

            "collection_id": now.strftime(
                "%Y%m%dT%H%M%SZ"
            ),

            "environment_id": os.getenv(
                "ENVIRONMENT_ID",
                "UNKNOWN"
            ),

            "zabbix_version": version,

            "collected_at": now.strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),

            "collection_status": "failed",

            "collection_duration": round(
                time.perf_counter() - started,
                3
            ),

            "schema_version": (
                EnvironmentCollector.SCHEMA_VERSION
            ),

            "metrics_total": len(
                EnvironmentCollector.METRICS
            ),

            "metrics_collected": 0,

            "metrics_missing": len(
                EnvironmentCollector.METRICS
            )

        },

        "summary": {

            metric: None

            for metric in EnvironmentCollector.METRICS

        },

        "error": {

            "code": code,

            "message": message,

            "api_code": api_code

        }

    }


# ========================================
# CONFIGURATION VALIDATION
# ========================================

def validate_config():

    required = [

        "ZABBIX_URL",

        "ZABBIX_TOKEN",

        "ENVIRONMENT_ID"

    ]

    missing = [

        name

        for name in required

        if not os.getenv(name, "").strip()

    ]

    if missing:

        raise ZabbixAPIError(

            code="CONFIG_ERROR",

            message=(
                "Missing configuration: "
                + ", ".join(missing)
            )

        )


# ========================================
# MAIN
# ========================================

def main():

    started = time.perf_counter()

    service = None

    try:

        # ====================================
        # VALIDATE CONFIGURATION
        # ====================================

        ConfigService.load_env(BASE_DIR / ".env")
        
        validate_config()

        timeout = int(
            os.getenv("ZABBIX_TIMEOUT", "60")
        )

        if timeout <= 0:

            raise ValueError("Invalid timeout")

        # ====================================
        # INITIALIZE SERVICE
        # ====================================

        service = ZabbixService(

            url=os.environ["ZABBIX_URL"],

            token=os.environ["ZABBIX_TOKEN"],

            timeout=timeout,

            verify_ssl=True,

            read_only=True

        )

        # ====================================
        # INITIALIZE COLLECTOR
        # ====================================

        collector = EnvironmentCollector(

            service=service,

            environment_id=os.environ[
                "ENVIRONMENT_ID"
            ]

        )

        # ====================================
        # EXECUTE COLLECTION
        # ====================================

        result = collector.collect()

    # ========================================
    # API ERROR
    # ========================================

    except ZabbixAPIError as e:

        result = error_response(

            code=e.code,

            message=e.message,

            api_code=e.api_code,

            started=started,

            version=(
                service.version
                if service else None
            )

        )

    except (KeyError, ValueError) as e:
        result = error_response(code="CONFIG_ERROR",message="Invalid project configuration.",started=started)

    except OSError:
        result = error_response(code="CONFIG_ERROR",message="Unable to read environment configuration.",started=started)
    
    except Exception:
        if os.getenv("DEBUG", "false").lower() == "true":
            traceback.print_exc(file=sys.stderr)

        result = error_response(
            code="INTERNAL_ERROR",
            message="Unexpected collector error.",
            started=started,
            version=(service.version
                if service else None
            )

        )
    finally:
        if service is not None:
            service.close()

    print(json.dumps(result,ensure_ascii=False,separators=(",", ":")))

if __name__ == "__main__":
    main()
