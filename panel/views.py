"""Vistas del panel de mantenimiento de Fashion Glam Stylee."""

from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.views import LoginView
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render

from catalog.models import Category, Product, ProductVariant, SizeAttribute
from orders.models import Order
from sitecontent.forms import (
    SITE_SETTINGS_SECTIONS,
    MenuItemForm,
    ReviewForm,
    SiteSettingsForm,
    StoryForm,
)
from sitecontent.models import MenuItem, Review, SiteSettings, Story

from .forms import CategoryForm, OrderStatusForm, ProductForm, SizeAttributeForm

PAGE_SIZE = 20
LOW_STOCK_THRESHOLD = 5


def is_manager(user):
    """Solo los usuarios staff o superuser pueden entrar al panel."""
    return user.is_authenticated and (user.is_staff or user.is_superuser)


manager_required = user_passes_test(is_manager, login_url="panel:login")


class PanelLoginView(LoginView):
    """Login del panel con límite de intentos por IP.

    El decorador `ratelimit` (en panel/urls.py) marca ``request.limited``;
    aquí se responde con 429 en lugar de un 403 seco.
    """

    template_name = "panel/login.html"

    def post(self, request, *args, **kwargs):
        if getattr(request, "limited", False):
            return render(
                request,
                self.template_name,
                {"form": self.get_form_class()(), "rate_limited": True},
                status=429,
            )
        return super().post(request, *args, **kwargs)


# --------------------------------------------------------------------------
# Dashboard
# --------------------------------------------------------------------------


@manager_required
def dashboard(request):
    status_labels = dict(Order.STATUS_CHOICES)
    orders_by_status = [
        {
            "status": row["status"],
            "label": status_labels.get(row["status"], row["status"]),
            "total": row["total"],
        }
        for row in Order.objects.values("status")
        .annotate(total=Count("id"))
        .order_by("status")
    ]

    context = {
        "total_products": Product.objects.count(),
        "active_products": Product.objects.filter(is_active=True).count(),
        "inactive_products": Product.objects.filter(is_active=False).count(),
        "total_categories": Category.objects.count(),
        "total_orders": Order.objects.count(),
        "orders_by_status": orders_by_status,
        "pending_orders": Order.objects.filter(
            status__in=["RECEIVED", "PREPARING"]
        ).count(),
        "low_stock": ProductVariant.objects.filter(
            product__is_active=True, stock__lte=LOW_STOCK_THRESHOLD
        )
        .select_related("product", "size")
        .order_by("stock")[:10],
        "recent_orders": Order.objects.order_by("-created_at")[:5],
        "total_stories": Story.objects.count(),
        "published_stories": Story.objects.filter(is_published=True).count(),
        "total_reviews": Review.objects.count(),
        "published_reviews": Review.objects.filter(is_published=True).count(),
        "total_menu_items": MenuItem.objects.filter(is_active=True).count(),
    }
    return render(request, "panel/dashboard.html", context)


# --------------------------------------------------------------------------
# Productos
# --------------------------------------------------------------------------


@manager_required
def product_list(request):
    query = request.GET.get("q", "").strip()
    products = Product.objects.select_related("category").order_by("-updated_at")

    if query:
        products = products.filter(
            Q(name__icontains=query)
            | Q(brand__icontains=query)
            | Q(sku__icontains=query)
            | Q(category__name__icontains=query)
        )

    page = Paginator(products, PAGE_SIZE).get_page(request.GET.get("page"))
    return render(
        request,
        "panel/products_list.html",
        {"page": page, "q": query},
    )


def _generate_sku(product):
    """SKU único y legible, derivado del slug del producto."""
    base = f"FGS-{product.slug.upper()}"[:40]
    candidate = base
    suffix = 1
    while Product.objects.filter(sku=candidate).exclude(pk=product.pk).exists():
        suffix += 1
        candidate = f"{base}-{suffix}"[:40]
    return candidate


def _generate_variant_sku(variant):
    """SKU de la variante: SKU del producto + talla + color."""
    size_code = variant.size.code.upper().replace(" ", "")
    parts = [variant.product.sku or "FGS", size_code]
    if variant.color:
        parts.append(variant.color.upper().replace(" ", "")[:10])
    base = "-".join(parts)[:60]

    candidate = base
    suffix = 1
    while ProductVariant.objects.filter(sku=candidate).exclude(pk=variant.pk).exists():
        suffix += 1
        candidate = f"{base}-{suffix}"[:60]
    return candidate


def _sync_variants(product, form):
    """Crea/actualiza las variantes del formulario y recalcula el stock.

    Reglas:
      - `variant_stocks` (TALLA=cantidad) crea variantes y fija su stock.
      - `stock` (stock general) se suma a la talla elegida.
      - `variant_sizes` es la lista final de tallas; las que no están se borran
        (salvo que tengan pedidos asociados, que se desactivan).
    """
    variants = {variant.size.code: variant for variant in product.variants.all()}
    selected = {size.code: size for size in form.cleaned_data.get("sizes") or []}

    variant_stocks = form.cleaned_data.get("variant_stocks") or {}
    for code, quantity in variant_stocks.items():
        size = SizeAttribute.objects.filter(code=code).first()
        if size is None:
            continue
        variant = variants.get(code)
        if variant is None:
            variant = ProductVariant.objects.create(
                product=product, size=size, color=product.color or "", stock=quantity
            )
            variants[code] = variant
        else:
            variant.stock = quantity
            variant.save(update_fields=["stock"])
        selected.setdefault(code, size)

    default_size = form.cleaned_data.get("size_attribute")
    quantity = form.cleaned_data.get("stock")
    if default_size is not None and quantity:
        variant = variants.get(default_size.code)
        if variant is None:
            variant = ProductVariant.objects.create(
                product=product,
                size=default_size,
                color=product.color or "",
                stock=0,
            )
            variants[default_size.code] = variant
        variant.stock += quantity
        variant.save(update_fields=["stock"])
        selected.setdefault(default_size.code, default_size)

    keep_codes = set(selected)
    for code, variant in variants.items():
        if code in keep_codes:
            continue
        if variant.orderitem_set.exists():
            # No se puede borrar: dejaría pedidos sin producto.
            if variant.is_active:
                variant.is_active = False
                variant.save(update_fields=["is_active"])
        else:
            variant.delete()

    for variant in product.variants.select_related("size"):
        if not variant.sku:
            variant.sku = _generate_variant_sku(variant)
            variant.save(update_fields=["sku"])


def _save_product_form(request, form, product):
    """Guarda el producto, su SKU y sus variantes en una sola transacción."""
    with transaction.atomic():
        product = form.save(commit=False)
        if not product.sku:
            product.sku = _generate_sku(product)
        product.save()
        form.save_m2m()
        _sync_variants(product, form)
    return product


@manager_required
def product_create(request):
    form = ProductForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        product = _save_product_form(request, form, None)
        messages.success(
            request, f"Producto «{product.name}» creado con stock {product.stock}."
        )
        return redirect("panel:product_list")
    return render(
        request,
        "panel/product_form.html",
        {"form": form, "title": "Nuevo producto"},
    )


@manager_required
def product_update(request, pk):
    product = get_object_or_404(Product, pk=pk)
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    if request.method == "POST" and form.is_valid():
        product = _save_product_form(request, form, product)
        messages.success(
            request, f"Producto «{product.name}» actualizado con stock {product.stock}."
        )
        return redirect("panel:product_list")
    return render(
        request,
        "panel/product_form.html",
        {"form": form, "title": f"Editar «{product.name}»", "product": product},
    )


@manager_required
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)

    if request.method == "POST":
        try:
            product.delete()
        except ProtectedError:
            messages.error(
                request,
                f"«{product.name}» tiene pedidos asociados y no puede eliminarse. "
                "Desactívalo en su lugar para ocultarlo de la tienda.",
            )
            return redirect("panel:product_list")
        messages.success(request, "Producto eliminado.")
        return redirect("panel:product_list")

    return render(
        request,
        "panel/confirm_delete.html",
        {
            "object": product,
            "title": "Eliminar producto",
            "warning": "Esta acción elimina el producto del catálogo.",
        },
    )


# --------------------------------------------------------------------------
# Categorías
# --------------------------------------------------------------------------


@manager_required
def category_list(request):
    categories = Category.objects.annotate(total_products=Count("products")).order_by(
        "name"
    )
    page = Paginator(categories, PAGE_SIZE).get_page(request.GET.get("page"))
    return render(request, "panel/categories_list.html", {"page": page})


@manager_required
def category_create(request):
    form = CategoryForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        category = form.save()
        messages.success(request, f"Categoría «{category.name}» creada.")
        return redirect("panel:category_list")
    return render(
        request,
        "panel/category_form.html",
        {"form": form, "title": "Nueva categoría"},
    )


@manager_required
def category_update(request, pk):
    category = get_object_or_404(Category, pk=pk)
    form = CategoryForm(request.POST or None, instance=category)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Categoría «{category.name}» actualizada.")
        return redirect("panel:category_list")
    return render(
        request,
        "panel/category_form.html",
        {"form": form, "title": f"Editar «{category.name}»"},
    )


@manager_required
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk)
    product_count = category.products.count()

    if request.method == "POST":
        category.delete()
        messages.success(request, "Categoría eliminada.")
        return redirect("panel:category_list")

    return render(
        request,
        "panel/confirm_delete.html",
        {
            "object": category,
            "title": "Eliminar categoría",
            "warning": (
                f"Esta acción elimina también {product_count} producto(s) "
                "perteneciente(s) a esta categoría."
            ),
        },
    )


# --------------------------------------------------------------------------
# Tallas
# --------------------------------------------------------------------------


@manager_required
def size_list(request):
    sizes = SizeAttribute.objects.annotate(total_variants=Count("variants")).order_by(
        "position", "id"
    )
    return render(request, "panel/sizes_list.html", {"sizes": sizes})


@manager_required
def size_create(request):
    form = SizeAttributeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        size = form.save()
        messages.success(request, f"Talla «{size.label}» creada.")
        return redirect("panel:size_list")
    return render(
        request,
        "panel/size_form.html",
        {"form": form, "title": "Nueva talla"},
    )


@manager_required
def size_update(request, pk):
    size = get_object_or_404(SizeAttribute, pk=pk)
    form = SizeAttributeForm(request.POST or None, instance=size)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Talla «{size.label}» actualizada.")
        return redirect("panel:size_list")
    return render(
        request,
        "panel/size_form.html",
        {"form": form, "title": f"Editar «{size.label}»"},
    )


@manager_required
def size_delete(request, pk):
    size = get_object_or_404(SizeAttribute, pk=pk)
    variant_count = size.variants.count()

    if request.method == "POST":
        try:
            size.delete()
        except ProtectedError:
            messages.error(
                request,
                f"«{size.label}» está en uso en {variant_count} variante(s). "
                "No puede eliminarse.",
            )
            return redirect("panel:size_list")
        messages.success(request, "Talla eliminada.")
        return redirect("panel:size_list")

    return render(
        request,
        "panel/confirm_delete.html",
        {
            "object": size,
            "title": "Eliminar talla",
            "warning": (
                f"Se usa en {variant_count} variante(s). Si tiene inventario "
                "asociado no podrá eliminarse."
            ),
        },
    )


# --------------------------------------------------------------------------
# Pedidos
# --------------------------------------------------------------------------


@manager_required
def order_list(request):
    status = request.GET.get("status", "")
    orders = Order.objects.prefetch_related("items").order_by("-created_at")

    if status:
        orders = orders.filter(status=status)

    page = Paginator(orders, PAGE_SIZE).get_page(request.GET.get("page"))
    return render(
        request,
        "panel/orders_list.html",
        {
            "page": page,
            "status": status,
            "status_choices": Order.STATUS_CHOICES,
        },
    )


@manager_required
def order_detail(request, pk):
    order = get_object_or_404(Order.objects.prefetch_related("items__product"), pk=pk)
    form = OrderStatusForm(request.POST or None, instance=order)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Estado del pedido actualizado.")
        return redirect("panel:order_detail", pk=order.pk)

    return render(
        request,
        "panel/order_detail.html",
        {"order": order, "form": form, "status_choices": Order.STATUS_CHOICES},
    )


# --------------------------------------------------------------------------
# Contenido del sitio (logo, portada, textos y pie de página)
# --------------------------------------------------------------------------


@manager_required
def site_settings(request):
    site = SiteSettings.load()
    form = SiteSettingsForm(request.POST or None, request.FILES or None, instance=site)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Contenido del sitio actualizado.")
        return redirect("panel:site_settings")

    sections = [
        {
            "title": title,
            "description": description,
            "fields": [form[name] for name in field_names],
        }
        for title, description, field_names in SITE_SETTINGS_SECTIONS
    ]
    return render(
        request,
        "panel/site_settings.html",
        {"form": form, "sections": sections, "site": site},
    )


# --------------------------------------------------------------------------
# Menús
# --------------------------------------------------------------------------


@manager_required
def menu_list(request):
    items = MenuItem.objects.select_related("category", "story")
    return render(request, "panel/menu_list.html", {"items": items})


@manager_required
def menu_create(request):
    form = MenuItemForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        item = form.save()
        messages.success(request, f"Enlace «{item.label}» creado.")
        return redirect("panel:menu_list")
    return render(
        request,
        "panel/menu_form.html",
        {"form": form, "title": "Nuevo enlace de menú"},
    )


@manager_required
def menu_update(request, pk):
    item = get_object_or_404(MenuItem, pk=pk)
    form = MenuItemForm(request.POST or None, instance=item)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Enlace «{item.label}» actualizado.")
        return redirect("panel:menu_list")
    return render(
        request,
        "panel/menu_form.html",
        {"form": form, "title": f"Editar «{item.label}»", "item": item},
    )


@manager_required
def menu_delete(request, pk):
    item = get_object_or_404(MenuItem, pk=pk)

    if request.method == "POST":
        item.delete()
        messages.success(request, "Enlace eliminado.")
        return redirect("panel:menu_list")

    return render(
        request,
        "panel/confirm_delete.html",
        {
            "object": item,
            "title": "Eliminar enlace",
            "warning": "El enlace dejará de aparecer en la tienda.",
        },
    )


# --------------------------------------------------------------------------
# Historias
# --------------------------------------------------------------------------


@manager_required
def story_list(request):
    query = request.GET.get("q", "").strip()
    stories = Story.objects.all()

    if query:
        stories = stories.filter(
            Q(title__icontains=query)
            | Q(excerpt__icontains=query)
            | Q(body__icontains=query)
        )

    page = Paginator(stories, PAGE_SIZE).get_page(request.GET.get("page"))
    return render(
        request,
        "panel/stories_list.html",
        {"page": page, "q": query},
    )


@manager_required
def story_create(request):
    form = StoryForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        story = form.save()
        messages.success(request, f"Historia «{story.title}» creada.")
        return redirect("panel:story_list")
    return render(
        request,
        "panel/story_form.html",
        {"form": form, "title": "Nueva historia"},
    )


@manager_required
def story_update(request, pk):
    story = get_object_or_404(Story, pk=pk)
    form = StoryForm(request.POST or None, request.FILES or None, instance=story)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Historia «{story.title}» actualizada.")
        return redirect("panel:story_list")
    return render(
        request,
        "panel/story_form.html",
        {"form": form, "title": f"Editar «{story.title}»", "story": story},
    )


@manager_required
def story_delete(request, pk):
    story = get_object_or_404(Story, pk=pk)

    if request.method == "POST":
        story.delete()
        messages.success(request, "Historia eliminada.")
        return redirect("panel:story_list")

    return render(
        request,
        "panel/confirm_delete.html",
        {
            "object": story,
            "title": "Eliminar historia",
            "warning": "La historia dejará de estar publicada en la tienda.",
        },
    )


# --------------------------------------------------------------------------
# Reseñas
# --------------------------------------------------------------------------


@manager_required
def review_list(request):
    query = request.GET.get("q", "").strip()
    reviews = Review.objects.select_related("product")

    if query:
        reviews = reviews.filter(
            Q(author_name__icontains=query)
            | Q(text__icontains=query)
            | Q(product__name__icontains=query)
        )

    page = Paginator(reviews, PAGE_SIZE).get_page(request.GET.get("page"))
    return render(
        request,
        "panel/reviews_list.html",
        {"page": page, "q": query},
    )


@manager_required
def review_create(request):
    form = ReviewForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        review = form.save()
        messages.success(request, f"Reseña de «{review.author_name}» creada.")
        return redirect("panel:review_list")
    return render(
        request,
        "panel/review_form.html",
        {"form": form, "title": "Nueva reseña"},
    )


@manager_required
def review_update(request, pk):
    review = get_object_or_404(Review, pk=pk)
    form = ReviewForm(request.POST or None, request.FILES or None, instance=review)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Reseña actualizada.")
        return redirect("panel:review_list")
    return render(
        request,
        "panel/review_form.html",
        {
            "form": form,
            "title": f"Editar reseña de «{review.author_name}»",
            "review": review,
        },
    )


@manager_required
def review_delete(request, pk):
    review = get_object_or_404(Review, pk=pk)

    if request.method == "POST":
        review.delete()
        messages.success(request, "Reseña eliminada.")
        return redirect("panel:review_list")

    return render(
        request,
        "panel/confirm_delete.html",
        {
            "object": review,
            "title": "Eliminar reseña",
            "warning": "La reseña dejará de aparecer en la tienda.",
        },
    )
