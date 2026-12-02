"""Utilidades compartidas de rate limiting."""


def client_ip(request):
    """Devuelve la IP real del cliente.

    En Docker, nginx es el único proxy de confianza y **sobrescribe**
    ``X-Real-IP`` con ``$remote_addr``, así que no se puede falsificar. Fuera
    de Docker (runserver) se usa ``REMOTE_ADDR``.
    """
    return (
        request.META.get("HTTP_X_REAL_IP")
        or request.META.get("REMOTE_ADDR")
        or "unknown"
    )
