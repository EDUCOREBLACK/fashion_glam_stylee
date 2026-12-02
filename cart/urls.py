from django.urls import path

from . import views

app_name = "cart"

urlpatterns = [
    path("", views.cart_detail, name="detail"),
    path("agregar/<slug:slug>/", views.cart_add, name="add"),
    path("actualizar/<int:item_id>/", views.cart_update, name="update"),
    path("eliminar/<int:item_id>/", views.cart_remove, name="remove"),
    path("checkout/", views.checkout, name="checkout"),
    path("pago/resultado/", views.payment_result, name="payment_result"),
    path(
        "pago/mercadopago/webhook/",
        views.mercadopago_webhook,
        name="mp_webhook",
    ),
]
