"""Mensajes de WhatsApp para cerrar pedidos."""

import urllib.parse

from django.conf import settings


def format_clp(amount):
    return f"${amount:,.0f}".replace(",", ".")


def build_order_message(order):
    lines = ["Hola Fashion Glam Stylee! ✨", "", "Quiero confirmar mi pedido:", ""]
    for item in order.items.select_related("product"):
        label = item.variant_label
        suffix = f" ({label})" if label else ""
        lines.append(
            f"• {item.quantity}x {item.product.name}{suffix} — "
            f"{format_clp(item.subtotal)}"
        )

    lines.append("")
    if order.shipping_cost:
        lines.append(
            f"Envío ({order.get_shipping_method_display()}): "
            f"{format_clp(order.shipping_cost)}"
        )
    lines.append(f"Total: {format_clp(order.total)}")
    lines.append("")
    lines.append(f"Mi código de seguimiento es: *{order.tracking_code}*")
    lines.append(f"Nombre: {order.customer_name}")

    if order.shipping_address:
        lines.append(
            f"Dirección: {order.shipping_address}, "
            f"{order.shipping_city}, {order.shipping_region}"
        )

    lines.append("¿Me indican los pasos para realizar el pago?")
    return "\n".join(lines)


def whatsapp_url(order):
    message = urllib.parse.quote(build_order_message(order))
    return f"https://wa.me/{settings.WHATSAPP_NUMBER}?text={message}"
