"""Contenido editable de la tienda: identidad, menús, historias y reseñas.

La idea es que quien administra la tienda pueda cambiar el logo, los textos de
la portada, el menú, las historias y las reseñas desde el panel, sin tocar
código ni plantillas.
"""

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify


def _unique_slug(model, title, instance_pk=None):
    """Slug legible y único, derivado del título."""
    base = slugify(title)[:200] or "historia"
    candidate = base
    suffix = 2
    queryset = model.objects.all()
    if instance_pk:
        queryset = queryset.exclude(pk=instance_pk)
    while queryset.filter(slug=candidate).exists():
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate


class SiteSettings(models.Model):
    """Fila única con la identidad y los textos generales de la tienda."""

    SINGLETON_PK = 1

    # Identidad ------------------------------------------------------------
    site_name = models.CharField(
        "nombre del sitio", max_length=120, default="Fashion Glam Stylee"
    )
    tagline = models.CharField(
        "lema", max_length=200, blank=True, default="Moda que se siente"
    )
    logo = models.ImageField(
        "logo",
        upload_to="site/",
        blank=True,
        help_text=(
            "Se muestra arriba a la izquierda. Si lo dejas vacío se usa el logo "
            "original de la tienda. Recomendado: PNG con fondo transparente."
        ),
    )
    logo_alt = models.CharField(
        "texto alternativo del logo",
        max_length=160,
        blank=True,
        help_text="Se lee en lectores de pantalla y aparece si la imagen no carga.",
    )
    favicon = models.ImageField(
        "favicon",
        upload_to="site/",
        blank=True,
        help_text="Ícono de la pestaña del navegador (PNG o ICO cuadrado).",
    )
    seo_description = models.TextField(
        "descripción para buscadores",
        blank=True,
        help_text="Una o dos frases que resumen la tienda (Google las muestra).",
    )

    # Barra de anuncios y portada -----------------------------------------
    announcement = models.CharField(
        "barra de anuncio",
        max_length=200,
        blank=True,
        default="Envíos a todo Chile · Pago con Mercado Pago o WhatsApp",
    )
    announcement_active = models.BooleanField("mostrar barra de anuncio", default=True)
    hero_title = models.CharField(
        "título de portada", max_length=120, blank=True, default="NUEVA COLECCIÓN"
    )
    hero_subtitle = models.CharField(
        "subtítulo de portada",
        max_length=240,
        blank=True,
        default="Descubre lo último de Calvin Klein & Tommy Hilfiger",
    )
    hero_primary_label = models.CharField(
        "botón principal", max_length=60, blank=True, default="Ver colección mujer"
    )
    hero_primary_url = models.CharField(
        "enlace del botón principal",
        max_length=300,
        blank=True,
        default="/catalog/coleccion/mujer/",
    )
    hero_secondary_label = models.CharField(
        "botón secundario", max_length=60, blank=True, default="Ver colección hombre"
    )
    hero_secondary_url = models.CharField(
        "enlace del botón secundario",
        max_length=300,
        blank=True,
        default="/catalog/coleccion/hombre/",
    )
    hero_video = models.FileField(
        "video de portada",
        upload_to="site/",
        blank=True,
        help_text=(
            "Opcional (MP4). Si lo dejas vacío se usa el video actual. "
            "Los videos pesados hacen lenta la portada."
        ),
    )
    hero_image = models.ImageField(
        "imagen de portada",
        upload_to="site/",
        blank=True,
        help_text="Se usa solo si no hay video de portada.",
    )
    featured_title = models.CharField(
        "título de la sección de productos",
        max_length=120,
        blank=True,
        default="Lo más vendido",
    )

    # Contacto y redes -----------------------------------------------------
    whatsapp_number = models.CharField(
        "WhatsApp",
        max_length=30,
        blank=True,
        help_text=(
            "Formato internacional sin «+». Si lo dejas vacío se usa el número "
            "configurado en el archivo .env."
        ),
    )
    instagram_url = models.URLField(
        "Instagram", max_length=300, blank=True, help_text="URL completa del perfil."
    )
    contact_email = models.EmailField("email de contacto", blank=True)

    # Pie de página --------------------------------------------------------
    footer_about = models.TextField(
        "texto «quiénes somos»",
        blank=True,
        default=("La mejor selección de marcas internacionales directo a tu puerta."),
    )
    footer_payment = models.TextField(
        "texto de pagos y condiciones",
        blank=True,
        default=(
            "Pagos con Mercado Pago, transferencia o coordinación por WhatsApp. "
            "Tienes 10 días para ejercer el derecho de retracto (Ley 21.398)."
        ),
    )
    footer_shipping = models.TextField(
        "texto de envíos",
        blank=True,
        default=(
            "Santiago: delivery $3.500 (excepto comunas rurales). "
            "Regiones: envío $5.000 por Starken o Blue Express."
        ),
    )
    footer_copyright = models.CharField(
        "texto de copyright",
        max_length=200,
        blank=True,
        help_text="Si lo dejas vacío se usa «© año nombre del sitio».",
    )

    updated_at = models.DateTimeField("actualizado", auto_now=True)

    class Meta:
        verbose_name = "contenido del sitio"
        verbose_name_plural = "contenido del sitio"

    def __str__(self):
        return self.site_name

    def save(self, *args, **kwargs):
        # Siempre la misma fila: evita duplicados accidentales.
        self.pk = self.SINGLETON_PK
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj = cls.objects.filter(pk=cls.SINGLETON_PK).first()
        if obj is None:
            obj = cls.objects.create(pk=cls.SINGLETON_PK)
        return obj

    @property
    def display_logo_alt(self):
        return self.logo_alt or self.site_name


class MenuItem(models.Model):
    """Enlace del menú superior o del pie de página."""

    LOCATION_HEADER = "header"
    LOCATION_FOOTER = "footer"
    LOCATION_CHOICES = [
        (LOCATION_HEADER, "Menú superior"),
        (LOCATION_FOOTER, "Pie de página"),
    ]

    label = models.CharField("texto del enlace", max_length=80)
    category = models.ForeignKey(
        "catalog.Category",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="menu_items",
        verbose_name="categoría",
        help_text=(
            "Si eliges una categoría, el enlace se actualiza solo si cambia "
            "su dirección."
        ),
    )
    story = models.ForeignKey(
        "sitecontent.Story",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="menu_items",
        verbose_name="historia",
        help_text="También puedes enlazar una historia publicada.",
    )
    url = models.CharField(
        "enlace manual",
        max_length=300,
        blank=True,
        help_text=(
            "Ruta interna (/catalog/coleccion/mujer/) o URL completa "
            "(https://...). Se usa si no eliges categoría ni historia."
        ),
    )
    location = models.CharField(
        "ubicación", max_length=10, choices=LOCATION_CHOICES, default=LOCATION_HEADER
    )
    position = models.PositiveIntegerField(
        "orden", default=10, help_text="Menor número aparece primero."
    )
    is_active = models.BooleanField("visible", default=True)
    open_in_new_tab = models.BooleanField("abrir en otra pestaña", default=False)

    class Meta:
        ordering = ["location", "position", "id"]
        verbose_name = "enlace del menú"
        verbose_name_plural = "enlaces del menú"

    def __str__(self):
        return f"{self.label} ({self.get_location_display()})"

    @property
    def target_url(self):
        if self.category_id:
            return reverse("catalog:category", args=[self.category.slug])
        if self.story_id and self.story.is_published:
            return self.story.get_absolute_url()
        return (self.url or "").strip() or "/"

    @property
    def new_tab(self):
        return self.open_in_new_tab or self.target_url.startswith(
            ("http://", "https://")
        )


class Story(models.Model):
    """Historia o nota del blog de la tienda."""

    title = models.CharField("título", max_length=200)
    slug = models.SlugField(
        "dirección",
        max_length=200,
        unique=True,
        blank=True,
        help_text="Si lo dejas vacío se genera a partir del título.",
    )
    excerpt = models.CharField(
        "resumen",
        max_length=300,
        blank=True,
        help_text="Texto corto que se muestra en la portada y en el listado.",
    )
    body = models.TextField("contenido")
    cover_image = models.ImageField(
        "imagen de portada", upload_to="stories/", blank=True
    )
    author = models.CharField(
        "autor", max_length=100, blank=True, default="Fashion Glam Stylee"
    )
    is_published = models.BooleanField("publicada", default=True)
    published_at = models.DateTimeField("fecha de publicación", default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-published_at", "-id"]
        verbose_name = "historia"
        verbose_name_plural = "historias"

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = _unique_slug(Story, self.title, self.pk)
        if not self.published_at:
            self.published_at = timezone.now()
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("sitecontent:story_detail", args=[self.slug])


class Review(models.Model):
    """Reseña de una clienta, publicada desde el panel."""

    author_name = models.CharField("nombre", max_length=80)
    author_location = models.CharField("ciudad o comuna", max_length=80, blank=True)
    rating = models.PositiveSmallIntegerField(
        "estrellas",
        default=5,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        choices=[(value, f"{value} de 5") for value in range(1, 6)],
    )
    text = models.TextField("reseña")
    photo = models.ImageField("foto (opcional)", upload_to="reviews/", blank=True)
    product = models.ForeignKey(
        "catalog.Product",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviews",
        verbose_name="producto (opcional)",
        help_text="Si la eliges, la reseña también aparece en la ficha del producto.",
    )
    is_published = models.BooleanField("publicada", default=True)
    is_featured = models.BooleanField(
        "destacada", default=False, help_text="Las destacadas aparecen primero."
    )
    created_at = models.DateTimeField("creada", auto_now_add=True)

    class Meta:
        ordering = ["-is_featured", "-created_at", "-id"]
        verbose_name = "reseña"
        verbose_name_plural = "reseñas"

    def __str__(self):
        return f"{self.author_name} · {self.rating}/5"

    @property
    def star_range(self):
        return range(self.rating)

    @property
    def empty_star_range(self):
        return range(5 - self.rating)
