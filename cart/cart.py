"""Operaciones sobre el carrito (sin vistas)."""

from django.utils import timezone

from .models import Cart, CartItem

CART_SESSION_KEY = "cart_token"
MAX_QUANTITY = 99


def get_cart(request, create=False):
    """Devuelve el carrito activo de la sesión (o None)."""
    token = request.session.get(CART_SESSION_KEY)
    cart = None

    if token:
        cart = Cart.objects.filter(token=token, checked_out_at__isnull=True).first()

    if cart is None and create:
        cart = Cart.objects.create()
        request.session[CART_SESSION_KEY] = str(cart.token)

    return cart


def resolve_variant(product, variant_id=None):
    """Devuelve la variante pedida o la primera con stock.

    Las tallas agotadas o inactivas no se venden: si la variante pedida no
    tiene stock se cae a la primera disponible. Si no hay ninguna con stock,
    devuelve la pedida (para poder informar que está agotada) o None.
    """
    variants = product.variants.filter(is_active=True).select_related("size")
    available = variants.filter(stock__gt=0).order_by(
        "size__position", "size__id", "id"
    )

    if variant_id:
        requested = variants.filter(pk=variant_id).first()
        if requested is not None and requested.stock > 0:
            return requested
        fallback = available.first()
        if requested is not None:
            return fallback or requested
        return fallback

    return (
        available.first()
        or variants.order_by("size__position", "size__id", "id").first()
    )


def add_product(cart, product, quantity=1, variant=None):
    """Agrega unidades de una variante sin superar su stock."""
    if variant is None:
        variant = resolve_variant(product)
    if variant is None:
        return None

    try:
        quantity = int(quantity)
    except (TypeError, ValueError):
        quantity = 1
    quantity = max(1, min(quantity, MAX_QUANTITY))

    item, created = CartItem.objects.get_or_create(
        cart=cart,
        variant=variant,
        defaults={"quantity": quantity},
    )
    if not created:
        item.quantity = min(item.quantity + quantity, MAX_QUANTITY)
        item.save(update_fields=["quantity"])

    # Nunca dejar más unidades de las que hay en stock.
    if item.quantity > variant.stock:
        if variant.stock < 1:
            item.delete()
            return None
        item.quantity = variant.stock
        item.save(update_fields=["quantity"])

    return item


def close_cart(cart):
    """Marca el carrito como convertido y lo desvincula de la sesión."""
    cart.checked_out_at = timezone.now()
    cart.save(update_fields=["checked_out_at"])
