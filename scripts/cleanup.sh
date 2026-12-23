#!/bin/bash

# ========================================
# ZABBIX ENVIRONMENT ASSESSMENT
# DATA RETENTION
# ========================================

set -euo pipefail

BASE_DIR="$(cd "$(dirname "$0")/.." && pwd)"

RETENTION_DAYS=365

MODE="${1:---dry-run}"

case "$MODE" in
    --dry-run|--execute)
        ;;
    *)
        echo "Usage: $0 [--dry-run|--execute]" >&2
        exit 1
        ;;
esac

echo "========================================"
echo "Assessment Data Retention"
echo "Timestamp: $(date '+%Y-%m-%d %H:%M:%S')"
echo "Retention: $RETENTION_DAYS days"
echo "Mode: $MODE"
echo "========================================"

# ========================================
# CLEAN GENERATED FILES
# ========================================

cleanup_directory() {

    local directory="$1"

    if [ ! -d "$directory" ]; then
        echo "[SKIP] Directory not found: $directory"
        return 0
    fi

    if [ -L "$directory" ]; then
        echo "[ERROR] Symbolic link rejected: $directory" >&2
        return 1
    fi

    echo "[SCAN] $directory"

    if [ "$MODE" = "--execute" ]; then

        find "$directory" \
            -type f \
            \( -name '*.html' \
            -o -name '*.csv' \
            -o -name '*.json' \) \
            -mmin "+$((RETENTION_DAYS * 1440))" \
            -print -delete

    else

        find "$directory" \
            -type f \
            \( -name '*.html' \
            -o -name '*.csv' \
            -o -name '*.json' \) \
            -mmin "+$((RETENTION_DAYS * 1440))" \
            -print

    fi

}

cleanup_directory "$BASE_DIR/data/reports"
cleanup_directory "$BASE_DIR/data/snapshots"

echo "[OK] Retention process completed."