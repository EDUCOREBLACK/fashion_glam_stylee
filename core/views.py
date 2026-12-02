"""Endpoints de infraestructura del proyecto."""

from django.db import connection
from django.http import JsonResponse


def healthz(request):
    """Endpoint de salud público para los healthchecks de Docker/nginx.

    Devuelve 200 solo si la base de datos responde, de modo que el
    orquestador pueda reiniciar o redirigir tráfico si algo falla.
    """
    try:
        connection.ensure_connection()
    except Exception:
        return JsonResponse({"status": "error", "database": "down"}, status=503)
    return JsonResponse({"status": "ok", "database": "up"})
