"""Pruebas del contenido editable: portada, menús, historias y reseñas."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from catalog.models import Category, Product

from .models import MenuItem, Review, SiteSettings, Story

User = get_user_model()


class StorefrontContentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.site = SiteSettings.load()
        cls.site.hero_title = "Título editable"
        cls.site.announcement = "Aviso editable"
        cls.site.save()

        cls.category = Category.objects.create(name="Mujer", slug="mujer")
        cls.product = Product.objects.create(
            category=cls.category,
            name="Polera",
            slug="polera",
            description="Polera de algodón",
            price=10000,
        )
        cls.story = Story.objects.create(
            title="Cómo elegir tu talla",
            excerpt="Una guía breve.",
            body="Texto de la historia.",
        )
        cls.hidden_story = Story.objects.create(
            title="Historia oculta",
            body="No debería verse.",
            is_published=False,
        )
        cls.review = Review.objects.create(
            author_name="Camila",
            author_location="Santiago",
            rating=5,
            text="Excelente atención.",
        )
        cls.hidden_review = Review.objects.create(
            author_name="Oculta",
            text="No debería verse.",
            is_published=False,
        )

    def test_home_uses_editable_texts(self):
        response = self.client.get(reverse("home"))

        self.assertContains(response, "Título editable")
        self.assertContains(response, "Aviso editable")

    def test_home_shows_only_published_stories_and_reviews(self):
        response = self.client.get(reverse("home"))

        self.assertContains(response, "Cómo elegir tu talla")
        self.assertNotContains(response, "Historia oculta")
        self.assertContains(response, "Camila")
        self.assertNotContains(response, "Oculta")

    def test_story_detail_hides_unpublished(self):
        response = self.client.get(self.story.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Texto de la historia")

        response = self.client.get(
            reverse("sitecontent:story_detail", args=[self.hidden_story.slug])
        )
        self.assertEqual(response.status_code, 404)

    def test_story_list_renders(self):
        response = self.client.get(reverse("sitecontent:story_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Cómo elegir tu talla")

    def test_review_list_renders(self):
        response = self.client.get(reverse("review_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Camila")
        self.assertNotContains(response, "Oculta")

    def test_menu_uses_category_url(self):
        item = MenuItem.objects.create(
            label="Mujer", category=self.category, location="header"
        )
        self.assertEqual(item.target_url, reverse("catalog:category", args=["mujer"]))

    def test_product_page_shows_its_reviews(self):
        self.review.product = self.product
        self.review.save()

        response = self.client.get(
            reverse("catalog:product_detail", args=[self.product.slug])
        )

        self.assertContains(response, "Camila")
        self.assertContains(response, "Excelente atención.")


class PanelContentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create_user(
            username="gerente", password="clave-segura-1", is_staff=True
        )
        cls.regular = User.objects.create_user(
            username="cliente", password="clave-segura-1"
        )
        cls.category = Category.objects.create(name="Mujer", slug="mujer")
        cls.story = Story.objects.create(title="Base", body="Texto")

    def setUp(self):
        self.client.force_login(self.manager)

    def test_settings_page_renders(self):
        response = self.client.get(reverse("panel:site_settings"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Identidad")

    def test_content_lists_and_forms_render(self):
        review = Review.objects.create(
            author_name="Camila", rating=5, text="Muy buena atención"
        )
        urls = [
            reverse("panel:menu_list"),
            reverse("panel:menu_create"),
            reverse("panel:story_list"),
            reverse("panel:story_create"),
            reverse("panel:story_update", args=[self.story.pk]),
            reverse("panel:review_list"),
            reverse("panel:review_create"),
            reverse("panel:review_update", args=[review.pk]),
        ]

        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_settings_update(self):
        response = self.client.post(
            reverse("panel:site_settings"),
            {
                "site_name": "Nueva Tienda",
                "tagline": "Nuevo lema",
                "announcement": "Nuevo aviso",
                "announcement_active": "on",
                "hero_title": "Nueva portada",
                "hero_subtitle": "Subtítulo",
                "featured_title": "Favoritos",
                "footer_about": "Quiénes somos",
            },
        )

        self.assertRedirects(response, reverse("panel:site_settings"))
        self.site = SiteSettings.load()
        self.assertEqual(self.site.site_name, "Nueva Tienda")
        self.assertEqual(self.site.hero_title, "Nueva portada")

    def test_menu_create(self):
        response = self.client.post(
            reverse("panel:menu_create"),
            {
                "label": "Mujer nueva",
                "category": self.category.pk,
                "location": "header",
                "position": "10",
                "is_active": "on",
            },
        )

        self.assertRedirects(response, reverse("panel:menu_list"))
        item = MenuItem.objects.get(label="Mujer nueva")
        self.assertEqual(item.category, self.category)

    def test_menu_requires_destination(self):
        response = self.client.post(
            reverse("panel:menu_create"),
            {"label": "Vacío", "location": "header", "position": "10"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Elige una categoría")
        self.assertFalse(MenuItem.objects.filter(label="Vacío").exists())

    def test_story_create_generates_slug(self):
        response = self.client.post(
            reverse("panel:story_create"),
            {
                "title": "Mi primera historia",
                "excerpt": "Resumen",
                "body": "Contenido",
                "author": "Equipo",
                "is_published": "on",
                "published_at": "2026-11-02T10:00",
            },
        )

        self.assertRedirects(response, reverse("panel:story_list"))
        story = Story.objects.get(title="Mi primera historia")
        self.assertEqual(story.slug, "mi-primera-historia")

    def test_review_create(self):
        response = self.client.post(
            reverse("panel:review_create"),
            {
                "author_name": "Camila",
                "author_location": "Santiago",
                "rating": "5",
                "text": "Muy buena atención",
                "is_published": "on",
            },
        )

        self.assertRedirects(response, reverse("panel:review_list"))
        self.assertTrue(Review.objects.filter(author_name="Camila").exists())

    def test_regular_user_cannot_edit_content(self):
        self.client.force_login(self.regular)
        response = self.client.get(reverse("panel:site_settings"))
        self.assertRedirects(
            response,
            f"{reverse('panel:login')}?next={reverse('panel:site_settings')}",
        )
