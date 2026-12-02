# Fashion Glam Stylee

**Fashion Glam Stylee** es una plataforma de comercio electrónico para tiendas de moda, ropa interior y lencería, construida con **Django 6.1.2**, **PostgreSQL 16** (SQLite en desarrollo local) y **Docker Compose**.

Está diseñada para que **cualquier persona pueda administrar su tienda sin saber programar** desde un **panel de mantenimiento propio** (`/panel/`), y para que **desarrolladores y equipos técnicos** cuenten con una arquitectura limpia, segura, probada y lista para desplegar en contenedores.

---

## Índice

1. [¿Para qué sirve este programa? (Nivel usuario y técnico)](#para-qué-sirve-este-programa-nivel-usuario-y-técnico)
2. [Demo explicada paso a paso](#demo-explicada-paso-a-paso)
3. [Estructura de carpetas y archivos](#estructura-de-carpetas-y-archivos)
4. [Base de datos: modelos y relaciones](#base-de-datos-modelos-y-relaciones)
5. [Arquitectura de despliegue y seguridad](#arquitectura-de-despliegue-y-seguridad)
6. [Inicio rápido (Docker Compose)](#inicio-rápido-docker-compose)
7. [Desarrollo local (sin Docker)](#desarrollo-local-sin-docker)
8. [Túnel temporal (Cloudflare) para demos](#túnel-temporal-cloudflare-para-demos)
9. [Integración con Mercado Pago](#integración-con-mercado-pago)
10. [Variables de entorno y paso a HTTPS](#variables-de-entorno-y-paso-a-https)
11. [Migrar datos de SQLite a PostgreSQL y respaldos](#migrar-datos-de-sqlite-a-postgresql-y-respaldos)
12. [Verificación, tests y mantenimiento](#verificación-tests-y-mantenimiento)

---

## ¿Para qué sirve este programa? (Nivel usuario y técnico)

### Para el dueño o administrador de la tienda (nivel usuario)

Permite lanzar y operar una tienda online completa sin tocar código ni depender del panel técnico nativo de Django:

- **Vender con inventario real por talla y color:** si solo quedan 2 unidades de la talla `M`, el cliente no puede comprar 3 y el stock se descuenta automáticamente al confirmar el pedido.
- **Cerrar ventas por WhatsApp o pago online:** funciona desde el primer día enviando un resumen automático del pedido al WhatsApp de la tienda; si se agregan credenciales de **Mercado Pago**, habilita pago con tarjeta/transferencia online.
- **Personalizar toda la tienda desde `/panel/`:** cambiar logo, portada (video o imagen), barra de anuncios, menú superior, pie de página, publicar historias del blog y mostrar reseñas de clientas.
- **Dar seguimiento a pedidos:** el cliente recibe un código único (por ejemplo `A1B2C3D4`) y puede consultar en `/tracking/` si su compra está *Recibida*, *En Preparación*, *Despachada* o *Entregada*.

### Para desarrolladores y DevOps (nivel técnico)

- **Backend monolítico modular en Django 6.1.2** dividido en 6 apps locales desacopladas (`catalog`, `cart`, `orders`, `tracking`, `panel`, `sitecontent`) + `core`.
- **Integridad transaccional:** el checkout usa `transaction.atomic()` junto con `select_for_update()` sobre `ProductVariant` para evitar sobreventa en compras concurrentes.
- **Seguridad aplicada por defecto:** `django-ratelimit` en login, checkout y seguimiento (con caché compartida en PostgreSQL para múltiples workers Gunicorn), validación de costos de envío siempre en servidor, verificación de firma HMAC SHA-256 en webhooks de Mercado Pago, `on_delete=PROTECT` en productos ya vendidos y contenedor ejecutándose con usuario sin privilegios (`app`).
- **Infraestructura reproducible:** `Dockerfile` multi-stage, `docker-compose.yml` con 4 servicios (`db`, `web`, `nginx`, `backup`), healthchecks reales (`/healthz/`), rotación de logs y copias de seguridad automáticas diarias.

---

## Demo explicada paso a paso

> Además de esta guía visual, el repositorio incluye un **video tutorial narrado de ~5 minutos** sobre el uso completo del panel en [`video/panel_fashion_glam_stylee.mp4`](video/panel_fashion_glam_stylee.mp4) junto con sus capítulos en [`video/panel_capitulos.txt`](video/panel_capitulos.txt).

### Parte 1: Recorrido del cliente (Tienda pública)

#### 1. Portada editorial (`/` — `catalog.views.home`)

Al entrar a la tienda, el cliente ve una barra de anuncios superior, la barra de navegación dinámica (con el logo y el contador de la bolsa), un *hero* de pantalla completa con video o imagen de portada, enlaces rápidos por categoría, los **8 productos activos más recientes**, las últimas **historias** publicadas y **reseñas** destacadas.

![Portada principal de Fashion Glam Stylee](video/captures/11_portada_tienda.png)

![Grilla de productos destacados en portada](video/captures/11b_portada_tienda_scroll.png)

#### 2. Colecciones y ficha de producto (`/catalog/coleccion/<slug>/` y `/catalog/producto/<slug>/`)

- **Colecciones:** filtran productos activos (`is_active=True`) pertenecientes a una categoría (`Mujer`, `Hombre`, `Lencería Premium`, etc.).
- **Ficha del producto:** muestra fotografía, marca, descripción, precio, selector de **talla disponible** (solo permite elegir variantes con `stock > 0`), productos relacionados de la misma categoría y reseñas asociadas al producto.

#### 3. Bolsa de compras persistente (`/carrito/`)

- Al pulsar **"Agregar a la bolsa"** (`POST /carrito/agregar/<slug>/`), Django crea o recupera un registro `Cart` en la base de datos identificado por un token UUID almacenado en la sesión (`request.session["cart_token"]`).
- En `/carrito/`, el cliente puede cambiar cantidades o **cambiar de talla sin salir de la bolsa** (`POST /carrito/actualizar/<item_id>/`).
- Cada vez que se abre la bolsa o el checkout, `_normalize_cart()` verifica el inventario real: si otra persona compró las últimas unidades mientras navegabas, la cantidad se ajusta automáticamente con un aviso claro al usuario.

#### 4. Checkout y cierre de venta (`/carrito/checkout/`)

1. El cliente ingresa nombre, email, teléfono y elige el método de entrega:
   - **Retiro en tienda** (`PICKUP`): \$0.
   - **Delivery en Santiago** (`SANTIAGO`): configurado en `SHIPPING_COST_SANTIAGO` (por defecto `$3.500` CLP).
   - **Envío a regiones** (`REGION`): configurado en `SHIPPING_COST_REGION` (por defecto `$5.000` CLP).
   *(El costo de envío siempre se calcula en el servidor; nunca se confía en valores enviados desde el navegador).*
2. El sistema abre una transacción atómica, bloquea las variantes (`select_for_update()`), valida nuevamente el stock, crea el `Order` y sus `OrderItem` (guardando una "foto" del precio, talla, color y SKU al momento de la compra), descuenta el stock y cierra el carrito (`checked_out_at`).
3. **Cierre del pago:**
   - **Modo WhatsApp (por defecto):** redirige a `https://wa.me/<WHATSAPP_NUMBER>?text=...` con el detalle de productos, total, código de seguimiento y dirección listos para enviar.
   - **Modo Mercado Pago:** si `MERCADOPAGO_ACCESS_TOKEN` está configurado y el cliente elige pago online, se crea una preferencia en la API de Checkout Pro, se redirige a Mercado Pago y el estado del pago (`PAID`, `PENDING`, `FAILED`, `REFUNDED`) se actualiza en `/carrito/pago/resultado/` y de forma asíncrona vía webhook.

#### 5. Seguimiento de pedido (`/tracking/`)

El cliente ingresa su **código de seguimiento** (ej. `8F3A19C2`) y su **email o teléfono** usado en la compra. Si coinciden, ve el estado actual del despacho (*Pedido Recibido* → *En Preparación* → *Despachado* → *Entregado*) y el detalle de su orden. La ruta está protegida con rate limiting (`RATELIMIT_TRACKING`, por defecto `20/m`) para evitar enumeración de códigos.

---

### Parte 2: Recorrido del administrador (`/panel/`)

El panel de mantenimiento propio está pensado para operar el negocio día a día sin entrar al `/admin/` técnico de Django. Solo permite el acceso a usuarios con `is_staff` o `is_superuser` (protegido contra fuerza bruta con `RATELIMIT_LOGIN`, por defecto `5/m`).

#### 1. Resumen de la tienda (`/panel/`)

Muestra de un vistazo total de productos (activos/inactivos), categorías, pedidos totales y pendientes, alertas de **variantes con stock bajo (`<= 5` unidades)** con acceso directo a *Reponer*, últimos pedidos y métricas de contenido.

![Dashboard del panel de mantenimiento](video/captures/01_dashboard.png)

#### 2. Gestión de productos, tallas e inventario (`/panel/productos/`, `/panel/tallas/`)

- Listado con buscador por nombre, marca, SKU o categoría y paginación de 20 registros.
- Formulario unificado para cargar datos comerciales, imagen, talla base, **stock general o desglose rápido por talla** (ej. `S=10, M=15, L=5`) y dimensiones/peso logístico (`weight_grams`, `length_cm`, `width_cm`, `height_cm`) pensados para cotización de envíos y futura sincronización con operadores externos.
- Regla de seguridad: si un producto ya aparece en algún pedido histórico (`OrderItem.product` con `on_delete=PROTECT`), el sistema **impide borrarlo** y sugiere desactivarlo (`is_active=False`).

![Listado de productos en el panel](video/captures/02_productos.png)

![Formulario de edición e inventario por tallas](video/captures/03b_producto_editar_inventario.png)

#### 3. Categorías, Pedidos y Contenido sin código

- **Categorías (`/panel/categorias/`):** creación y edición de colecciones; al intentar eliminar una categoría avisa cuántos productos se verían afectados en cascada.
- **Pedidos (`/panel/pedidos/`):** filtro por estado, vista de detalle con datos del comprador, líneas vendidas y transición de estado (`RECEIVED` → `PREPARING` → `DISPATCHED` → `DELIVERED`).
- **Contenido (`/panel/contenido/`):** formulario en 4 bloques (*Identidad*, *Barra de anuncio y portada*, *Contacto y redes*, *Pie de página*) para modificar logo, favicon, video/imagen hero, WhatsApp, Instagram y textos legales al instante.
- **Menús (`/panel/menu/`):** enlaces del menú superior (`header`) y del pie (`footer`) apuntando a una categoría, una historia o una URL externa. Si un menú queda vacío, la tienda muestra un menú de respaldo.
- **Historias y Reseñas (`/panel/historias/`, `/panel/resenas/`):** publicación de notas editoriales en `/historias/` y opiniones de clientes en portada y en la ficha del producto asociado.

---

## Estructura de carpetas y archivos

```text
fashion_glam_stylee/
├── core/                  # Configuración central del proyecto Django
│   ├── settings.py        # Variables de entorno, DB (SQLite/Postgres), caché, seguridad, DRF
│   ├── urls.py            # Enrutamiento raíz + rate limit en /admin/login/
│   ├── views.py           # Endpoint de salud /healthz/ (verifica conexión a BD)
│   ├── ratelimit.py       # Extractor de IP real (X-Real-IP desde nginx o REMOTE_ADDR)
│   ├── wsgi.py / asgi.py  # Puntos de entrada WSGI (Gunicorn) y ASGI
│
├── catalog/               # Catálogo de productos, categorías, tallas y variantes
│   ├── models.py          # Category, SizeAttribute, Product, ProductVariant
│   ├── validators.py      # Validación de SKU sin espacios ni símbolos raros
│   ├── views.py           # Portada (home), colección por categoría y ficha de producto
│   ├── urls.py            # /catalog/coleccion/<slug>/ y /catalog/producto/<slug>/
│   ├── migrations/        # 0001..0005 (incluye variantes y campos logísticos)
│
├── cart/                  # Bolsa de compras persistida en BD y checkout multi-producto
│   ├── models.py          # Cart (token UUID) y CartItem (por variante)
│   ├── cart.py            # Lógica de sesión, fallback de tallas y cierre de carrito
│   ├── shipping.py        # Reglas y costos de envío calculados siempre en servidor
│   ├── context_processors.py # Inyecta contador de la bolsa en todas las plantillas
│   ├── views.py           # Carrito, checkout atómico, retorno y webhook Mercado Pago
│   ├── urls.py            # /carrito/...
│
├── orders/                # Pedidos históricos e integraciones de cierre
│   ├── models.py          # Order (UUID + tracking_code) y OrderItem (snapshot de compra)
│   ├── whatsapp.py        # Generador de mensaje formateado y enlace https://wa.me/...
│   ├── mercadopago.py     # Cliente HTTP stdlib (Checkout Pro + verificación HMAC)
│   ├── urls.py            # Namespace reservado (el checkout vive en /carrito/)
│
├── tracking/              # Consulta pública de estado de pedido
│   ├── views.py           # Búsqueda por tracking_code + verificación email/teléfono + ratelimit
│   ├── urls.py            # /tracking/
│   └── models.py          # Sin modelos propios (consulta orders.Order)
│
├── panel/                 # Panel de mantenimiento administrativo propio (/panel/)
│   ├── views.py           # Dashboard, CRUD de catálogo/tallas/contenido/menú y gestión de pedidos
│   ├── forms.py           # Formularios estilizados y parser de stock por talla (S=10, M=15)
│   ├── urls.py            # Rutas /panel/... con login rate-limited
│   └── management/commands/create_admin.py # Comando idempotente para crear/actualizar admin
│
├── sitecontent/           # CMS ligero para editar la tienda sin tocar código
│   ├── models.py          # SiteSettings (singleton pk=1), MenuItem, Story, Review
│   ├── forms.py           # Formularios y agrupación en secciones del panel
│   ├── context_processors.py # Inyecta site_settings y menús en todas las plantillas
│   ├── views.py           # Vistas públicas de /historias/ y /resenas/
│   └── migrations/        # 0001..0002 (crea configuración y enlaces iniciales por defecto)
│
├── templates/             # Plantillas HTML (Tailwind CSS vía CDN)
│   ├── base.html          # Layout público (barra de anuncio, navbar, footer)
│   ├── home.html          # Portada pública
│   ├── 403_csrf.html      # Página amigable si expira o falla el token CSRF
│   ├── catalog/           # Listado de colección y ficha de producto
│   ├── cart/              # Bolsa, formulario de checkout y resultado de pago
│   ├── tracking/          # Buscador de seguimiento de pedidos
│   ├── sitecontent/       # Listado y detalle de historias, listado de reseñas
│   └── panel/             # Plantillas completas del panel de administración (/panel/)
│
├── static/                # Activos estáticos versionados
│   └── img/               # logo.png y hero_video.mp4 de respaldo
│
├── media/                 # Archivos subidos (fotos de productos de ejemplo en media/products/)
│
├── docker/                # Configuración del stack de producción en contenedores
│   ├── entrypoint.sh      # Espera Postgres, collectstatic, migrate, cachetable, create_admin
│   ├── gunicorn.conf.py   # Workers gthread, timeouts, max_requests y logs a stdout
│   ├── nginx.conf         # Reverse proxy, servicio de /static/ y /media/, IP real Cloudflare
│   ├── backup.sh          # Dump comprimido de Postgres + tar.gz de media con rotación
│   ├── backup-loop.sh     # Bucle periódico del servicio backup
│   └── backup-healthcheck.sh # Verifica que exista un respaldo reciente
│
├── video/                 # Scripts y recursos del video demo del panel
│   ├── capture_panel.py   # Captura automatizada de pantallas del panel con Playwright
│   ├── build_video.py     # Generador de narración TTS + video MP4 + subtítulos SRT
│   ├── analyze.py         # Verificación visual de brillo y bordes de las capturas
│   ├── captures/          # Capturas PNG usadas en la demo y el video
│   ├── panel_fashion_glam_stylee.mp4 # Video tutorial narrado completo
│   ├── panel_fashion_glam_stylee.srt # Subtítulos del tutorial
│   └── panel_capitulos.txt           # Marcas de tiempo por sección
│
├── .github/workflows/
│   └── django.yml         # Pipeline CI: Python 3.12, Bandit (SAST) y tests con coverage
│
├── Dockerfile             # Imagen multi-stage Python 3.12-slim con usuario no-root `app`
├── docker-compose.yml     # Orquestación de db, web, nginx y backup
├── .env.example           # Plantilla documentada de variables de entorno
├── requirements.txt       # Dependencias fijadas (Django 6.1.2, DRF, Gunicorn, psycopg, etc.)
├── ruff.toml              # Reglas de lint y formateo Python
├── AGENTS.md              # Convenciones de desarrollo y verificación obligatoria
├── iniciar_tienda.bat     # Arranque rápido en Windows (crea venv e inicia runserver)
├── iniciar_tunel.bat      # Arranque rápido del túnel temporal Cloudflare hacia :8080
├── populate_db.py         # Script auxiliar para poblar datos iniciales de prueba
├── populate_real_images.py # Script auxiliar para cargar catálogo con imágenes reales
└── make_transparent.py    # Utilidad Pillow para quitar fondo blanco del logo
```

---

## Base de datos: modelos y relaciones

El proyecto soporta **SQLite** (`db.sqlite3`) para desarrollo local y **PostgreSQL 16** en Docker Compose (`DB_ENGINE=postgres`). La selección ocurre automáticamente en [`core/settings.py`](core/settings.py).

### Diagrama Entidad–Relación (ER)

```mermaid
erDiagram
    Category ||--o{ Product : "contiene"
    SizeAttribute ||--o{ Product : "talla base (SET_NULL)"
    Product ||--o{ ProductVariant : "tiene variantes"
    SizeAttribute ||--o{ ProductVariant : "define talla (PROTECT)"
    Cart ||--o{ CartItem : "contiene"
    ProductVariant ||--o{ CartItem : "agregada en bolsa"
    Order ||--o{ OrderItem : "contiene"
    Product ||--o{ OrderItem : "protegido (PROTECT)"
    ProductVariant ||--o{ OrderItem : "snapshot (SET_NULL)"
    Category ||--o{ MenuItem : "enlazada en menú"
    Story ||--o{ MenuItem : "enlazada en menú"
    Product ||--o{ Review : "reseñas asociadas"
```

### Detalle de tablas por aplicación

#### 1. App `catalog` — Catálogo e inventario

| Tabla / Modelo | Qué guarda (nivel usuario) | Claves y reglas técnicas |
| -------------- | -------------------------- | ------------------------ |
| **`Category`** | Colecciones de la tienda (*Mujer*, *Hombre*, *Lencería Premium*). | `name`, `slug` (único). |
| **`SizeAttribute`** | Catálogo flexible de tallas (`S`, `M`, `L`, `32`, `Única`...). | `code` (único), `label`, `position` (orden visual). |
| **`Product`** | Ficha comercial del producto, foto, marca, precio y dimensiones de despacho. | FK `category` (`CASCADE`), `slug` y `sku` únicos (`validate_sku`), `weight_grams`, `length_cm`, `width_cm`, `height_cm`. Propiedad calculada `stock` = suma de variantes. |
| **`ProductVariant`** | Stock real por combinación **Producto + Talla + Color**. | `UniqueConstraint(product, size, color)`, `sku` propio opcional, `stock` entero positivo, `is_active`. |

#### 2. App `cart` — Carrito persistente

| Tabla / Modelo | Qué guarda (nivel usuario) | Claves y reglas técnicas |
| -------------- | -------------------------- | ------------------------ |
| **`Cart`** | Bolsa de compras anónima sin exigir registro previo al cliente. | `token` (`UUIDField` único en sesión), `created_at`, `updated_at`, `checked_out_at` (permite analizar carritos abandonados). |
| **`CartItem`** | Productos y tallas dentro de una bolsa. | FK `cart` (`CASCADE`), FK `variant` (`ProductVariant`), `UniqueConstraint(cart, variant)`, `quantity`. |

#### 3. App `orders` — Pedidos y trazabilidad comercial

| Tabla / Modelo | Qué guarda (nivel usuario) | Claves y reglas técnicas |
| -------------- | -------------------------- | ------------------------ |
| **`Order`** | Cada compra confirmada con datos de contacto, despacho, pago y seguimiento. | PK `UUID`, `tracking_code` (8 caracteres hex autogenerados), `status` (`RECEIVED`, `PREPARING`, `DISPATCHED`, `DELIVERED`), `shipping_method` (`PICKUP`, `SANTIAGO`, `REGION`), `payment_method` (`WHATSAPP`, `MERCADOPAGO`), `payment_status` (`PENDING`, `PAID`, `FAILED`, `REFUNDED`), `channel` (`WEB`, `MERCADOLIBRE`, `OTHER`), `external_id` único. Propiedades calculadas `items_total` y `total` (evitan desincronización). |
| **`OrderItem`** | Líneas vendidas de un pedido, conservando el precio y talla históricos. | FK `order` (`CASCADE`), FK `product` (`PROTECT` — impide borrar productos vendidos), FK `variant` (`SET_NULL`), snapshot textual: `size_label`, `color_label`, `variant_sku`, `price`, `quantity`. Propiedad `subtotal`. |

#### 4. App `sitecontent` — Contenido editable (CMS)

| Tabla / Modelo | Qué guarda (nivel usuario) | Claves y reglas técnicas |
| -------------- | -------------------------- | ------------------------ |
| **`SiteSettings`** | Configuración visual global (nombre, logo, portada, WhatsApp, pie de página). | Patrón **Singleton** (`pk = 1`, `SiteSettings.load()`). Se inicializa automáticamente en la migración `0002_seed_site_content`. |
| **`MenuItem`** | Enlaces del menú superior (`header`) y pie (`footer`). | Enlaza a `category`, `story` o `url` manual; ordenable por `position`. |
| **`Story`** | Artículos o notas editoriales de la tienda. | `title`, `slug` autogenerado único, `excerpt`, `body`, `cover_image`, `is_published`, `published_at`. |
| **`Review`** | Opiniones de clientas con calificación de 1 a 5 estrellas. | `author_name`, `author_location`, `rating` (1–5), `text`, `photo`, FK opcional a `catalog.Product`, `is_featured`. |

#### 5. Apps `panel`, `tracking` y tablas del sistema

- **`panel` y `tracking`:** no definen tablas propias (`tracking/models.py` está vacío). Operan sobre `orders`, `catalog`, `sitecontent` y `django.contrib.auth.models.User`.
- **`shared_cache`:** cuando `CACHE_BACKEND=db` (activo en Docker), el entrypoint ejecuta `manage.py createcachetable` para compartir el conteo de `django-ratelimit` entre todos los workers de Gunicorn.

---

## Arquitectura de despliegue y seguridad

```text
Navegador / Cliente
   │  Puerto :8080 (HTTP_PORT)
   ▼
nginx (nginx:1.27-alpine)
   ├──► /static/  ──► volumen static_data (solo lectura)
   ├──► /media/   ──► volumen media_data  (solo lectura)
   └──► /         ──► web:8000 (Gunicorn gthread, usuario no-root `app`)
                           │
                           └──► db:5432 (PostgreSQL 16, volumen postgres_data)

backup (postgres:16-alpine)
   └──► pg_dump + tar.gz de media_data ──► volumen backups_data (retención 7 días)
```

| Servicio | Imagen / Origen | Responsabilidad |
| -------- | --------------- | --------------- |
| `nginx` | `nginx:1.27-alpine` | Reverse proxy, entrega directa de estáticos/media, cabeceras `X-Real-IP` y `X-Content-Type-Options`. |
| `web` | Build local (`Dockerfile`) | Django 6.1.2 + Gunicorn (`3` workers × `4` threads por defecto) con healthcheck `/healthz/`. |
| `db` | `postgres:16-alpine` | Motor PostgreSQL 16 con `pg_isready` healthcheck y almacenamiento persistente. |
| `backup` | `postgres:16-alpine` | Respaldos automáticos periódicos de BD y carpeta `media/` con escritura atómica `.tmp` y retención configurable. |

Todos los servicios usan `restart: unless-stopped`, `healthcheck`, límites de CPU/RAM (`deploy.resources.limits`) y rotación de logs (`10m` × 3 archivos).

---

## Inicio rápido (Docker Compose)

Requisitos: **Docker Desktop** en ejecución.

```powershell
# 1. Crear el archivo de configuración a partir de la plantilla
copy .env.example .env

# 2. Editar .env y cambiar como mínimo:
#    POSTGRES_PASSWORD, PANEL_ADMIN_PASSWORD, DJANGO_SECRET_KEY

# 3. Construir imágenes y levantar el stack completo
docker compose up -d --build

# 4. Verificar que los servicios estén saludables ("healthy")
docker compose ps
```

Accesos locales:

- **Tienda pública:** <http://localhost:8080/>
- **Panel de mantenimiento:** <http://localhost:8080/panel/>
- **Seguimiento de pedidos:** <http://localhost:8080/tracking/>
- **Healthcheck:** <http://localhost:8080/healthz/>

La cuenta administradora del panel se crea o actualiza automáticamente en cada arranque de `web` usando `PANEL_ADMIN_USERNAME` y `PANEL_ADMIN_PASSWORD` del archivo `.env` (la contraseña debe tener **al menos 8 caracteres**).

### Operación diaria con Docker

```powershell
docker compose down          # Detiene y elimina contenedores (conserva volúmenes y datos)
docker compose up -d         # Vuelve a levantar sin reconstruir
docker compose logs -f web   # Logs en vivo de Django/Gunicorn
docker compose ps            # Estado y healthchecks
```

> [!WARNING]
> `docker compose down -v` **elimina todos los volúmenes** (`postgres_data`, `static_data`, `media_data`, `backups_data`). Úsalo únicamente si deseas borrar la base de datos e imágenes y empezar desde cero.

---

## Desarrollo local (sin Docker)

Ideal para programar, correr tests o probar rápidamente en Windows usando SQLite (`db.sqlite3`).

### Opción A: Script automático en Windows

Haz doble clic en [`iniciar_tienda.bat`](iniciar_tienda.bat) o ejecútalo desde la terminal: crea `venv\` si no existe, instala `requirements.txt`, abre el navegador en `http://127.0.0.1:8000` y levanta `runserver`.

### Opción B: Manual paso a paso

```powershell
# 1. Crear y activar entorno virtual (si aún no existe)
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Aplicar migraciones en SQLite y crear usuario del panel
venv\Scripts\python.exe manage.py migrate
venv\Scripts\python.exe manage.py create_admin --username admin --password miclaveSegura123

# 3. (Opcional) Cargar catálogo de ejemplo con imágenes reales
venv\Scripts\python.exe populate_real_images.py

# 4. Iniciar servidor de desarrollo
venv\Scripts\python.exe manage.py runserver
```

> En local `DB_ENGINE` queda en `sqlite` y `DJANGO_DEBUG=true` permite que `runserver` sirva `/static/` y `/media/`. Dentro de Docker, `docker-compose.yml` fuerza `DB_ENGINE=postgres` y `DJANGO_DEBUG=false`.

---

## Túnel temporal (Cloudflare) para demos

Sirve para mostrar la tienda desde otro dispositivo, probar en móvil o recibir webhooks de Mercado Pago sin abrir puertos en tu router. La URL es **efímera** (cambia cada vez que reinicias el túnel).

1. Mantén la tienda levantada en <http://localhost:8080/>.
2. Ejecuta `iniciar_tunel.bat` (usa `tools\cloudflared.exe`; si falta, descárgalo desde [Cloudflare Releases](https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe) y guárdalo como `tools\cloudflared.exe`).
3. Copia la URL `https://...trycloudflare.com` que imprime en consola.
4. Habilita el dominio del túnel en `.env`:

```dotenv
DJANGO_DEBUG=false
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,.trycloudflare.com
DJANGO_CSRF_TRUSTED_ORIGINS=http://localhost:8080,http://127.0.0.1:8080,https://*.trycloudflare.com
```

5. Aplica los cambios: `docker compose up -d web`.

> [!IMPORTANT]
> Cualquier persona con esa URL podrá visitar tu tienda. Antes de compartirla, define una `PANEL_ADMIN_PASSWORD` fuerte. Si pruebas Mercado Pago a través del túnel, actualiza también `DJANGO_SITE_URL` con la URL pública generada y reinicia `web`.

---

## Integración con Mercado Pago

La integración con **Mercado Pago Checkout Pro** viene lista y desactivada por defecto: mientras `MERCADOPAGO_ACCESS_TOKEN` esté vacío, el checkout dirige todos los pedidos a WhatsApp.

Para activarla:

1. Crea tu aplicación en <https://www.mercadopago.cl/developers>.
2. Copia tu *Access Token* en `MERCADOPAGO_ACCESS_TOKEN` dentro de `.env`.
3. Configura `DJANGO_SITE_URL` con la URL pública HTTPS del sitio (Mercado Pago no puede alcanzar `localhost`).
4. Configura el webhook en Mercado Pago apuntando a `https://TU-DOMINIO/carrito/pago/mercadopago/webhook/` y guarda el secreto en `MERCADOPAGO_WEBHOOK_SECRET` (se valida firma `x-signature` con HMAC SHA-256).
5. Reinicia el servicio web: `docker compose up -d --build`.

El webhook es **idempotente**: si Mercado Pago reenvía la misma notificación, el pedido no se duplica y actualiza `payment_status` (`approved → PAID`, `rejected/cancelled → FAILED`, `refunded/charged_back → REFUNDED`).

---

## Variables de entorno y paso a HTTPS

Todas las variables están documentadas en [`.env.example`](.env.example). Resumen de las principales:

| Variable | Propósito |
| -------- | --------- |
| `DJANGO_SECRET_KEY` | Clave criptográfica de Django (obligatoria en producción). |
| `DJANGO_DEBUG` | `true` en local; `docker-compose.yml` fuerza `false` en contenedor. |
| `DJANGO_ALLOWED_HOSTS` | Lista separada por comas de hosts válidos. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Orígenes permitidos para formularios (con `http://` o `https://`). |
| `WHATSAPP_NUMBER` | Número receptor de pedidos (formato internacional sin `+`, ej. `56912345678`). |
| `SHIPPING_COST_SANTIAGO` / `SHIPPING_COST_REGION` | Tarifas de despacho en CLP calculadas en el servidor (`3500` / `5000` por defecto). |
| `DJANGO_SITE_URL` | URL pública base usada para `back_urls` y webhook de Mercado Pago. |
| `MERCADOPAGO_*` | `ACCESS_TOKEN`, `PUBLIC_KEY`, `WEBHOOK_SECRET` y `TIMEOUT`. |
| `POSTGRES_*` | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`. |
| `PANEL_ADMIN_*` | `USERNAME`, `PASSWORD` (mínimo 8 caracteres) y `EMAIL` del panel `/panel/`. |
| `RATELIMIT_*` | Límites por IP: `RATELIMIT_LOGIN` (`5/m`), `RATELIMIT_CHECKOUT` (`10/m`), `RATELIMIT_TRACKING` (`20/m`). |
| `BACKUP_*` | `BACKUP_INTERVAL_SECONDS` (`86400`) y `BACKUP_RETENTION_DAYS` (`7`). |
| `HTTP_PORT` / `GUNICORN_*` | Puerto publicado por nginx (`8080`) y ajuste de workers/threads/timeout. |

### Checklist al publicar en dominio real con HTTPS

Cuando tengas un proxy TLS/HTTPS delante (Caddy, Traefik, Cloudflare o nginx con certificados), activa estas banderas en `.env` y ejecuta `docker compose up -d`:

```dotenv
DJANGO_CSRF_TRUSTED_ORIGINS=https://tudominio.cl,https://www.tudominio.cl
DJANGO_SECURE_SSL_REDIRECT=true
DJANGO_SESSION_COOKIE_SECURE=true
DJANGO_CSRF_COOKIE_SECURE=true
DJANGO_SECURE_HSTS_SECONDS=31536000
```

---

## Migrar datos de SQLite a PostgreSQL y respaldos

### Pasar catálogo y pedidos existentes de SQLite (`db.sqlite3`) a Docker (PostgreSQL)

```powershell
# 1. Exportar desde SQLite en el host
venv\Scripts\python.exe manage.py dumpdata `
  --exclude auth.permission --exclude contenttypes `
  --indent 2 -o backup.json

# 2. Levantar el stack en Docker
docker compose up -d --build

# 3. Copiar e importar dentro del contenedor web
docker compose cp backup.json web:/app/backup.json
docker compose exec web python manage.py loaddata /app/backup.json

# 4. Asegurar cuenta del panel y copiar imágenes subidas
docker compose exec web python manage.py create_admin
docker compose cp .\media\. web:/app/media/
```

### Copias de seguridad manuales (además del servicio automático `backup`)

```powershell
# Backup manual de PostgreSQL
docker compose exec db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > backup_$(Get-Date -Format yyyyMMdd).sql

# Restaurar PostgreSQL desde archivo SQL
Get-Content backup_20260101.sql | docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"'

# Backup manual del volumen de imágenes (media_data)
docker run --rm -v fashion_glam_stylee_media_data:/data -v ${PWD}:/backup alpine `
  tar czf /backup/media_backup.tar.gz -C /data .
```

*(Confirma el nombre exacto de tus volúmenes con `docker volume ls`).*

---

## Verificación, tests y mantenimiento

Antes de hacer cambios o subir commits al repositorio, ejecuta la batería completa de validación local:

```powershell
# 1. Chequeo de Django y migraciones pendientes
venv\Scripts\python.exe manage.py check
venv\Scripts\python.exe manage.py makemigrations --check --dry-run

# 2. Suite completa de pruebas automatizadas (79 tests)
venv\Scripts\python.exe manage.py test

# 3. Linter, formato y análisis estático de seguridad (SAST)
venv\Scripts\python.exe -m ruff check .
venv\Scripts\python.exe -m ruff format --check .
venv\Scripts\python.exe -m bandit -r catalog core orders tracking cart panel sitecontent manage.py populate_db.py populate_real_images.py make_transparent.py -ll -ii
```

Comandos útiles en contenedor:

```powershell
docker compose exec web python manage.py shell
docker compose exec web python manage.py create_admin
curl http://localhost:8080/healthz/
```
