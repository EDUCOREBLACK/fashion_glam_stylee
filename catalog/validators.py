"""Validadores del catálogo."""

import re

from django.core.exceptions import ValidationError

SKU_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")


def validate_sku(value):
    """El SKU viaja a Mercado Libre y a la bodega: sin espacios ni símbolos raros."""
    if value and not SKU_PATTERN.match(value):
        raise ValidationError(
            "Usa solo letras, números, punto, guion o guion bajo (sin espacios)."
        )
