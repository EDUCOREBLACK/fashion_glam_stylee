from django.db import migrations, models


def move_items_to_default_variant(apps, schema_editor):
    """Reapunta los carritos existentes a la variante principal del producto."""
    CartItem = apps.get_model("cart", "CartItem")
    ProductVariant = apps.get_model("catalog", "ProductVariant")

    for item in CartItem.objects.select_related("product"):
        variant = (
            ProductVariant.objects.filter(product_id=item.product_id)
            .order_by("size__position", "size__id", "id")
            .first()
        )
        if variant is None:
            item.delete()
            continue
        item.variant_id = variant.id
        item.save(update_fields=["variant"])


class Migration(migrations.Migration):
    dependencies = [
        ("cart", "0001_initial"),
        ("catalog", "0003_variants_and_fulfillment"),
    ]

    operations = [
        # 1) La columna nueva entra en null para poder rellenarla.
        migrations.AddField(
            model_name="cartitem",
            name="variant",
            field=models.ForeignKey(
                null=True,
                on_delete=models.deletion.CASCADE,
                to="catalog.productvariant",
            ),
        ),
        migrations.RunPython(move_items_to_default_variant, migrations.RunPython.noop),
        # 2) Ya con datos, se vuelve obligatoria.
        migrations.AlterField(
            model_name="cartitem",
            name="variant",
            field=models.ForeignKey(
                on_delete=models.deletion.CASCADE, to="catalog.productvariant"
            ),
        ),
        # 3) La unicidad pasa de (cart, product) a (cart, variant).
        migrations.RemoveConstraint(
            model_name="cartitem",
            name="unique_cart_product",
        ),
        migrations.RemoveField(
            model_name="cartitem",
            name="product",
        ),
        migrations.AddConstraint(
            model_name="cartitem",
            constraint=models.UniqueConstraint(
                fields=("cart", "variant"), name="unique_cart_variant"
            ),
        ),
    ]
