#!/usr/bin/env bash
# =============================================================================
# Entrypoint del contenedor web.
#
# 1. Espera a que PostgreSQL acepte conexiones (evita arranques en carrera).
# 2. Recolecta los estáticos que sirve nginx.
# 3. Aplica las migraciones (idempotente).
# 4. Crea/actualiza la cuenta del panel si hay credenciales definidas.
# 5. Arranca el proceso que recibe (Gunicorn).
# =============================================================================
set -euo pipefail

echo "[entrypoint] Fashion Glam Stylee — arrancando"

# --- 1. Esperar a PostgreSQL -------------------------------------------------
python - <<'PY'
import os
import sys
import time

if os.environ.get("DB_ENGINE", "sqlite").lower() != "postgres":
    print("[entrypoint] DB_ENGINE != postgres: no hay base de datos que esperar.")
    sys.exit(0)

import psycopg

host = os.environ.get("POSTGRES_HOST", "db")
port = os.environ.get("POSTGRES_PORT", "5432")
user = os.environ.get("POSTGRES_USER", "fashion_glam")
password = os.environ.get("POSTGRES_PASSWORD", "")
dbname = os.environ.get("POSTGRES_DB", "fashion_glam")

print(f"[entrypoint] esperando a PostgreSQL en {host}:{port} ...")
for attempt in range(1, 61):
    try:
        with psycopg.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            dbname=dbname,
            connect_timeout=3,
        ):
            print(f"[entrypoint] PostgreSQL disponible (intento {attempt}).")
            break
    except psycopg.OperationalError:
        time.sleep(1)
else:
    print("[entrypoint] ERROR: PostgreSQL no respondió a tiempo.", file=sys.stderr)
    sys.exit(1)
PY

# --- 2. Estáticos ------------------------------------------------------------
echo "[entrypoint] collectstatic"
python manage.py collectstatic --noinput

# --- 3. Migraciones ----------------------------------------------------------
echo "[entrypoint] migrate"
python manage.py migrate --noinput

# --- 3b. Tabla de caché (rate limiting compartido entre workers) -------------
if [ "${CACHE_BACKEND:-locmem}" = "db" ]; then
    echo "[entrypoint] createcachetable"
    python manage.py createcachetable
fi

# --- 4. Cuenta del panel -----------------------------------------------------
if [ -n "${PANEL_ADMIN_USERNAME:-}" ] && [ -n "${PANEL_ADMIN_PASSWORD:-}" ]; then
    echo "[entrypoint] create_admin"
    python manage.py create_admin
else
    echo "[entrypoint] PANEL_ADMIN_USERNAME/PANEL_ADMIN_PASSWORD no definidos: se omite create_admin."
fi

# --- 5. Proceso principal ----------------------------------------------------
echo "[entrypoint] arrancando: $*"
exec "$@"
