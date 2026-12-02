from django.db import migrations, models


DEFAULT_SIZES = [
    ("UNICA", "Única", 0),
    ("XS", "XS", 10),
    ("S", "S", 20),
    ("M", "M", 30),
    ("L", "L", 40),
    ("XL", "XL", 50),
    ("XXL", "XXL", 60),
]


def seed_sizes(apps, schema_editor):
    SizeAttribute = apps.get_model("catalog", "SizeAttribute")
    for code, label, position in DEFAULT_SIZES:
        SizeAttribute.objects.get_or_create(
            code=code, defaults={"label": label, "position": position}
        )


def drop_sizes(apps, schema_editor):
    apps.get_model("catalog", "SizeAttribute").objects.all().delete()


def migrate_stock_to_variants(apps, schema_editor):
    """Convierte el `stock` plano de cada producto en una variante «Única»."""
    Product = apps.get_model("catalog", "Product")
    ProductVariant = apps.get_model("catalog", "ProductVariant")
    SizeAttribute = apps.get_model("catalog", "SizeAttribute")

    default_size_id = (
        SizeAttribute.objects.filter(code="UNICA").values_list("id", flat=True).first()
    )
    if default_size_id is None:
        default_size_id = (
            SizeAttribute.objects.order_by("position", "id")
            .values_list("id", flat=True)
            .first()
        )

    for product in Product.objects.all():
        if ProductVariant.objects.filter(product=product).exists():
            continue
        if default_size_id is None:
            continue
        ProductVariant.objects.create(
            product=product,
            size_id=default_size_id,
            color=product.color or "",
            stock=product.stock or 0,
        )


def restore_flat_stock(apps, schema_editor):
    """Reversa: vuelca el stock de la primera variante al campo plano."""
    Product = apps.get_model("catalog", "Product")
    ProductVariant = apps.get_model("catalog", "ProductVariant")

    for product in Product.objects.all():
        variant = ProductVariant.objects.filter(product=product).order_by("id").first()
        if variant is not None:
            product.stock = variant.stock
            product.save(update_fields=["stock"])


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0002_product_image"),
    ]

    operations = [
        # 1) Tabla de tallas + datos base.
        migrations.CreateModel(
            name="SizeAttribute",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("code", models.CharField(max_length=20, unique=True)),
                ("label", models.CharField(max_length=40)),
                ("position", models.PositiveIntegerField(default=0)),
            ],
            options={
                "verbose_name": "talla",
                "verbose_name_plural": "tallas",
                "ordering": ["position", "id"],
            },
        ),
        migrations.RunPython(seed_sizes, drop_sizes),
        # 2) Atributos nuevos del producto (con valores por defecto razonables).
        migrations.AddField(
            model_name="product",
            name="sku",
            field=models.CharField(
                blank=True, max_length=40, null=True, unique=True
            ),
        ),
        migrations.AddField(
            model_name="product",
            name="color",
            field=models.CharField(blank=True, max_length=50),
        ),
        migrations.AddField(
            model_name="product",
            name="material",
            field=models.CharField(blank=True, max_length=120),
        ),
        migrations.AddField(
            model_name="product",
            name="size_attribute",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=models.deletion.SET_NULL,
                related_name="products",
                to="catalog.sizeattribute",
                verbose_name="talla",
            ),
        ),
        migrations.AddField(
            model_name="product",
            name="weight_grams",
            field=models.PositiveIntegerField(default=500, verbose_name="peso (gramos)"),
        ),
        migrations.AddField(
            model_name="product",
            name="length_cm",
            field=models.DecimalField(
                decimal_places=2, default=25.0, max_digits=6, verbose_name="largo (cm)"
            ),
        ),
        migrations.AddField(
            model_name="product",
            name="width_cm",
            field=models.DecimalField(
                decimal_places=2, default=20.0, max_digits=6, verbose_name="ancho (cm)"
            ),
        ),
        migrations.AddField(
            model_name="product",
            name="height_cm",
            field=models.DecimalField(
                decimal_places=2, default=5.0, max_digits=6, verbose_name="alto (cm)"
            ),
        ),
        # 3) Variantes y traslado del stock existente.
        migrations.CreateModel(
            name="ProductVariant",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("color", models.CharField(blank=True, max_length=50)),
                (
                    "sku",
                    models.CharField(
                        blank=True, max_length=60, null=True, unique=True
                    ),
                ),
                ("stock", models.PositiveIntegerField(default=0)),
                ("is_active", models.BooleanField(default=True)),
                (
                    "product",
                    models.ForeignKey(
                        on_delete=models.deletion.CASCADE,
                        related_name="variants",
                        to="catalog.product",
                    ),
                ),
                (
                    "size",
                    models.ForeignKey(
                        on_delete=models.deletion.PROTECT,
                        related_name="variants",
                        to="catalog.sizeattribute",
                    ),
                ),
            ],
            options={
                "verbose_name": "variante",
                "verbose_name_plural": "variantes",
                "ordering": ["product", "size__position", "size__id", "color", "id"],
            },
        ),
        migrations.AddConstraint(
            model_name="productvariant",
            constraint=models.UniqueConstraint(
                fields=("product", "size", "color"), name="unique_product_size_color"
            ),
        ),
        migrations.RunPython(migrate_stock_to_variants, restore_flat_stock),
        # 4) El stock plano deja de ser la fuente de verdad.
        migrations.RemoveField(
            model_name="product",
            name="stock",
        ),
        # 5) Orden por defecto del catálogo.
        migrations.AlterModelOptions(
            name="product",
            options={"ordering": ["-created_at"]},
        ),
    ]
