"""Opciones de entrega y sus costos.

El costo SIEMPRE se calcula en el servidor a partir del código elegido; nunca
se confía en un monto enviado por el navegador.
"""

from django.conf import settings


def shipping_options():
    return [
        {
            "code": "PICKUP",
            "label": "Retiro en tienda",
            "detail": "Coordinamos el lugar y la hora por WhatsApp",
            "cost": 0,
            "free": True,
        },
        {
            "code": "SANTIAGO",
            "label": "Delivery en Santiago",
            "detail": "Excepto comunas rurales",
            "cost": settings.SHIPPING_COST_SANTIAGO,
            "free": False,
        },
        {
            "code": "REGION",
            "label": "Envío a regiones",
            "detail": "Starken o Blue Express",
            "cost": settings.SHIPPING_COST_REGION,
            "free": False,
        },
    ]


def shipping_cost_for(code):
    for option in shipping_options():
        if option["code"] == code:
            return option["cost"]
    return 0


def is_valid_shipping(code):
    return any(option["code"] == code for option in shipping_options())
