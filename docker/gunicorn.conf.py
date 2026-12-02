"""Configuración de Gunicorn para el despliegue en contenedores.

Se lee por variables de entorno para poder ajustar el rendimiento sin
reconstruir la imagen (ver `.env.example`).
"""

import multiprocessing
import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"

# Regla habitual: 2 x núcleos + 1, con un mínimo de 2.
_default_workers = max(2, multiprocessing.cpu_count() * 2 + 1)
workers = int(os.environ.get("GUNICORN_WORKERS", _default_workers))

# gthread permite atender varias peticiones por worker mientras se espera
# a la base de datos (carga típica de Django: I/O bound).
worker_class = "gthread"
threads = int(os.environ.get("GUNICORN_THREADS", "4"))

timeout = int(os.environ.get("GUNICORN_TIMEOUT", "30"))
graceful_timeout = 30
keepalive = 5

# Recicla workers para que una fuga de memoria no tumbe el contenedor.
max_requests = int(os.environ.get("GUNICORN_MAX_REQUESTS", "1000"))
max_requests_jitter = 100

# Los logs van a stdout/stderr para que `docker logs` los capture.
accesslog = "-"
errorlog = "-"
loglevel = os.environ.get("GUNICORN_LOG_LEVEL", "info")

# El entrypoint ya ejecuta migrate/collectstatic: no hace falta precargar.
preload_app = False
