"""Crea la fila de contenido y los enlaces de menú por defecto."""

from django.db import migrations

HEADER_LINKS = [
    ("Lencería", "lenceria-premium", "/catalog/coleccion/lenceria-premium/", 10),
    ("Mujer", "mujer", "/catalog/coleccion/mujer/", 20),
    ("Hombre", "hombre", "/catalog/coleccion/hombre/", 30),
    ("Historias", None, "/historias/", 40),
]

FOOTER_LINKS = [
    ("Historias", None, "/historias/", 10),
    ("Reseñas", None, "/resenas/", 20),
    ("Seguimiento de pedido", None, "/tracking/", 30),
]


def create_defaults(apps, schema_editor):
    SiteSettings = apps.get_model("sitecontent", "SiteSettings")
    MenuItem = apps.get_model("sitecontent", "MenuItem")
    Category = apps.get_model("catalog", "Category")

    if not SiteSettings.objects.exists():
        SiteSettings.objects.create(pk=1)

    if MenuItem.objects.exists():
        return

    for location, links in (("header", HEADER_LINKS), ("footer", FOOTER_LINKS)):
        for label, slug, url, position in links:
            category = Category.objects.filter(slug=slug).first() if slug else None
            MenuItem.objects.create(
                label=label,
                category=category,
                url=url,
                location=location,
                position=position,
                is_active=True,
            )


class Migration(migrations.Migration):
    dependencies = [
        ("sitecontent", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(create_defaults, migrations.RunPython.noop),
    ]
