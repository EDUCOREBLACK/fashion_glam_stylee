"""Cliente mínimo de Mercado Pago (Checkout Pro).

Se usa la librería estándar (`urllib`) para no sumar dependencias. Si
`MERCADOPAGO_ACCESS_TOKEN` está vacío, la tienda funciona igual y el checkout
cierra por WhatsApp.
"""

import hashlib
import hmac
import json
import logging
import urllib.error
import urllib.request

from django.conf import settings

logger = logging.getLogger(__name__)

API_BASE = "https://api.mercadopago.com"


class MercadoPagoError(Exception):
    """Falla al comunicarse con Mercado Pago."""


def is_configured():
    return bool(getattr(settings, "MERCADOPAGO_ACCESS_TOKEN", ""))


def _request(method, path, payload=None):
    if not is_configured():
        raise MercadoPagoError("Mercado Pago no está configurado.")

    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")

    url = API_BASE + path
    if not url.startswith("https://"):
        raise MercadoPagoError("URL de Mercado Pago no permitida.")

    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Authorization", f"Bearer {settings.MERCADOPAGO_ACCESS_TOKEN}")
    request.add_header("Content-Type", "application/json")

    try:
        # API_BASE es HTTPS fijo; se valida el esquema arriba.
        with urllib.request.urlopen(  # nosec B310
            request, timeout=settings.MERCADOPAGO_TIMEOUT
        ) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        logger.error("Mercado Pago %s %s -> %s: %s", method, path, exc.code, detail)
        raise MercadoPagoError(f"Mercado Pago respondió {exc.code}.") from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        logger.error("Mercado Pago %s %s -> %s", method, path, exc)
        raise MercadoPagoError("No se pudo contactar a Mercado Pago.") from exc


def create_preference(order):
    """Crea la preferencia de pago y devuelve el JSON de Mercado Pago."""
    base_url = settings.DJANGO_SITE_URL.rstrip("/")

    items = [
        {
            "title": item.product.name,
            "description": (
                f"{item.product.brand} · {item.variant_label}"
                if item.variant_label
                else item.product.brand
            ),
            "quantity": item.quantity,
            "unit_price": float(item.price),
            "currency_id": "CLP",
        }
        for item in order.items.select_related("product")
    ]

    # El envío se cobra como una línea más para que el total coincida.
    if order.shipping_cost:
        items.append(
            {
                "title": f"Envío: {order.get_shipping_method_display()}",
                "quantity": 1,
                "unit_price": float(order.shipping_cost),
                "currency_id": "CLP",
            }
        )

    result_url = f"{base_url}/carrito/pago/resultado/?order={order.pk}"
    payload = {
        "items": items,
        "external_reference": str(order.pk),
        "statement_descriptor": "FASHIONGLAM",
        "back_urls": {
            "success": result_url,
            "pending": result_url,
            "failure": result_url,
        },
        "notification_url": f"{base_url}/carrito/pago/mercadopago/webhook/",
    }

    return _request("POST", "/checkout/preferences", payload)


def get_payment(payment_id):
    return _request("GET", f"/v1/payments/{payment_id}")


def extract_payment_id(request):
    """Obtiene (tipo, id) tanto del body JSON como de la query string."""
    topic = request.GET.get("type") or request.GET.get("topic") or ""
    payment_id = request.GET.get("data.id") or request.GET.get("id") or ""

    if request.body:
        try:
            body = json.loads(request.body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            body = {}
        topic = body.get("type") or body.get("topic") or topic
        payment_id = (body.get("data") or {}).get("id") or body.get("id") or payment_id

    return (str(payment_id) if payment_id else "", topic)


def verify_signature(request):
    """Valida `x-signature` si hay secreto configurado."""
    secret = getattr(settings, "MERCADOPAGO_WEBHOOK_SECRET", "")
    if not secret:
        return True

    header = request.headers.get("x-signature", "")
    request_id = request.headers.get("x-request-id", "")
    parts = {}
    for chunk in header.split(","):
        key, _, value = chunk.partition("=")
        if key and value:
            parts[key.strip()] = value.strip()

    timestamp = parts.get("ts")
    signature = parts.get("v1")
    if not timestamp or not signature:
        return False

    payment_id, _ = extract_payment_id(request)
    manifest = f"id:{payment_id};request-id:{request_id};ts:{timestamp};"
    expected = hmac.new(
        secret.encode("utf-8"), manifest.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(expected, signature)
