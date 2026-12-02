from django.conf import settings
from django.contrib.auth.views import LogoutView
from django.urls import path
from django_ratelimit.decorators import ratelimit

from . import views

app_name = "panel"

# El login del panel está limitado por IP para frenar la fuerza bruta.
panel_login = ratelimit(
    key="ip",
    rate=settings.RATELIMIT_LOGIN,
    method="POST",
    block=False,
)(views.PanelLoginView.as_view())

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("login/", panel_login, name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    # Productos
    path("productos/", views.product_list, name="product_list"),
    path("productos/nuevo/", views.product_create, name="product_create"),
    path("productos/<int:pk>/editar/", views.product_update, name="product_update"),
    path("productos/<int:pk>/eliminar/", views.product_delete, name="product_delete"),
    # Categorías
    path("categorias/", views.category_list, name="category_list"),
    path("categorias/nueva/", views.category_create, name="category_create"),
    path("categorias/<int:pk>/editar/", views.category_update, name="category_update"),
    path(
        "categorias/<int:pk>/eliminar/", views.category_delete, name="category_delete"
    ),
    # Tallas
    path("tallas/", views.size_list, name="size_list"),
    path("tallas/nueva/", views.size_create, name="size_create"),
    path("tallas/<int:pk>/editar/", views.size_update, name="size_update"),
    path("tallas/<int:pk>/eliminar/", views.size_delete, name="size_delete"),
    # Pedidos
    path("pedidos/", views.order_list, name="order_list"),
    path("pedidos/<uuid:pk>/", views.order_detail, name="order_detail"),
    # Contenido del sitio
    path("contenido/", views.site_settings, name="site_settings"),
    # Menús
    path("menu/", views.menu_list, name="menu_list"),
    path("menu/nuevo/", views.menu_create, name="menu_create"),
    path("menu/<int:pk>/editar/", views.menu_update, name="menu_update"),
    path("menu/<int:pk>/eliminar/", views.menu_delete, name="menu_delete"),
    # Historias
    path("historias/", views.story_list, name="story_list"),
    path("historias/nueva/", views.story_create, name="story_create"),
    path("historias/<int:pk>/editar/", views.story_update, name="story_update"),
    path("historias/<int:pk>/eliminar/", views.story_delete, name="story_delete"),
    # Reseñas
    path("resenas/", views.review_list, name="review_list"),
    path("resenas/nueva/", views.review_create, name="review_create"),
    path("resenas/<int:pk>/editar/", views.review_update, name="review_update"),
    path("resenas/<int:pk>/eliminar/", views.review_delete, name="review_delete"),
]
