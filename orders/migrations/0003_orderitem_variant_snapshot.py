from django.db import migrations, models


def fill_variant_snapshot(apps, schema_editor):
    """Copia talla, color y SKU de la variante principal a los pedidos viejos."""
    OrderItem = apps.get_model("orders", "OrderItem")
    ProductVariant = apps.get_model("catalog", "ProductVariant")

    for item in OrderItem.objects.select_related("product"):
        variant = (
            ProductVariant.objects.filter(product_id=item.product_id)
            .select_related("size")
            .order_by("size__position", "size__id", "id")
            .first()
        )
        if variant is None:
            continue
        item.variant_id = variant.id
        item.size_label = variant.size.label
        item.color_label = variant.color
        item.variant_sku = variant.sku or ""
        item.save(
            update_fields=["variant", "size_label", "color_label", "variant_sku"]
        )


class Migration(migrations.Migration):
    dependencies = [
        ("orders", "0002_order_channel_order_external_id_order_notes_and_more"),
        ("catalog", "0003_variants_and_fulfillment"),
    ]

    operations = [
        migrations.AddField(
            model_name="orderitem",
            name="variant",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=models.deletion.SET_NULL,
                to="catalog.productvariant",
            ),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="size_label",
            field=models.CharField(blank=True, max_length=40),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="color_label",
            field=models.CharField(blank=True, max_length=50),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="variant_sku",
            field=models.CharField(blank=True, max_length=60),
        ),
        migrations.RunPython(fill_variant_snapshot, migrations.RunPython.noop),
    ]
