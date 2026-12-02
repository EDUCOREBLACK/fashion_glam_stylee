#!/bin/sh
# =============================================================================
# Copia de seguridad de PostgreSQL y de la carpeta media.
#
# Se ejecuta dentro del contenedor `backup` (imagen postgres:16-alpine), que
# tiene montados /backups (volumen) y /media (volumen de imágenes, solo lectura).
#
# Las copias se escriben primero en un .tmp y solo se renombran si el comando
# termina bien: así nunca queda un backup corrupto con nombre definitivo.
# =============================================================================
set -eu

BACKUP_DIR="${BACKUP_DIR:-/backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-7}"
MEDIA_DIR="${MEDIA_DIR:-/media}"
STAMP="$(date +%Y%m%d_%H%M%S)"

mkdir -p "$BACKUP_DIR"

DB_TMP="${BACKUP_DIR}/db_${STAMP}.sql.gz.tmp"
DB_FILE="${BACKUP_DIR}/db_${STAMP}.sql.gz"

echo "[backup] PostgreSQL -> $(basename "$DB_FILE")"
if ! PGPASSWORD="${POSTGRES_PASSWORD}" pg_dump \
    --host="${POSTGRES_HOST:-db}" \
    --port="${POSTGRES_PORT:-5432}" \
    --username="${POSTGRES_USER:-fashion_glam}" \
    --dbname="${POSTGRES_DB:-fashion_glam}" \
    --no-owner --no-acl \
    | gzip -9 > "$DB_TMP"; then
    rm -f "$DB_TMP"
    echo "[backup] ERROR: pg_dump falló" >&2
    exit 1
fi
mv "$DB_TMP" "$DB_FILE"

if [ -d "$MEDIA_DIR" ] && [ -n "$(ls -A "$MEDIA_DIR" 2>/dev/null || true)" ]; then
    MEDIA_TMP="${BACKUP_DIR}/media_${STAMP}.tar.gz.tmp"
    MEDIA_FILE="${BACKUP_DIR}/media_${STAMP}.tar.gz"
    echo "[backup] media -> $(basename "$MEDIA_FILE")"
    tar czf "$MEDIA_TMP" -C "$MEDIA_DIR" .
    mv "$MEDIA_TMP" "$MEDIA_FILE"
fi

# Marca de tiempo para el healthcheck.
date +%s > "${BACKUP_DIR}/.last_backup"

# Retención.
find "$BACKUP_DIR" -maxdepth 1 -type f \
    \( -name 'db_*.sql.gz' -o -name 'media_*.tar.gz' \) \
    -mtime "+${RETENTION_DAYS}" -print -delete

# Restos de copias interrumpidas.
find "$BACKUP_DIR" -maxdepth 1 -type f -name '*.tmp' -mtime +1 -print -delete

echo "[backup] completado: ${STAMP}"
