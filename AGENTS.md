# fashion_glam_stylee — instrucciones del proyecto

Tienda en línea hecha con **Django 6.1.2** y **Django REST Framework**.
Módulo de settings: `core.settings`. Entorno virtual: `venv\`.
Base de datos de desarrollo: `db.sqlite3` (SQLite).

## Cómo ejecutar comandos

Usa siempre el Python del entorno virtual, no el del sistema:

    venv\Scripts\python.exe manage.py <comando>

Levantar el servidor local: `iniciar_tienda.bat`, o bien

    venv\Scripts\python.exe manage.py runserver

Rama principal: `main`.

## Verificación obligatoria

OpenCode V2 **no ejecuta servidores de lenguaje (LSP)** y por tanto no produce
diagnósticos en vivo tipo IDE. Los errores se detectan ejecutando los comandos
del propio proyecto. Antes de dar una tarea por terminada:

1. Chequeo del sistema y migraciones pendientes:

       venv\Scripts\python.exe manage.py check
       venv\Scripts\python.exe manage.py makemigrations --check --dry-run

2. Tests:

       venv\Scripts\python.exe manage.py test

3. Lint + seguridad (comandos disponibles tras la configuración):

       venv\Scripts\python.exe -m ruff check .
       venv\Scripts\python.exe -m ruff format --check .
       venv\Scripts\python.exe -m bandit -r catalog core orders tracking manage.py populate_db.py populate_real_images.py make_transparent.py -ll -ii

Comandos rápidos: `/check`, `/test` y `/lint`.

**Nota:** `ruff check . --fix` puede corregir parte del estilo, pero conviene
revisar los cambios antes de aplicarlos automáticamente.

## Arquitectura

- `core/` — proyecto Django (`settings.py`, `urls.py`, `wsgi.py`).
- `catalog/`, `orders/`, `tracking/` — apps locales.
- `templates/` — plantillas HTML. `static/` — estáticos. `media/` — archivos
  subidos por el usuario.
- `populate_db.py`, `populate_real_images.py`, `make_transparent.py` — scripts
  auxiliares.

## Convenciones

- Formatear Python con `ruff` (ahora habilitado). OpenCode puede formatear tras
  editar archivos (formatter activo).
- No edites `db.sqlite3` ni nada dentro de `venv/`.
- No modifiques migraciones ya aplicadas: crea migraciones nuevas.
- Mantén las prácticas de seguridad ya presentes (Argon2, throttling de DRF,
  cabeceras HSTS) y evita debilitarlas.
- No hagas `git push`, `manage.py migrate` ni `makemigrations` sin confirmación.
