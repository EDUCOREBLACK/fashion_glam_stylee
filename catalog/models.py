from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Sum

from .validators import validate_sku


class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)

    class Meta:
        verbose_name = "categoría"
        verbose_name_plural = "categorías"

    def __str__(self):
        return self.name


def _default_size_attribute():
    """Id de la talla por defecto, si ya existe en la base de datos.

    Se usa solo al crear productos desde el admin de Django (el panel y la
    migración siempre la entregan explícitamente).
    """
    return (
        SizeAttribute.objects.order_by("position", "id")
        .values_list("id", flat=True)
        .first()
    )


class SizeAttribute(models.Model):
    """Talla o medida disponible en la tienda (S, M, L, 32, Único, ...).

    Es una tabla y no una lista fija porque en ropa las tallas cambian según el
    tipo de prenda (letras para poleras, números para calzado y sostenes).
    """

    code = models.CharField(max_length=20, unique=True)
    label = models.CharField(max_length=40)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]
        verbose_name = "talla"
        verbose_name_plural = "tallas"

    def __str__(self):
        return self.label


class Product(models.Model):
    GENDER_CHOICES = [("M", "Men"), ("W", "Women"), ("U", "Unisex")]

    category = models.ForeignKey(
        Category, related_name="products", on_delete=models.CASCADE
    )
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    # SKU del producto terminado, el que se publica en Mercado Libre y se
    # declara al courier o bodega externa.
    sku = models.CharField(
        max_length=40,
        unique=True,
        blank=True,
        null=True,
        validators=[validate_sku],
        help_text=(
            "Código único para el catálogo, Mercado Libre y la bodega. "
            "Si se deja vacío se genera solo."
        ),
    )
    brand = models.CharField(max_length=100, default="Generic")
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    image = models.ImageField(upload_to="products/", blank=True, null=True)
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES, default="U")
    is_active = models.BooleanField(default=True)

    # Atributos que exige Mercado Libre para publicar ropa.
    color = models.CharField(max_length=50, blank=True)
    material = models.CharField(max_length=120, blank=True)
    size_attribute = models.ForeignKey(
        SizeAttribute,
        null=True,
        blank=True,
        default=_default_size_attribute,
        on_delete=models.SET_NULL,
        related_name="products",
        verbose_name="talla",
    )

    # Peso y medidas de la unidad: sin ellos no se puede cotizar ni generar
    # etiquetas en Mercado Envíos o en un operador logístico.
    weight_grams = models.PositiveIntegerField(
        "peso (gramos)",
        default=500,
        validators=[MinValueValidator(1)],
        help_text="Peso del paquete de una unidad, en gramos.",
    )
    length_cm = models.DecimalField(
        "largo (cm)",
        max_digits=6,
        decimal_places=2,
        default=Decimal("25.00"),
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Largo del paquete con la prenda doblada.",
    )
    width_cm = models.DecimalField(
        "ancho (cm)",
        max_digits=6,
        decimal_places=2,
        default=Decimal("20.00"),
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Ancho del paquete con la prenda doblada.",
    )
    height_cm = models.DecimalField(
        "alto (cm)",
        max_digits=6,
        decimal_places=2,
        default=Decimal("5.00"),
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Alto del paquete con la prenda doblada.",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.brand})"

    @property
    def stock(self):
        """Stock real: suma de las variantes.

        Se calcula para que nunca se desincronice con el inventario por talla.
        """
        return self.variants.aggregate(total=Sum("stock"))["total"] or 0

    @property
    def has_variants(self):
        return self.variants.exists()

    @property
    def weight_kg(self):
        return Decimal(self.weight_grams) / Decimal(1000)

    def sync_stock_to_variants(self, quantity=None):
        """Deja el stock total en `quantity`, repartido en la talla principal.

        Se usa para pedidos de una sola línea (compatibilidad hacia atrás) o
        cuando se carga stock sin detallar tallas.
        """
        variant = self.default_variant
        variant.stock = max(int(quantity if quantity is not None else 0), 0)
        variant.save(update_fields=["stock"])

    @property
    def default_variant(self):
        """Variante usada cuando el pedido no elige talla explícitamente."""
        return self.variants.order_by("size__position", "size__id", "id").first()


class ProductVariant(models.Model):
    """Combinación talla + color de un producto, con su propio stock."""

    product = models.ForeignKey(
        Product, related_name="variants", on_delete=models.CASCADE
    )
    size = models.ForeignKey(
        SizeAttribute, on_delete=models.PROTECT, related_name="variants"
    )
    color = models.CharField(max_length=50, blank=True)
    # SKU propio de la variante: es el código que viaja con el envío.
    sku = models.CharField(
        max_length=60,
        unique=True,
        blank=True,
        null=True,
        validators=[validate_sku],
    )
    stock = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["product", "size__position", "size__id", "color", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["product", "size", "color"], name="unique_product_size_color"
            )
        ]
        verbose_name = "variante"
        verbose_name_plural = "variantes"

    def __str__(self):
        parts = [self.product.name, self.size.label]
        if self.color:
            parts.append(self.color)
        return " · ".join(parts)
