"""Captura las pantallas del panel para el video explicativo.

Uso:
    venv\\Scripts\\python.exe video\\capture_panel.py
"""

from __future__ import annotations

import os
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

BASE = "http://localhost:8080"
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "captures"
OUT.mkdir(exist_ok=True)


def read_env() -> dict[str, str]:
    values: dict[str, str] = {}
    env_path = ROOT.parent / ".env"
    for raw in env_path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def goto(page: Page, path: str) -> None:
    page.goto(f"{BASE}{path}", wait_until="domcontentloaded", timeout=30_000)
    page.evaluate("async () => { if (document.fonts) await document.fonts.ready; }")
    page.wait_for_timeout(1_500)


def scroll_to_heading(page: Page, text: str) -> None:
    heading = page.locator("h2", has_text=text).first
    if heading.count():
        heading.scroll_into_view_if_needed()
        page.evaluate("window.scrollBy(0, -110)")
        page.wait_for_timeout(500)


def shot(page: Page, name: str, scroll: int = 0) -> None:
    if scroll:
        page.evaluate(f"window.scrollTo(0, {scroll})")
        page.wait_for_timeout(500)
    path = OUT / f"{name}.png"
    page.screenshot(path=str(path), full_page=False)
    info = page.evaluate(
        """() => ({
            title: document.title,
            h1: (document.querySelector('h1')?.innerText || '').trim(),
            height: document.documentElement.scrollHeight,
            width: document.documentElement.scrollWidth,
            rows: document.querySelectorAll('table tbody tr').length,
        })"""
    )
    print(f"{name:28} {info}")


def main() -> None:
    env = read_env()
    user = env.get("PANEL_ADMIN_USERNAME", "")
    password = env.get("PANEL_ADMIN_PASSWORD", "")
    if not user or not password:
        raise SystemExit("Faltan PANEL_ADMIN_USERNAME / PANEL_ADMIN_PASSWORD en .env")

    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="msedge",
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--hide-scrollbars"],
        )
        context = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            device_scale_factor=1,
            locale="es-CL",
        )
        page = context.new_page()
        print("Navegador iniciado", flush=True)
        goto(page, "/panel/login/")
        shot(page, "00_login")
        page.fill('input[name="username"]', user)
        page.fill('input[name="password"]', password)
        page.click('button[type="submit"]')
        page.wait_for_url(f"{BASE}/panel/", timeout=30_000)
        page.wait_for_timeout(1200)
        print("Sesión iniciada", flush=True)

        shot(page, "01_dashboard")

        goto(page, "/panel/productos/")
        shot(page, "02_productos")

        edit_link = page.locator('a[href*="/editar/"]').first
        if edit_link.count():
            href = edit_link.get_attribute("href")
            goto(page, href)
            shot(page, "03_producto_editar")
            shot(page, "03b_producto_editar_inventario", scroll=720)
        else:
            goto(page, "/panel/productos/nuevo/")
            shot(page, "03_producto_nuevo")

        goto(page, "/panel/categorias/")
        shot(page, "04_categorias")

        goto(page, "/panel/tallas/")
        shot(page, "05_tallas")

        goto(page, "/panel/pedidos/")
        shot(page, "06_pedidos")
        print("Pedidos (texto visible):")
        print(page.locator("body").inner_text()[:1200].replace("\n", " | "))

        goto(page, "/panel/contenido/")
        shot(page, "07_contenido")
        scroll_to_heading(page, "Barra de anuncio y portada")
        shot(page, "07b_contenido_portada")
        scroll_to_heading(page, "Contacto y redes")
        shot(page, "07c_contenido_contacto")
        scroll_to_heading(page, "Pie de página")
        shot(page, "07d_contenido_pie")

        goto(page, "/panel/menu/")
        shot(page, "08_menu")

        goto(page, "/panel/historias/")
        shot(page, "09_historias")

        goto(page, "/panel/historias/nueva/")
        shot(page, "09b_historia_nueva")

        goto(page, "/panel/resenas/")
        shot(page, "10_resenas")

        goto(page, "/panel/resenas/nueva/")
        shot(page, "10b_resena_nueva")

        goto(page, "/")
        shot(page, "11_portada_tienda")
        shot(page, "11b_portada_tienda_scroll", scroll=900)

        context.close()
        browser.close()


if __name__ == "__main__":
    os.environ.setdefault("PYTHONUTF8", "1")
    main()
