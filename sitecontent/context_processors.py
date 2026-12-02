"""Datos de contenido disponibles en todas las plantillas de la tienda."""

from django.conf import settings as django_settings
from django.db import DatabaseError
from django.utils import timezone

from .models import MenuItem, SiteSettings


def site_content(request):
    """Logo, textos y menús editables desde el panel.

    Si la base de datos todavía no tiene la tabla (por ejemplo durante una
    migración) se usan valores por defecto para no romper la tienda.
    """
    try:
        site = SiteSettings.load()
        header_menu = list(
            MenuItem.objects.filter(
                is_active=True, location=MenuItem.LOCATION_HEADER
            ).select_related("category", "story")
        )
        footer_menu = list(
            MenuItem.objects.filter(
                is_active=True, location=MenuItem.LOCATION_FOOTER
            ).select_related("category", "story")
        )
    except DatabaseError:
        site = SiteSettings()
        header_menu = []
        footer_menu = []

    return {
        "site_settings": site,
        "header_menu": header_menu,
        "footer_menu": footer_menu,
        "whatsapp_number": site.whatsapp_number or django_settings.WHATSAPP_NUMBER,
        "current_year": timezone.localdate().year,
    }
