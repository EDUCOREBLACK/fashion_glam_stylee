from django.shortcuts import get_object_or_404, render

from sitecontent.models import Review, Story

from .models import Category, Product


def home(request):
    # Los 8 productos activos más recientes: así lo que se carga en el panel
    # aparece de inmediato en la portada.
    featured_products = Product.objects.filter(is_active=True).order_by("-created_at")[
        :8
    ]
    categories = Category.objects.all()

    context = {
        "featured_products": featured_products,
        "categories": categories,
        "stories": Story.objects.filter(is_published=True)[:3],
        "reviews": Review.objects.filter(is_published=True).select_related("product")[
            :6
        ],
    }
    return render(request, "home.html", context)


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.prefetch_related("variants__size"), slug=slug, is_active=True
    )
    related_products = Product.objects.filter(category=product.category).exclude(
        id=product.id
    )[:3]

    variant_options = [
        {"variant": variant, "available": variant.stock > 0}
        for variant in product.variants.filter(is_active=True).select_related("size")
    ]

    context = {
        "product": product,
        "related_products": related_products,
        "variant_options": variant_options,
        "reviews": product.reviews.filter(is_published=True)[:6],
    }
    return render(request, "catalog/product_detail.html", context)


def category_list(request, slug):
    category = get_object_or_404(Category, slug=slug)
    products = Product.objects.filter(
        category=category, is_active=True
    ).prefetch_related("variants")

    context = {
        "category": category,
        "products": products,
    }
    return render(request, "catalog/category_list.html", context)
