#!/bin/sh
# =============================================================================
# Healthcheck del contenedor de copias.
# Sano si la última copia tiene menos de 2 intervalos (+ margen) de antigüedad.
# =============================================================================
set -eu

INTERVAL="${BACKUP_INTERVAL_SECONDS:-86400}"
MAX_AGE=$((INTERVAL * 2 + 600))
LAST="$(cat /backups/.last_backup 2>/dev/null || echo 0)"
NOW="$(date +%s)"

if [ $((NOW - LAST)) -lt "$MAX_AGE" ]; then
    exit 0
fi

echo "última copia demasiado antigua" >&2
exit 1
