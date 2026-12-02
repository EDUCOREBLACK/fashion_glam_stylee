"""Tests del panel de mantenimiento."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.models import Category, Product, ProductVariant, SizeAttribute
from orders.models import Order, OrderItem

User = get_user_model()


class PanelAccessTests(TestCase):
    """El panel debe estar cerrado al público y abierto solo a staff."""

    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create_user(
            username="gerente", password="clave-segura-1", is_staff=True
        )
        cls.regular = User.objects.create_user(
            username="cliente", password="clave-segura-1"
        )

    def test_anonymous_is_redirected_to_login(self):
        response = self.client.get(reverse("panel:dashboard"))
        self.assertRedirects(
            response,
            f"{reverse('panel:login')}?next={reverse('panel:dashboard')}",
        )

    def test_login_page_renders(self):
        response = self.client.get(reverse("panel:login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Panel de mantenimiento")

    def test_manager_can_login_and_see_dashboard(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse("panel:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Resumen de la tienda")

    def test_regular_user_cannot_access_panel(self):
        self.client.force_login(self.regular)
        response = self.client.get(reverse("panel:dashboard"))
        self.assertRedirects(
            response,
            f"{reverse('panel:login')}?next={reverse('panel:dashboard')}",
        )

    def test_regular_user_cannot_create_product(self):
        self.client.force_login(self.regular)
        response = self.client.post(reverse("panel:product_create"), {"name": "X"})
        self.assertRedirects(
            response,
            f"{reverse('panel:login')}?next={reverse('panel:product_create')}",
        )


class PanelProductTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create_user(
            username="gerente", password="clave-segura-1", is_staff=True
        )
        cls.category = Category.objects.create(name="Poleras", slug="poleras")
        cls.size = SizeAttribute.objects.get_or_create(
            code="UNICA", defaults={"label": "Única", "position": 0}
        )[0]
        cls.size_m = SizeAttribute.objects.get_or_create(
            code="M", defaults={"label": "M", "position": 30}
        )[0]
        cls.product = Product.objects.create(
            category=cls.category,
            name="Polera básica",
            slug="polera-basica",
            description="Polera de algodón",
            price=10000,
        )
        ProductVariant.objects.create(product=cls.product, size=cls.size, stock=10)

    def setUp(self):
        self.client.force_login(self.manager)

    def test_product_list_shows_product(self):
        response = self.client.get(reverse("panel:product_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Polera básica")

    def test_product_search_filters(self):
        response = self.client.get(reverse("panel:product_list"), {"q": "no-existe"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No se encontraron productos.")

    def test_product_create(self):
        response = self.client.post(
            reverse("panel:product_create"),
            {
                "category": self.category.pk,
                "name": "Pantalón denim",
                "slug": "pantalon-denim",
                "brand": "Generic",
                "description": "Denim azul",
                "price": "25000",
                "stock": "5",
                "sizes": [self.size_m.pk],
                "size_attribute": self.size_m.pk,
                "gender": "U",
                "is_active": "on",
            },
        )
        self.assertRedirects(response, reverse("panel:product_list"))
        product = Product.objects.get(slug="pantalon-denim")
        self.assertEqual(product.stock, 5)
        self.assertEqual(product.variants.get().size, self.size_m)

    def test_product_update(self):
        response = self.client.post(
            reverse("panel:product_update", args=[self.product.pk]),
            {
                "category": self.category.pk,
                "name": "Polera básica",
                "slug": "polera-basica",
                "brand": "Generic",
                "description": "Polera de algodón",
                "price": "12000",
                "stock": "10",
                "sizes": [self.size.pk],
                "size_attribute": self.size.pk,
                "gender": "U",
                "is_active": "on",
            },
        )
        self.assertRedirects(response, reverse("panel:product_list"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.price, 12000)

    def test_product_with_orders_is_protected(self):
        order = Order.objects.create(
            customer_name="Ana",
            customer_email="ana@example.com",
            customer_phone="+5612345678",
        )
        OrderItem.objects.create(
            order=order, product=self.product, price=10000, quantity=1
        )

        response = self.client.post(
            reverse("panel:product_delete", args=[self.product.pk]), follow=True
        )
        self.assertContains(response, "no puede eliminarse")
        self.assertTrue(Product.objects.filter(pk=self.product.pk).exists())

    def test_product_delete_works_without_orders(self):
        response = self.client.post(
            reverse("panel:product_delete", args=[self.product.pk])
        )
        self.assertRedirects(response, reverse("panel:product_list"))
        self.assertFalse(Product.objects.filter(pk=self.product.pk).exists())


class PanelCategoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create_user(
            username="gerente", password="clave-segura-1", is_staff=True
        )
        cls.category = Category.objects.create(name="Zapatos", slug="zapatos")

    def setUp(self):
        self.client.force_login(self.manager)

    def test_category_delete_warns_about_cascading_products(self):
        Product.objects.create(
            category=self.category,
            name="Zapatilla",
            slug="zapatilla",
            description="Zapatilla deportiva",
            price=30000,
        )
        response = self.client.get(
            reverse("panel:category_delete", args=[self.category.pk])
        )
        self.assertContains(response, "1 producto")

    def test_category_create(self):
        response = self.client.post(
            reverse("panel:category_create"),
            {"name": "Accesorios", "slug": "accesorios"},
        )
        self.assertRedirects(response, reverse("panel:category_list"))
        self.assertTrue(Category.objects.filter(slug="accesorios").exists())


class PanelSizeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create_user(
            username="gerente", password="clave-segura-1", is_staff=True
        )
        cls.size = SizeAttribute.objects.create(code="3XL", label="3XL", position=70)

    def setUp(self):
        self.client.force_login(self.manager)

    def test_size_list_shows_size(self):
        response = self.client.get(reverse("panel:size_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.size.label)

    def test_size_create(self):
        response = self.client.post(
            reverse("panel:size_create"),
            {"code": "4XL", "label": "4XL", "position": "80"},
        )
        self.assertRedirects(response, reverse("panel:size_list"))
        self.assertTrue(SizeAttribute.objects.filter(code="4XL").exists())

    def test_size_in_use_cannot_be_deleted(self):
        category = Category.objects.create(name="Poleras", slug="poleras")
        product = Product.objects.create(
            category=category,
            name="Polera",
            slug="polera",
            description="x",
            price=1000,
        )
        ProductVariant.objects.create(product=product, size=self.size, stock=1)

        response = self.client.post(
            reverse("panel:size_delete", args=[self.size.pk]), follow=True
        )

        self.assertContains(response, "puede eliminarse")
        self.assertTrue(SizeAttribute.objects.filter(pk=self.size.pk).exists())

    def test_free_size_can_be_deleted(self):
        response = self.client.post(reverse("panel:size_delete", args=[self.size.pk]))

        self.assertRedirects(response, reverse("panel:size_list"))
        self.assertFalse(SizeAttribute.objects.filter(pk=self.size.pk).exists())

    def test_variant_stock_parser_creates_variants(self):
        category = Category.objects.create(name="Poleras", slug="poleras")
        size_s = SizeAttribute.objects.get_or_create(
            code="S", defaults={"label": "S", "position": 20}
        )[0]
        size_m = SizeAttribute.objects.get_or_create(
            code="M", defaults={"label": "M", "position": 30}
        )[0]

        response = self.client.post(
            reverse("panel:product_create"),
            {
                "category": category.pk,
                "name": "Camisa",
                "slug": "camisa",
                "brand": "Generic",
                "description": "Camisa",
                "price": "15000",
                "stock": "0",
                "sizes": [size_s.pk, size_m.pk],
                "size_attribute": size_m.pk,
                "variant_stocks": "S=4, M=6",
                "gender": "U",
                "is_active": "on",
            },
        )

        self.assertRedirects(response, reverse("panel:product_list"))
        product = Product.objects.get(slug="camisa")
        stocks = {v.size.code: v.stock for v in product.variants.all()}
        self.assertEqual(stocks, {"S": 4, "M": 6})
        self.assertEqual(product.stock, 10)

    def test_invalid_variant_stock_format_is_rejected(self):
        category = Category.objects.create(name="Poleras", slug="poleras")

        response = self.client.post(
            reverse("panel:product_create"),
            {
                "category": category.pk,
                "name": "Camisa",
                "slug": "camisa",
                "brand": "Generic",
                "description": "Camisa",
                "price": "15000",
                "variant_stocks": "M=ocho",
                "gender": "U",
                "is_active": "on",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "no es un número entero")
        self.assertFalse(Product.objects.filter(slug="camisa").exists())


class PanelOrderTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create_user(
            username="gerente", password="clave-segura-1", is_staff=True
        )
        cls.category = Category.objects.create(name="Poleras", slug="poleras")
        cls.product = Product.objects.create(
            category=cls.category,
            name="Polera básica",
            slug="polera-basica",
            description="Polera de algodón",
            price=10000,
        )
        cls.variant = ProductVariant.objects.create(
            product=cls.product,
            size=SizeAttribute.objects.get_or_create(
                code="M", defaults={"label": "M", "position": 30}
            )[0],
            stock=5,
        )
        cls.order = Order.objects.create(
            customer_name="Ana",
            customer_email="ana@example.com",
            customer_phone="+5612345678",
        )
        OrderItem.objects.create(
            order=cls.order,
            product=cls.product,
            variant=cls.variant,
            size_label="M",
            price=10000,
            quantity=2,
        )

    def setUp(self):
        self.client.force_login(self.manager)

    def test_order_total_is_computed_from_items(self):
        self.assertEqual(self.order.total, 20000)
        self.assertEqual(self.order.items.first().subtotal, 20000)

    def test_order_list_shows_order_and_total(self):
        response = self.client.get(reverse("panel:order_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.order.tracking_code)
        self.assertContains(response, "20000")

    def test_order_detail_shows_products(self):
        response = self.client.get(reverse("panel:order_detail", args=[self.order.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Polera básica")

    def test_order_status_update(self):
        response = self.client.post(
            reverse("panel:order_detail", args=[self.order.pk]),
            {"status": "DISPATCHED"},
        )
        self.assertRedirects(
            response, reverse("panel:order_detail", args=[self.order.pk])
        )
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "DISPATCHED")


class HealthCheckTests(TestCase):
    def test_healthz_returns_ok(self):
        response = self.client.get(reverse("healthz"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")


class PanelLoginRateLimitTests(TestCase):
    """El login del panel frena la fuerza bruta por IP."""

    def setUp(self):
        cache.clear()
        self.url = reverse("panel:login")
        self.ip = "203.0.113.10"
        self.limit = int(settings.RATELIMIT_LOGIN.split("/")[0])
        self.data = {"username": "nadie", "password": "clave-incorrecta"}

    def _attempts(self, count):
        """Hace `count` intentos fallidos y devuelve la última respuesta.

        Se usa un hasher rápido para que todos los intentos caigan en la misma
        ventana del límite: con PBKDF2 cada intento tarda segundos y el conteo
        podría reiniciarse a mitad de camino.
        """
        last = None
        with override_settings(
            PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"]
        ):
            for _ in range(count):
                last = self.client.post(self.url, self.data, REMOTE_ADDR=self.ip)
        return last

    def test_login_blocks_after_limit(self):
        response = self._attempts(self.limit + 1)

        self.assertEqual(response.status_code, 429)
        self.assertContains(response, "Demasiados intentos", status_code=429)

    def test_other_ip_can_still_try(self):
        self._attempts(self.limit)

        with override_settings(
            PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"]
        ):
            response = self.client.post(self.url, self.data, REMOTE_ADDR="203.0.113.11")

        self.assertEqual(response.status_code, 200)
