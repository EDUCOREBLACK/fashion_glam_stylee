import logging

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit

from catalog.models import Product, ProductVariant
from orders import mercadopago
from orders.models import Order, OrderItem
from orders.whatsapp import whatsapp_url

from .cart import CART_SESSION_KEY, add_product, close_cart, get_cart, resolve_variant
from .shipping import is_valid_shipping, shipping_cost_for, shipping_options

logger = logging.getLogger(__name__)


class StockError(Exception):
    """Un producto del carrito ya no tiene stock suficiente."""


def _normalize_cart(cart):
    """Ajusta cantidades a stock real, elimina agotados y variantes inactivas."""
    if cart is None:
        return False

    changed = False
    for item in cart.items.select_related("variant__product"):
        variant = item.variant
        if not variant.is_active or variant.stock < 1:
            item.delete()
            changed = True
        elif item.quantity > variant.stock:
            item.quantity = variant.stock
            item.save(update_fields=["quantity"])
            changed = True

    return changed


def _variant_options(product):
    """Variantes activas del producto, con una marca de disponibilidad."""
    return [
        {
            "variant": variant,
            "available": variant.stock > 0,
            "label": variant.size.label,
        }
        for variant in product.variants.filter(is_active=True).select_related("size")
    ]


def cart_detail(request):
    cart = get_cart(request)
    if _normalize_cart(cart):
        messages.info(request, "Ajustamos las cantidades al stock disponible.")

    items = (
        cart.items.select_related("variant__product", "variant__size") if cart else []
    )
    return render(
        request,
        "cart/detail.html",
        {
            "cart": cart,
            "items": items,
        },
    )


@require_POST
def cart_add(request, slug):
    product = get_object_or_404(Product, slug=slug, is_active=True)
    variant_id = request.POST.get("variant") or None

    requested = None
    if variant_id:
        requested = product.variants.filter(pk=variant_id, is_active=True).first()

    variant = resolve_variant(product, variant_id)

    # Si la talla pedida está agotada, avisamos y ofrecemos una disponible.
    if requested is not None and variant is not None and requested.pk != variant.pk:
        messages.error(
            request,
            f"La talla {requested.size.label} está agotada. "
            f"Te ofrecemos {variant.size.label}.",
        )

    if variant is None or variant.stock < 1:
        messages.error(request, "Ese producto está agotado.")
        return redirect("catalog:product_detail", slug=slug)

    try:
        quantity = int(request.POST.get("quantity", 1))
    except (TypeError, ValueError):
        quantity = 1

    cart = get_cart(request, create=True)
    added = add_product(cart, product, quantity, variant=variant)

    if added is None:
        messages.error(request, "Ese producto está agotado.")
    else:
        size = f" ({variant.size.label})" if variant.size else ""
        messages.success(request, f"Agregamos {product.name}{size} a tu bolsa.")

    next_url = request.POST.get("next") or ""
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)

    return redirect("cart:detail")


@require_POST
def cart_update(request, item_id):
    cart = get_cart(request)
    if cart is None:
        return redirect("cart:detail")

    item = get_object_or_404(
        cart.items.select_related("variant__product", "variant__size"), pk=item_id
    )
    variant = item.variant

    try:
        quantity = int(request.POST.get("quantity", 1))
    except (TypeError, ValueError):
        quantity = 1

    # Cambio de talla sin salir del carrito.
    new_variant_id = request.POST.get("variant")
    if new_variant_id and str(new_variant_id) != str(variant.pk):
        candidate = resolve_variant(item.variant.product, new_variant_id)
        if candidate is not None and candidate.stock > 0:
            existing = cart.items.filter(variant=candidate).exclude(pk=item.pk).first()
            if existing is not None:
                existing.quantity = min(
                    existing.quantity + item.quantity, candidate.stock
                )
                existing.save(update_fields=["quantity"])
                item.delete()
                messages.success(request, "Actualizamos la talla en tu bolsa.")
                return redirect("cart:detail")
            variant = candidate
            item.variant = candidate

    if quantity < 1 or variant.stock < 1:
        item.delete()
        messages.success(request, "Producto eliminado de la bolsa.")
    else:
        item.quantity = min(quantity, variant.stock)
        item.save(update_fields=["quantity", "variant"])
        if quantity > variant.stock:
            messages.info(
                request,
                f"Solo quedan {variant.stock} unidades de "
                f"{variant.product.name} ({variant.size.label}).",
            )

    return redirect("cart:detail")


@require_POST
def cart_remove(request, item_id):
    cart = get_cart(request)
    if cart is not None:
        item = cart.items.filter(pk=item_id).first()
        if item is not None:
            item.delete()
            messages.success(request, "Producto eliminado de la bolsa.")

    return redirect("cart:detail")


def _create_order(cart, items, data, shipping_cost, payment_method):
    """Crea el pedido y descuenta stock de las variantes de forma atómica."""
    with transaction.atomic():
        variant_ids = [item.variant_id for item in items]
        locked = {
            variant.id: variant
            for variant in ProductVariant.objects.select_for_update()
            .select_related("product", "size")
            .filter(id__in=variant_ids)
        }

        for item in items:
            variant = locked.get(item.variant_id)
            if variant is None:
                raise StockError("Una talla de tu bolsa ya no está disponible.")
            product = variant.product
            if not product.is_active:
                raise StockError(f"{product.name} ya no está disponible.")
            if not variant.is_active:
                raise StockError(
                    f"{product.name} ({variant.size.label}) ya no está disponible."
                )
            if variant.stock < item.quantity:
                raise StockError(
                    f"Stock insuficiente para {product.name} "
                    f"({variant.size.label}): quedan {variant.stock}."
                )

        order = Order.objects.create(
            customer_name=data["customer_name"],
            customer_email=data["customer_email"],
            customer_phone=data["customer_phone"],
            shipping_method=data["shipping_method"],
            shipping_address=data["shipping_address"],
            shipping_city=data["shipping_city"],
            shipping_region=data["shipping_region"],
            shipping_cost=shipping_cost,
            payment_method=payment_method,
            payment_status="PENDING",
            channel="WEB",
            notes=data.get("notes", ""),
        )

        for item in items:
            variant = locked[item.variant_id]
            OrderItem.objects.create(
                order=order,
                product=variant.product,
                variant=variant,
                size_label=variant.size.label,
                color_label=variant.color,
                variant_sku=variant.sku or "",
                price=variant.product.price,
                quantity=item.quantity,
            )
            variant.stock -= item.quantity
            variant.save(update_fields=["stock"])

        close_cart(cart)

    return order


@ratelimit(key="ip", rate=settings.RATELIMIT_CHECKOUT, method="POST", block=False)
def checkout(request):
    cart = get_cart(request)
    if _normalize_cart(cart):
        # El stock cambió mientras el cliente navegaba: lo devolvemos a la
        # bolsa para que confirme las cantidades reales antes de pagar.
        messages.info(
            request,
            "Ajustamos tu bolsa al stock disponible. Revisa las cantidades.",
        )
        return redirect("cart:detail")

    items = (
        list(cart.items.select_related("variant__product", "variant__size"))
        if cart
        else []
    )

    if not items:
        messages.error(request, "Tu bolsa está vacía.")
        return redirect("cart:detail")

    mp_configured = mercadopago.is_configured()
    context = {
        "cart": cart,
        "items": items,
        "shipping_options": shipping_options(),
        "mp_configured": mp_configured,
        "form": {},
    }

    if request.method != "POST":
        return render(request, "cart/checkout.html", context)

    if getattr(request, "limited", False):
        context["error"] = (
            "Demasiados intentos de compra. Espera un minuto y vuelve a probar."
        )
        return render(request, "cart/checkout.html", context, status=429)

    data = {
        "customer_name": (request.POST.get("customer_name") or "").strip(),
        "customer_email": (request.POST.get("customer_email") or "").strip(),
        "customer_phone": (request.POST.get("customer_phone") or "").strip(),
        "shipping_method": (request.POST.get("shipping_method") or "PICKUP").strip(),
        "shipping_address": (request.POST.get("shipping_address") or "").strip(),
        "shipping_city": (request.POST.get("shipping_city") or "").strip(),
        "shipping_region": (request.POST.get("shipping_region") or "").strip(),
        "payment_method": (request.POST.get("payment_method") or "WHATSAPP").strip(),
        "notes": (request.POST.get("notes") or "").strip(),
    }
    context["form"] = data

    errors = []

    if not (
        data["customer_name"] and data["customer_email"] and data["customer_phone"]
    ):
        errors.append("Completa tu nombre, email y teléfono.")
    else:
        try:
            validate_email(data["customer_email"])
        except ValidationError:
            errors.append("El email ingresado no es válido.")

    if not is_valid_shipping(data["shipping_method"]):
        errors.append("Elige un método de entrega válido.")

    if data["shipping_method"] in ("SANTIAGO", "REGION") and not (
        data["shipping_address"] and data["shipping_city"] and data["shipping_region"]
    ):
        errors.append("Completa dirección, comuna y región para el envío.")

    if data["shipping_method"] == "PICKUP":
        data["shipping_address"] = ""
        data["shipping_city"] = ""
        data["shipping_region"] = ""

    payment_method = data["payment_method"]
    if payment_method not in ("WHATSAPP", "MERCADOPAGO"):
        errors.append("Elige un medio de pago válido.")
    elif payment_method == "MERCADOPAGO" and not mp_configured:
        payment_method = "WHATSAPP"
        messages.info(
            request,
            "Mercado Pago todavía no está configurado: coordinamos por WhatsApp.",
        )

    if errors:
        context["error"] = " ".join(errors)
        return render(request, "cart/checkout.html", context)

    shipping_cost = shipping_cost_for(data["shipping_method"])

    try:
        order = _create_order(cart, items, data, shipping_cost, payment_method)
    except StockError as exc:
        context["error"] = str(exc)
        return render(request, "cart/checkout.html", context)

    request.session.pop(CART_SESSION_KEY, None)

    if payment_method == "MERCADOPAGO":
        try:
            preference = mercadopago.create_preference(order)
        except mercadopago.MercadoPagoError:
            logger.exception("No se pudo crear la preferencia de Mercado Pago")
            messages.warning(
                request,
                "No pudimos iniciar el pago online. Coordinemos por WhatsApp.",
            )
        else:
            order.payment_reference = str(preference.get("id", ""))
            order.save(update_fields=["payment_reference", "updated_at"])
            return redirect(preference["init_point"])

    return redirect(whatsapp_url(order))


def payment_result(request):
    order = None
    order_id = request.GET.get("order") or request.GET.get("external_reference")

    if order_id:
        try:
            order = Order.objects.filter(pk=order_id).first()
        except (ValidationError, ValueError):
            order = None

    status = request.GET.get("status")
    if not status:
        status = order.payment_status.lower() if order else ""

    return render(
        request,
        "cart/result.html",
        {"order": order, "status": status.lower()},
    )


@csrf_exempt
@require_POST
def mercadopago_webhook(request):
    if not mercadopago.is_configured():
        return HttpResponse(status=200)

    if not mercadopago.verify_signature(request):
        return HttpResponseForbidden("Firma inválida.")

    payment_id, topic = mercadopago.extract_payment_id(request)
    if topic != "payment" or not payment_id:
        return HttpResponse(status=200)

    try:
        payment = mercadopago.get_payment(payment_id)
    except mercadopago.MercadoPagoError:
        # 502 para que Mercado Pago reintente la notificación.
        return HttpResponse(status=502)

    order_id = payment.get("external_reference")
    if not order_id:
        return HttpResponse(status=200)

    order = Order.objects.filter(pk=order_id).first()
    if order is None:
        return HttpResponse(status=200)

    status_map = {
        "approved": "PAID",
        "pending": "PENDING",
        "in_process": "PENDING",
        "authorized": "PENDING",
        "rejected": "FAILED",
        "cancelled": "FAILED",
        "refunded": "REFUNDED",
        "charged_back": "REFUNDED",
    }
    new_status = status_map.get(payment.get("status"), order.payment_status)

    if new_status != order.payment_status or not order.payment_reference:
        order.payment_status = new_status
        order.payment_reference = str(payment_id)
        order.save(update_fields=["payment_status", "payment_reference", "updated_at"])

    return HttpResponse(status=200)
