"""
URL configuration for core project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django_ratelimit.decorators import ratelimit

from catalog import views as catalog_views
from sitecontent import views as sitecontent_views

from .views import healthz

# Proteger el panel de admin contra fuerza bruta
admin.site.login = ratelimit(
    key="ip", rate=settings.RATELIMIT_LOGIN, method="POST", block=True
)(admin.site.login)

urlpatterns = [
    path("admin/", admin.site.urls),
    # Panel de mantenimiento (no usa el admin nativo de Django)
    path("panel/", include("panel.urls")),
    # Endpoint de salud para los healthchecks de los contenedores
    path("healthz/", healthz, name="healthz"),
    path("", catalog_views.home, name="home"),
    path("catalog/", include("catalog.urls")),
    path("orders/", include("orders.urls")),
    path("carrito/", include("cart.urls")),
    path("tracking/", include("tracking.urls")),
    # Contenido editable: historias y reseñas.
    path("historias/", include("sitecontent.urls")),
    path("resenas/", sitecontent_views.review_list, name="review_list"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
