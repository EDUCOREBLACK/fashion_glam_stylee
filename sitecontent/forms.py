"""Formularios del contenido editable de la tienda."""

from django import forms
from django.utils import timezone
from django.utils.text import slugify

from .models import MenuItem, Review, SiteSettings, Story

TEXT_CLASS = (
    "w-full border border-gray-300 px-3 py-2 text-sm focus:outline-none "
    "focus:border-black transition-colors"
)
SELECT_CLASS = (
    "w-full border border-gray-300 px-3 py-2 text-sm bg-white "
    "focus:outline-none focus:border-black transition-colors"
)
FILE_CLASS = "block w-full text-sm text-gray-600"


class StyledModelForm(forms.ModelForm):
    """Aplica el mismo estilo del panel a todos los campos."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault("class", "h-4 w-4 focus:outline-none")
            elif isinstance(widget, forms.ClearableFileInput):
                widget.attrs.setdefault("class", FILE_CLASS)
            elif isinstance(widget, forms.Textarea):
                widget.attrs.setdefault("class", TEXT_CLASS)
                widget.attrs.setdefault("rows", 4)
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault("class", SELECT_CLASS)
            else:
                widget.attrs.setdefault("class", TEXT_CLASS)


class SiteSettingsForm(StyledModelForm):
    class Meta:
        model = SiteSettings
        fields = [
            "site_name",
            "tagline",
            "logo",
            "logo_alt",
            "favicon",
            "seo_description",
            "announcement",
            "announcement_active",
            "hero_title",
            "hero_subtitle",
            "hero_primary_label",
            "hero_primary_url",
            "hero_secondary_label",
            "hero_secondary_url",
            "hero_video",
            "hero_image",
            "featured_title",
            "whatsapp_number",
            "instagram_url",
            "contact_email",
            "footer_about",
            "footer_payment",
            "footer_shipping",
            "footer_copyright",
        ]

    def clean_hero_primary_url(self):
        return self._normalize_url(self.cleaned_data.get("hero_primary_url"))

    def clean_hero_secondary_url(self):
        return self._normalize_url(self.cleaned_data.get("hero_secondary_url"))

    @staticmethod
    def _normalize_url(value):
        value = (value or "").strip()
        if not value:
            return ""
        if value.startswith(("/", "http://", "https://", "mailto:", "tel:")):
            return value
        return f"/{value}"


class MenuItemForm(StyledModelForm):
    class Meta:
        model = MenuItem
        fields = [
            "label",
            "category",
            "story",
            "url",
            "location",
            "position",
            "is_active",
            "open_in_new_tab",
        ]
        help_texts = {
            "url": (
                "Ejemplo: /catalog/coleccion/mujer/ o https://wa.me/56912345678. "
                "Si eliges categoría o historia, el enlace se toma de ahí."
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].empty_label = "— Sin categoría —"
        self.fields["story"].empty_label = "— Sin historia —"
        self.fields["category"].required = False
        self.fields["story"].required = False
        self.fields["url"].required = False

    def clean_url(self):
        value = (self.cleaned_data.get("url") or "").strip()
        if not value:
            return ""
        if value.startswith(("http://", "https://", "/", "mailto:", "tel:")):
            return value
        return f"/{value}"

    def clean(self):
        cleaned = super().clean()
        if not (
            cleaned.get("category")
            or cleaned.get("story")
            or (cleaned.get("url") or "").strip()
        ):
            raise forms.ValidationError(
                "Elige una categoría, una historia o escribe un enlace."
            )
        return cleaned


class StoryForm(StyledModelForm):
    class Meta:
        model = Story
        fields = [
            "title",
            "slug",
            "excerpt",
            "body",
            "cover_image",
            "author",
            "is_published",
            "published_at",
        ]
        widgets = {
            "published_at": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"type": "datetime-local"},
            ),
            "body": forms.Textarea(attrs={"rows": 12}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slug"].required = False
        self.fields["published_at"].required = False
        self.fields["published_at"].input_formats = ["%Y-%m-%dT%H:%M"]
        if self.instance.pk and self.instance.published_at:
            self.initial["published_at"] = self.instance.published_at
        elif not self.instance.pk:
            self.initial["published_at"] = timezone.now()

    def clean_slug(self):
        value = (self.cleaned_data.get("slug") or "").strip()
        return slugify(value) if value else ""

    def clean_published_at(self):
        return self.cleaned_data.get("published_at") or timezone.now()


class ReviewForm(StyledModelForm):
    class Meta:
        model = Review
        fields = [
            "author_name",
            "author_location",
            "rating",
            "text",
            "photo",
            "product",
            "is_published",
            "is_featured",
        ]
        widgets = {"text": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["product"].empty_label = "— Sin producto —"
        self.fields["product"].required = False


# Secciones del formulario de contenido, en el orden en que se muestran.
SITE_SETTINGS_SECTIONS = [
    (
        "Identidad",
        "Nombre, logo y cómo se ve la tienda en Google.",
        ["site_name", "tagline", "logo", "logo_alt", "favicon", "seo_description"],
    ),
    (
        "Barra de anuncio y portada",
        "Lo primero que ve quien entra a la tienda.",
        [
            "announcement",
            "announcement_active",
            "hero_title",
            "hero_subtitle",
            "hero_primary_label",
            "hero_primary_url",
            "hero_secondary_label",
            "hero_secondary_url",
            "hero_video",
            "hero_image",
            "featured_title",
        ],
    ),
    (
        "Contacto y redes",
        "Estos datos alimentan los botones de WhatsApp y el pie de página.",
        ["whatsapp_number", "instagram_url", "contact_email"],
    ),
    (
        "Pie de página",
        "Textos de confianza, pagos, envíos y copyright.",
        ["footer_about", "footer_payment", "footer_shipping", "footer_copyright"],
    ),
]
