import uuid
from decimal import Decimal

from django.db import models

from catalog.models import ProductVariant


class Cart(models.Model):
    """Carrito persistido en base de datos.

    Se identifica con un token guardado en la sesión. Estar en la base de
    datos (y no solo en la sesión) permite analizar carritos abandonados más
    adelante.
    """

    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    checked_out_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "carrito"
        verbose_name_plural = "carritos"

    def __str__(self):
        return f"Carrito {self.token}"

    @property
    def count(self):
        """Cantidad total de unidades (para el badge de la navbar)."""
        return sum(item.quantity for item in self.items.all())

    @property
    def subtotal(self):
        return sum((item.subtotal for item in self.items.all()), Decimal("0.00"))

    @property
    def is_empty(self):
        return not self.items.exists()


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, related_name="items", on_delete=models.CASCADE)
    # Se guarda la variante (talla + color), no el producto: es lo que tiene
    # stock propio y lo que hay que descontar al pagar.
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["added_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["cart", "variant"], name="unique_cart_variant"
            )
        ]

    def __str__(self):
        return f"{self.quantity}x {self.variant}"

    @property
    def product(self):
        return self.variant.product

    @property
    def subtotal(self):
        return self.variant.product.price * self.quantity
