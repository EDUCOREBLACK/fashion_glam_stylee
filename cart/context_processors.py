"""Datos de la tienda disponibles en todas las plantillas."""

from django.conf import settings

from .cart import get_cart

# Rutas donde no hace falta consultar el carrito (panel y admin).
SKIP_PREFIXES = ("/panel/", "/admin/")


def storefront(request):
    if request.path.startswith(SKIP_PREFIXES):
        cart_count = 0
    else:
        cart = get_cart(request)
        cart_count = cart.count if cart else 0

    return {
        "cart_count": cart_count,
        "whatsapp_number": settings.WHATSAPP_NUMBER,
    }
