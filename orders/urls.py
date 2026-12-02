app_name = "orders"

# La app `orders` guarda pedidos, no atiende URLs: el checkout multi-producto
# vive en la app `cart` (/carrito/). El namespace se mantiene para que las
# plantillas y los `reverse()` antiguos no revienten.
urlpatterns: list = []
