#!/bin/sh
# =============================================================================
# Bucle de copias de seguridad: una al arrancar y luego cada N segundos.
# =============================================================================
set -eu

INTERVAL="${BACKUP_INTERVAL_SECONDS:-86400}"
SCRIPT="/usr/local/bin/backup.sh"

echo "[backup] intervalo configurado: ${INTERVAL}s (retención ${BACKUP_RETENTION_DAYS:-7} días)"

attempt=0
until /bin/sh "$SCRIPT"; do
    attempt=$((attempt + 1))
    if [ "$attempt" -ge 30 ]; then
        echo "[backup] ERROR: no se pudo crear la primera copia tras 30 intentos." >&2
        exit 1
    fi
    echo "[backup] reintento ${attempt}/30 en 10s..." >&2
    sleep 10
done

while true; do
    sleep "$INTERVAL"
    if ! /bin/sh "$SCRIPT"; then
        echo "[backup] ERROR en este ciclo; se reintenta en el siguiente." >&2
    fi
done
