"""Formularios del panel de mantenimiento de Fashion Glam Stylee."""

from decimal import Decimal

from django import forms

from catalog.models import Category, Product, ProductVariant, SizeAttribute
from orders.models import Order

TEXT_INPUT = {
    "class": (
        "w-full border border-gray-300 px-3 py-2 text-sm focus:outline-none "
        "focus:border-black transition-colors"
    ),
}

SELECT_INPUT = {
    "class": (
        "w-full border border-gray-300 px-3 py-2 text-sm bg-white "
        "focus:outline-none focus:border-black transition-colors"
    ),
}

TEXTAREA_INPUT = {
    "class": (
        "w-full border border-gray-300 px-3 py-2 text-sm "
        "focus:outline-none focus:border-black transition-colors"
    ),
    "rows": 4,
}


class ProductForm(forms.ModelForm):
    """Producto + stock por talla + datos de despacho.

    El stock no es un campo único: cada talla tiene el suyo. Para no obligar a
    cargar una variante por talla, se ofrece un «stock general» que se asigna a
    la talla elegida.
    """

    sizes = forms.ModelMultipleChoiceField(
        queryset=SizeAttribute.objects.all(),
        required=False,
        label="Tallas disponibles",
        widget=forms.CheckboxSelectMultiple,
        help_text="Marca las tallas que vendes. Las que dejes sin stock no aparecen.",
    )
    stock = forms.IntegerField(
        required=False,
        min_value=0,
        label="Stock general",
        widget=forms.NumberInput(attrs=TEXT_INPUT),
        help_text=(
            "Se asigna a la talla elegida y se suma al stock por talla. "
            "Para repartir unidades por talla, usa el bloque de variantes."
        ),
    )
    variant_sizes = forms.ModelMultipleChoiceField(
        queryset=ProductVariant.objects.none(),
        required=False,
        label="Tallas con stock",
        widget=forms.CheckboxSelectMultiple,
        help_text="Tallas que ya tienen inventario propio. Destildar una la elimina.",
    )
    variant_stocks = forms.CharField(
        required=False,
        label="Stock por talla",
        help_text="Formato: S=10, M=15, L=5 (se combina con el stock general).",
        widget=forms.TextInput(attrs={**TEXT_INPUT, "placeholder": "S=10, M=15, L=5"}),
    )

    class Meta:
        model = Product
        fields = [
            "category",
            "name",
            "slug",
            "sku",
            "brand",
            "description",
            "price",
            "image",
            "gender",
            "color",
            "material",
            "size_attribute",
            "weight_grams",
            "length_cm",
            "width_cm",
            "height_cm",
            "is_active",
        ]
        widgets = {
            "category": forms.Select(attrs=SELECT_INPUT),
            "name": forms.TextInput(attrs=TEXT_INPUT),
            "slug": forms.TextInput(attrs=TEXT_INPUT),
            "sku": forms.TextInput(attrs=TEXT_INPUT),
            "brand": forms.TextInput(attrs=TEXT_INPUT),
            "description": forms.Textarea(attrs=TEXTAREA_INPUT),
            "price": forms.NumberInput(attrs={**TEXT_INPUT, "step": "0.01"}),
            "image": forms.ClearableFileInput(
                attrs={"class": "block w-full text-sm text-gray-600"}
            ),
            "gender": forms.Select(attrs=SELECT_INPUT),
            "color": forms.TextInput(attrs=TEXT_INPUT),
            "material": forms.TextInput(attrs=TEXT_INPUT),
            "size_attribute": forms.Select(attrs=SELECT_INPUT),
            "weight_grams": forms.NumberInput(attrs=TEXT_INPUT),
            "length_cm": forms.NumberInput(attrs={**TEXT_INPUT, "step": "0.01"}),
            "width_cm": forms.NumberInput(attrs={**TEXT_INPUT, "step": "0.01"}),
            "height_cm": forms.NumberInput(attrs={**TEXT_INPUT, "step": "0.01"}),
            "is_active": forms.CheckboxInput(
                attrs={"class": "h-4 w-4 focus:outline-none"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # El peso y las medidas tienen valor por defecto: no se exige cargarlos.
        for field_name, default in (
            ("weight_grams", 500),
            ("length_cm", "25.00"),
            ("width_cm", "20.00"),
            ("height_cm", "5.00"),
        ):
            self.fields[field_name].required = False
            self.fields[field_name].initial = (
                getattr(self.instance, field_name) or default
            )
        if self.instance.pk:
            self.fields[
                "variant_sizes"
            ].queryset = self.instance.variants.select_related("size").all()

    def clean(self):
        cleaned = super().clean()

        # Si se deja vacío, se aplica el valor por defecto del modelo.
        for field_name, default in (
            ("weight_grams", 500),
            ("length_cm", Decimal("25.00")),
            ("width_cm", Decimal("20.00")),
            ("height_cm", Decimal("5.00")),
        ):
            if cleaned.get(field_name) in (None, ""):
                cleaned[field_name] = default

        variant_stocks = cleaned.get("variant_stocks") or {}
        if not variant_stocks:
            return cleaned

        valid_codes = {size.code: size for size in SizeAttribute.objects.all()}
        unknown = [code for code in variant_stocks if code not in valid_codes]
        if unknown:
            raise forms.ValidationError(
                "Tallas desconocidas: "
                + ", ".join(unknown)
                + ". Créalas primero en el panel de tallas."
            )
        return cleaned

    def clean_sku(self):
        sku = (self.cleaned_data.get("sku") or "").strip()
        return sku or None

    def clean_variant_stocks(self):
        """Convierte «S=10, M=15» en un diccionario {talla: cantidad}."""
        raw = (self.cleaned_data.get("variant_stocks") or "").strip()
        if not raw:
            return {}

        stocks = {}
        for chunk in raw.replace(";", ",").split(","):
            chunk = chunk.strip()
            if not chunk:
                continue
            code, _, value = chunk.partition("=")
            code = code.strip().upper()
            if not code or not value.strip():
                raise forms.ValidationError(
                    f"«{chunk}» no tiene el formato TALLA=cantidad."
                )
            try:
                quantity = int(value.strip())
            except ValueError:
                raise forms.ValidationError(
                    f"«{value.strip()}» no es un número entero."
                ) from None
            if quantity < 0:
                raise forms.ValidationError("El stock no puede ser negativo.")
            stocks[code] = stocks.get(code, 0) + quantity

        return stocks


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "slug"]
        widgets = {
            "name": forms.TextInput(attrs=TEXT_INPUT),
            "slug": forms.TextInput(attrs=TEXT_INPUT),
        }


class SizeAttributeForm(forms.ModelForm):
    class Meta:
        model = SizeAttribute
        fields = ["code", "label", "position"]
        widgets = {
            "code": forms.TextInput(attrs=TEXT_INPUT),
            "label": forms.TextInput(attrs=TEXT_INPUT),
            "position": forms.NumberInput(attrs=TEXT_INPUT),
        }
        help_texts = {
            "code": "Cómo se escribe en el stock: S, M, L, 38, UNICA.",
            "position": "Orden en que se muestra (menor primero).",
        }


class OrderStatusForm(forms.ModelForm):
    """Solo cambia el estado; los datos del pedido se muestran en solo lectura."""

    class Meta:
        model = Order
        fields = ["status"]
        widgets = {"status": forms.Select(attrs=SELECT_INPUT)}
