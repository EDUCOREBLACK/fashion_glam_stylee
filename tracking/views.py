from django.conf import settings
from django.shortcuts import render
from django_ratelimit.decorators import ratelimit

from orders.models import Order


@ratelimit(key="ip", rate=settings.RATELIMIT_TRACKING, method="POST", block=False)
def track_order(request):
    order = None
    error = None

    if request.method == "POST":
        # Evita enumerar códigos de seguimiento a fuerza bruta.
        if getattr(request, "limited", False):
            return render(
                request,
                "tracking/track.html",
                {
                    "order": None,
                    "error": (
                        "Demasiadas consultas de seguimiento. Espera un minuto "
                        "y vuelve a probar."
                    ),
                },
                status=429,
            )

        tracking_code = request.POST.get("tracking_code")
        contact = request.POST.get("contact")  # email or phone

        try:
            # Simple check for either email or phone
            order = Order.objects.get(tracking_code=tracking_code)
            if order.customer_email != contact and order.customer_phone != contact:
                order = None
                error = "Los datos de contacto no coinciden con este pedido."
        except Order.DoesNotExist:
            error = "Código de seguimiento no encontrado."

    return render(request, "tracking/track.html", {"order": order, "error": error})
