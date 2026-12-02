import uuid
from decimal import Decimal

from django.db import models

from catalog.models import Product


class Order(models.Model):
    STATUS_CHOICES = [
        ("RECEIVED", "Pedido Recibido"),
        ("PREPARING", "En Preparación"),
        ("DISPATCHED", "Despachado"),
        ("DELIVERED", "Entregado"),
    ]

    SHIPPING_CHOICES = [
        ("PICKUP", "Retiro en tienda"),
        ("SANTIAGO", "Delivery Santiago"),
        ("REGION", "Envío a regiones"),
    ]

    PAYMENT_METHOD_CHOICES = [
        ("WHATSAPP", "Coordinar por WhatsApp"),
        ("MERCADOPAGO", "Mercado Pago"),
    ]

    PAYMENT_STATUS_CHOICES = [
        ("PENDING", "Pendiente"),
        ("PAID", "Pagado"),
        ("FAILED", "Rechazado"),
        ("REFUNDED", "Reembolsado"),
    ]

    CHANNEL_CHOICES = [
        ("WEB", "Sitio web"),
        ("MERCADOLIBRE", "Mercado Libre"),
        ("OTHER", "Otro"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer_name = models.CharField(max_length=150)
    customer_email = models.EmailField()
    customer_phone = models.CharField(max_length=20)

    # Encrypted fields could be used here via third-party packages if
    # DB-level encryption is required, e.g. django-cryptography for strict
    # Chilean Data Protection Law.

    # Entrega
    shipping_method = models.CharField(
        max_length=20, choices=SHIPPING_CHOICES, default="PICKUP"
    )
    shipping_address = models.CharField(max_length=200, blank=True)
    shipping_city = models.CharField("comuna", max_length=100, blank=True)
    shipping_region = models.CharField("región", max_length=100, blank=True)
    shipping_cost = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )

    # Pago
    payment_method = models.CharField(
        max_length=20, choices=PAYMENT_METHOD_CHOICES, default="WHATSAPP"
    )
    payment_status = models.CharField(
        max_length=20, choices=PAYMENT_STATUS_CHOICES, default="PENDING"
    )
    payment_reference = models.CharField(max_length=100, blank=True)

    # Canal de venta (web, Mercado Libre, etc.). `external_id` guarda el id del
    # pedido en el canal externo para reconciliar sin duplicados.
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, default="WEB")
    external_id = models.CharField(max_length=100, blank=True, null=True, unique=True)

    notes = models.TextField(blank=True)

    tracking_code = models.CharField(max_length=50, unique=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="RECEIVED")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Order {self.tracking_code} - {self.customer_name}"

    def save(self, *args, **kwargs):
        if not self.tracking_code:
            self.tracking_code = str(uuid.uuid4()).split("-")[0].upper()
        super().save(*args, **kwargs)

    @property
    def items_total(self):
        """Suma de las líneas, sin envío."""
        return sum((item.subtotal for item in self.items.all()), Decimal("0.00"))

    @property
    def total(self):
        """Total del pedido = líneas + envío.

        Se calcula en memoria para no guardar un saldo que podría
        desincronizarse si se edita una línea. Con `prefetch_related("items")`
        no genera consultas N+1.
        """
        return self.items_total + self.shipping_cost


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name="items", on_delete=models.CASCADE)
    product = models.ForeignKey(
        Product, on_delete=models.PROTECT
    )  # Protect from deletion if ordered
    # Variante exacta que se vendió (talla + color). Es una foto del momento de
    # la compra: si la variante se elimina, el pedido conserva sus textos.
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    size_label = models.CharField(max_length=40, blank=True)
    color_label = models.CharField(max_length=50, blank=True)
    variant_sku = models.CharField(max_length=60, blank=True)
    price = models.DecimalField(
        max_digits=10, decimal_places=2
    )  # Snapshot of the price
    quantity = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.quantity}x {self.product.name}"

    @property
    def variant_label(self):
        """Texto legible de la variante para plantillas y mensajes."""
        parts = [self.size_label, self.color_label]
        return " · ".join(part for part in parts if part)

    @property
    def subtotal(self):
        """Precio de esta línea: precio unitario x cantidad."""
        return self.price * self.quantity
