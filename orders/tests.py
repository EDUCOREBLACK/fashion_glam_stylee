import urllib.parse

from django.conf import settings
from django.test import TestCase

from catalog.models import Category, Product, ProductVariant, SizeAttribute

from .models import Order
from .whatsapp import build_order_message, format_clp, whatsapp_url

# El checkout de un solo producto fue reemplazado por el carrito multi-producto
# (app `cart`). Aquí quedan las pruebas del pedido y del mensaje de WhatsApp.


class OrderMessageTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Hombre", slug="hombre")
        self.product = Product.objects.create(
            name="Test Shirt",
            slug="test-shirt",
            category=self.category,
            sku="FGS-TEST-SHIRT",
            price=100.00,
            is_active=True,
        )
        self.size = SizeAttribute.objects.get_or_create(
            code="M", defaults={"label": "M", "position": 30}
        )[0]
        self.variant = ProductVariant.objects.create(
            product=self.product, size=self.size, sku="FGS-TEST-SHIRT-M", stock=10
        )

    def _order_with_item(self):
        from .models import OrderItem

        order = Order.objects.create(
            customer_name="Rene Villegas",
            customer_email="rene@test.com",
            customer_phone="+56987654321",
            shipping_method="PICKUP",
        )
        OrderItem.objects.create(
            order=order,
            product=self.product,
            variant=self.variant,
            size_label="M",
            variant_sku="FGS-TEST-SHIRT-M",
            price=self.product.price,
            quantity=2,
        )
        return order

    def test_message_includes_item_size_and_tracking_code(self):
        order = self._order_with_item()

        message = build_order_message(order)

        self.assertIn("2x Test Shirt (M)", message)
        self.assertIn(order.tracking_code, message)
        self.assertIn("Total: $200", message)

    def test_whatsapp_url_targets_store_number(self):
        order = self._order_with_item()

        url = whatsapp_url(order)

        self.assertTrue(
            url.startswith(f"https://wa.me/{settings.WHATSAPP_NUMBER}?text=")
        )
        self.assertIn(urllib.parse.quote(order.tracking_code), url)

    def test_total_adds_shipping_to_items(self):
        order = self._order_with_item()
        order.shipping_cost = 3500
        order.save(update_fields=["shipping_cost"])

        self.assertEqual(order.items_total, 200)
        self.assertEqual(order.total, 3700)

    def test_format_clp(self):
        self.assertEqual(format_clp(3500), "$3.500")
