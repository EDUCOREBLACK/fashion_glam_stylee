"""Tests del carrito y del checkout multi-producto con tallas."""

from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.models import Category, Product, ProductVariant, SizeAttribute
from orders.models import Order

from .cart import get_cart
from .models import Cart, CartItem


def size(code="M", label=None, position=30):
    size_obj, _ = SizeAttribute.objects.get_or_create(
        code=code, defaults={"label": label or code, "position": position}
    )
    return size_obj


def make_product(
    name="Polera",
    price="10000",
    stock=10,
    sku=None,
    sizes=None,
    color="",
):
    """Crea un producto con una variante por talla y su stock.

    `stock` puede ser un entero (una sola talla) o un diccionario
    ``{"S": 5, "M": 3}``.
    """
    category, _ = Category.objects.get_or_create(name="Mujer", slug="mujer")
    slug = name.lower().replace(" ", "-")
    product = Product.objects.create(
        category=category,
        name=name,
        slug=slug,
        sku=sku,
        brand="Calvin Klein",
        description="Descripción de prueba",
        price=Decimal(price),
        color=color,
    )

    if isinstance(stock, dict):
        for code, quantity in stock.items():
            ProductVariant.objects.create(
                product=product,
                size=size(code, position={"S": 20, "M": 30, "L": 40}.get(code, 30)),
                color=color,
                stock=quantity,
            )
    else:
        ProductVariant.objects.create(
            product=product, size=size("UNICA", position=0), color=color, stock=stock
        )

    return product


class CartModelTests(TestCase):
    def setUp(self):
        self.product = make_product()

    def test_add_product_creates_item(self):
        response = self.client.post(
            reverse("cart:add", args=[self.product.slug]),
            {"quantity": 2},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        cart = Cart.objects.last()
        self.assertEqual(cart.items.count(), 1)
        self.assertEqual(cart.items.first().quantity, 2)
        self.assertEqual(cart.items.first().variant.product, self.product)

    def test_add_is_clamped_to_stock(self):
        product = make_product(name="Blusa", stock=2)

        self.client.post(reverse("cart:add", args=[product.slug]), {"quantity": 5})

        self.assertEqual(CartItem.objects.get().quantity, 2)

    def test_adding_more_than_stock_never_exceeds(self):
        product = make_product(name="Falda", stock=3)
        self.client.post(reverse("cart:add", args=[product.slug]), {"quantity": 2})
        self.client.post(reverse("cart:add", args=[product.slug]), {"quantity": 2})

        self.assertEqual(CartItem.objects.get().quantity, 3)

    def test_sold_out_product_is_not_added(self):
        product = make_product(name="Vestido", stock=0)

        response = self.client.post(
            reverse("cart:add", args=[product.slug]), {"quantity": 1}, follow=True
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(CartItem.objects.count(), 0)

    def test_each_size_is_a_separate_line(self):
        product = make_product(name="Camisa", stock={"S": 2, "M": 4})
        sizes = {variant.size.code: variant.pk for variant in product.variants.all()}

        self.client.post(
            reverse("cart:add", args=[product.slug]),
            {"quantity": 1, "variant": sizes["S"]},
        )
        self.client.post(
            reverse("cart:add", args=[product.slug]),
            {"quantity": 2, "variant": sizes["M"]},
        )

        self.assertEqual(CartItem.objects.count(), 2)
        by_size = {
            item.variant.size.code: item.quantity for item in CartItem.objects.all()
        }
        self.assertEqual(by_size, {"S": 1, "M": 2})

    def test_requesting_sold_out_size_offers_available_one(self):
        product = make_product(name="Vestido", stock={"S": 0, "M": 5})
        sizes = {variant.size.code: variant.pk for variant in product.variants.all()}

        response = self.client.post(
            reverse("cart:add", args=[product.slug]),
            {"quantity": 1, "variant": sizes["S"]},
            follow=True,
        )

        self.assertContains(response, "está agotada")
        self.assertEqual(CartItem.objects.get().variant.size.code, "M")
        self.assertEqual(CartItem.objects.get().quantity, 1)

    def test_cart_never_exposes_other_sessions_items(self):
        product = make_product(name="Chaqueta", stock=5)
        self.client.post(reverse("cart:add", args=[product.slug]), {"quantity": 1})
        first_item_id = CartItem.objects.get().pk

        other = self.client_class()
        other.post(reverse("cart:add", args=[product.slug]), {"quantity": 1})
        other_item_id = CartItem.objects.exclude(pk=first_item_id).get().pk

        other.post(reverse("cart:update", args=[first_item_id]), {"quantity": 9})
        self.assertEqual(CartItem.objects.get(pk=first_item_id).quantity, 1)

        other.post(reverse("cart:remove", args=[first_item_id]))
        self.assertTrue(CartItem.objects.filter(pk=first_item_id).exists())
        self.assertTrue(CartItem.objects.filter(pk=other_item_id).exists())

    def test_update_to_zero_removes_item(self):
        product = make_product(name="Jeans", stock=4)
        self.client.post(reverse("cart:add", args=[product.slug]), {"quantity": 2})

        self.client.post(
            reverse("cart:update", args=[CartItem.objects.get().pk]), {"quantity": 0}
        )

        self.assertEqual(CartItem.objects.count(), 0)

    def test_update_can_change_size(self):
        product = make_product(name="Poleron", stock={"S": 3, "L": 6})
        sizes = {variant.size.code: variant.pk for variant in product.variants.all()}

        self.client.post(
            reverse("cart:add", args=[product.slug]),
            {"quantity": 1, "variant": sizes["S"]},
        )
        item = CartItem.objects.get()

        self.client.post(
            reverse("cart:update", args=[item.pk]),
            {"quantity": 1, "variant": sizes["L"]},
        )

        item.refresh_from_db()
        self.assertEqual(item.variant.size.code, "L")

    def test_counts_and_subtotal(self):
        product = make_product(name="Camisa", price="15000", stock=5)
        self.client.post(reverse("cart:add", args=[product.slug]), {"quantity": 2})

        request = self.client.get(reverse("cart:detail")).wsgi_request
        cart = get_cart(request)
        self.assertEqual(cart.count, 2)
        self.assertEqual(cart.subtotal, Decimal("30000.00"))


@override_settings(RATELIMIT_ENABLE=False)
class CheckoutTests(TestCase):
    def setUp(self):
        self.polera = make_product(name="Polera", price="10000", stock=5)
        self.pantalon = make_product(name="Pantalon", price="20000", stock=3)

    def _fill_cart(self):
        self.client.post(reverse("cart:add", args=[self.polera.slug]), {"quantity": 2})
        self.client.post(
            reverse("cart:add", args=[self.pantalon.slug]), {"quantity": 1}
        )

    def _payload(self, **overrides):
        data = {
            "customer_name": "Rene Villegas",
            "customer_email": "rene@example.com",
            "customer_phone": "+56911111111",
            "shipping_method": "SANTIAGO",
            "shipping_address": "Av. Siempre Viva 123",
            "shipping_city": "Providencia",
            "shipping_region": "Metropolitana",
            "payment_method": "WHATSAPP",
        }
        data.update(overrides)
        return data

    def test_checkout_creates_order_with_items_and_stock_discount(self):
        self._fill_cart()

        response = self.client.post(reverse("cart:checkout"), self._payload())

        self.assertEqual(response.status_code, 302)
        self.assertIn("wa.me", response["Location"])

        order = Order.objects.get()
        self.assertEqual(order.items.count(), 2)
        self.assertEqual(order.items_total, Decimal("40000.00"))
        self.assertEqual(order.shipping_cost, Decimal("3500.00"))
        self.assertEqual(order.total, Decimal("43500.00"))
        self.assertEqual(order.payment_method, "WHATSAPP")
        self.assertEqual(order.channel, "WEB")
        self.assertEqual(order.items.first().size_label, "Única")

        self.polera.refresh_from_db()
        self.pantalon.refresh_from_db()
        self.assertEqual(self.polera.stock, 3)
        self.assertEqual(self.pantalon.stock, 2)

    def test_order_line_keeps_size_and_sku_snapshot(self):
        product = make_product(name="Bufanda", stock={"S": 2}, sku="FGS-BUFANDA")
        for variant in product.variants.all():
            variant.sku = "FGS-BUFANDA-S"
            variant.save(update_fields=["sku"])

        self.client.post(reverse("cart:add", args=[product.slug]), {"quantity": 1})
        self.client.post(reverse("cart:checkout"), self._payload())

        item = Order.objects.get().items.get()
        self.assertEqual(item.size_label, "S")
        self.assertEqual(item.variant_sku, "FGS-BUFANDA-S")
        self.assertEqual(item.variant_label, "S")

    def test_checkout_closes_cart_and_clears_session(self):
        self._fill_cart()
        self.client.post(reverse("cart:checkout"), self._payload())

        cart = Cart.objects.get()
        self.assertIsNotNone(cart.checked_out_at)
        self.assertEqual(self.client.get(reverse("cart:detail")).status_code, 200)
        self.assertEqual(CartItem.objects.count(), 2)

    def test_empty_cart_redirects(self):
        response = self.client.get(reverse("cart:checkout"))

        self.assertRedirects(response, reverse("cart:detail"))
        self.assertFalse(Order.objects.exists())

    def test_insufficient_stock_blocks_order(self):
        self._fill_cart()
        variant = self.polera.variants.get()
        variant.stock = 1
        variant.save(update_fields=["stock"])

        response = self.client.post(reverse("cart:checkout"), self._payload())

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("cart:detail"), response["Location"])
        self.assertFalse(Order.objects.exists())
        variant.refresh_from_db()
        self.assertEqual(variant.stock, 1)

    def test_stock_is_revalidated_when_stock_drops_to_zero(self):
        self._fill_cart()
        variant = self.polera.variants.get()
        variant.stock = 0
        variant.save(update_fields=["stock"])

        response = self.client.post(reverse("cart:checkout"), self._payload())

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("cart:detail"), response["Location"])
        self.assertFalse(Order.objects.exists())

    def test_shipping_address_is_required_for_delivery(self):
        self._fill_cart()

        response = self.client.post(
            reverse("cart:checkout"),
            self._payload(shipping_address="", shipping_city="", shipping_region=""),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Completa dirección, comuna y región")
        self.assertFalse(Order.objects.exists())

    def test_invalid_email_is_rejected(self):
        self._fill_cart()

        response = self.client.post(
            reverse("cart:checkout"), self._payload(customer_email="no-es-email")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "no es válido")
        self.assertFalse(Order.objects.exists())

    def test_pickup_has_no_shipping_cost(self):
        self._fill_cart()

        self.client.post(
            reverse("cart:checkout"),
            self._payload(
                shipping_method="PICKUP",
                shipping_address="",
                shipping_city="",
                shipping_region="",
            ),
        )

        order = Order.objects.get()
        self.assertEqual(order.shipping_cost, Decimal("0.00"))
        self.assertEqual(order.total, Decimal("40000.00"))
        self.assertEqual(order.shipping_address, "")

    def test_shipping_cost_is_not_taken_from_post(self):
        self._fill_cart()

        self.client.post(
            reverse("cart:checkout"),
            self._payload(shipping_cost="0", total="0"),
        )

        self.assertEqual(Order.objects.get().shipping_cost, Decimal("3500.00"))

    @override_settings(MERCADOPAGO_ACCESS_TOKEN="")
    def test_mercadopago_falls_back_to_whatsapp_without_credentials(self):
        self._fill_cart()

        response = self.client.post(
            reverse("cart:checkout"), self._payload(payment_method="MERCADOPAGO")
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("wa.me", response["Location"])
        self.assertEqual(Order.objects.get().payment_method, "WHATSAPP")


@override_settings(RATELIMIT_ENABLE=False, MERCADOPAGO_ACCESS_TOKEN="TEST-TOKEN")
class MercadoPagoCheckoutTests(TestCase):
    def setUp(self):
        self.product = make_product(name="Polera", price="10000", stock=5)

    def _checkout(self):
        self.client.post(reverse("cart:add", args=[self.product.slug]), {"quantity": 1})
        return self.client.post(
            reverse("cart:checkout"),
            {
                "customer_name": "Rene Villegas",
                "customer_email": "rene@example.com",
                "customer_phone": "+56911111111",
                "shipping_method": "PICKUP",
                "payment_method": "MERCADOPAGO",
            },
        )

    @patch("orders.mercadopago.create_preference")
    def test_redirects_to_mercadopago_and_saves_reference(self, mock_create):
        mock_create.return_value = {
            "id": "pref-123",
            "init_point": "https://www.mercadopago.cl/checkout/pref-123",
        }

        response = self._checkout()

        self.assertRedirects(
            response,
            "https://www.mercadopago.cl/checkout/pref-123",
            fetch_redirect_response=False,
        )
        order = Order.objects.get()
        self.assertEqual(order.payment_method, "MERCADOPAGO")
        self.assertEqual(order.payment_reference, "pref-123")

    @patch("orders.mercadopago.create_preference")
    def test_falls_back_to_whatsapp_when_api_fails(self, mock_create):
        from orders.mercadopago import MercadoPagoError

        mock_create.side_effect = MercadoPagoError("caído")

        response = self._checkout()

        self.assertEqual(response.status_code, 302)
        self.assertIn("wa.me", response["Location"])
        self.assertTrue(Order.objects.exists())

    @patch("orders.mercadopago.create_preference")
    def test_preference_includes_shipping_line(self, mock_create):
        mock_create.return_value = {
            "id": "pref-1",
            "init_point": "https://mp.example/x",
        }
        self.client.post(reverse("cart:add", args=[self.product.slug]), {"quantity": 1})
        self.client.post(
            reverse("cart:checkout"),
            {
                "customer_name": "Rene",
                "customer_email": "rene@example.com",
                "customer_phone": "+56911111111",
                "shipping_method": "SANTIAGO",
                "shipping_address": "Calle 1",
                "shipping_city": "Providencia",
                "shipping_region": "RM",
                "payment_method": "MERCADOPAGO",
            },
        )

        subtotal = Order.objects.get().items_total
        self.assertEqual(mock_create.call_count, 1)
        order = mock_create.call_args[0][0]
        self.assertEqual(order.shipping_cost, Decimal("3500.00"))
        self.assertGreater(order.total, subtotal)


@override_settings(MERCADOPAGO_ACCESS_TOKEN="TEST-TOKEN", MERCADOPAGO_WEBHOOK_SECRET="")
class MercadoPagoWebhookTests(TestCase):
    def setUp(self):
        self.product = make_product(name="Polera", price="10000", stock=5)
        self.order = Order.objects.create(
            customer_name="Rene",
            customer_email="rene@example.com",
            customer_phone="+56911111111",
            payment_method="MERCADOPAGO",
            payment_status="PENDING",
        )

    @patch("orders.mercadopago.get_payment")
    def test_approved_payment_marks_order_as_paid(self, mock_get):
        mock_get.return_value = {
            "status": "approved",
            "external_reference": str(self.order.pk),
        }

        response = self.client.post(
            reverse("cart:mp_webhook") + "?type=payment&data.id=999"
        )

        self.assertEqual(response.status_code, 200)
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, "PAID")
        self.assertEqual(self.order.payment_reference, "999")

    @patch("orders.mercadopago.get_payment")
    def test_rejected_payment_marks_order_as_failed(self, mock_get):
        mock_get.return_value = {
            "status": "rejected",
            "external_reference": str(self.order.pk),
        }

        self.client.post(reverse("cart:mp_webhook") + "?type=payment&data.id=999")

        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, "FAILED")

    @patch("orders.mercadopago.get_payment")
    def test_webhook_is_idempotent(self, mock_get):
        mock_get.return_value = {
            "status": "approved",
            "external_reference": str(self.order.pk),
        }

        for _ in range(3):
            self.client.post(reverse("cart:mp_webhook") + "?type=payment&data.id=999")

        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, "PAID")

    def test_unknown_topic_is_ignored(self):
        response = self.client.post(reverse("cart:mp_webhook") + "?type=plan")

        self.assertEqual(response.status_code, 200)

    @override_settings(MERCADOPAGO_WEBHOOK_SECRET="secreto")
    def test_invalid_signature_is_rejected(self):
        response = self.client.post(
            reverse("cart:mp_webhook") + "?type=payment&data.id=999",
            HTTP_X_SIGNATURE="ts=123,v1=firma-invalida",
        )

        self.assertEqual(response.status_code, 403)


@override_settings(RATELIMIT_ENABLE=False)
class PaymentResultTests(TestCase):
    def test_shows_pending_payment(self):
        order = Order.objects.create(
            customer_name="Rene",
            customer_email="rene@example.com",
            customer_phone="+56911111111",
            payment_status="PENDING",
        )

        response = self.client.get(
            reverse("cart:payment_result"), {"order": str(order.pk)}
        )

        self.assertContains(response, "Pago pendiente")

    def test_invalid_order_id_does_not_break(self):
        response = self.client.get(
            reverse("cart:payment_result"), {"order": "no-es-uuid"}
        )

        self.assertEqual(response.status_code, 200)


@override_settings(RATELIMIT_ENABLE=False)
class StorefrontContextTests(TestCase):
    def test_home_shows_cart_count_after_adding(self):
        product = make_product(name="Polera", stock=5)
        self.client.post(reverse("cart:add", args=[product.slug]), {"quantity": 2})

        response = self.client.get(reverse("home"))

        self.assertEqual(response.context["cart_count"], 2)
