"""Genera el video explicativo del panel de Fashion Glam Stylee.

Requiere:
    venv\\Scripts\\python.exe -m pip install edge-tts playwright
    tools\\ffmpeg\\...\\bin\\ffmpeg.exe

Uso:
    venv\\Scripts\\python.exe video\\build_video.py

El resultado queda en video\\panel_fashion_glam_stylee.mp4
"""

from __future__ import annotations

import asyncio
import shutil
import subprocess
import textwrap
from dataclasses import dataclass
from pathlib import Path

import edge_tts
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
CAPTURES = ROOT / "captures"
AUDIO = ROOT / "audio"
SEGMENTS = ROOT / "segments"
CARDS = ROOT / "cards"
OVERLAYS = ROOT / "overlays"

for folder in (AUDIO, SEGMENTS, CARDS, OVERLAYS):
    folder.mkdir(exist_ok=True)

W, H = 1920, 1080
FPS = 30
VOICE = "es-CL-CatalinaNeural"
RATE = "-5%"

GOLD = (176, 141, 87)
CREAM = (245, 241, 234)
INK = (8, 8, 8)
MUTED = (205, 205, 205)

FONT_SERIF = Path(r"C:\Windows\Fonts\georgia.ttf")
FONT_SERIF_BOLD = Path(r"C:\Windows\Fonts\georgiab.ttf")
FONT_SANS = Path(r"C:\Windows\Fonts\segoeui.ttf")
FONT_SANS_BOLD = Path(r"C:\Windows\Fonts\segoeuib.ttf")
FONT_SANS_LIGHT = Path(r"C:\Windows\Fonts\segoeuil.ttf")


def find_ffmpeg() -> tuple[Path, Path]:
    candidates = list((PROJECT / "tools" / "ffmpeg").glob("**/bin/ffmpeg.exe"))
    if not candidates:
        which = shutil.which("ffmpeg")
        if not which:
            raise SystemExit("No se encontró ffmpeg. Descárgalo en tools\\ffmpeg.")
        ffmpeg = Path(which)
    else:
        ffmpeg = candidates[0]
    ffprobe = ffmpeg.with_name("ffprobe.exe")
    if not ffprobe.exists():
        ffprobe = Path(shutil.which("ffprobe") or "")
    if not ffprobe.exists():
        raise SystemExit("No se encontró ffprobe.")
    return ffmpeg, ffprobe


FFMPEG, FFPROBE = find_ffmpeg()


@dataclass
class Section:
    key: str
    title: str
    subtitle: str
    narration: str
    image: str | None = None
    card: str | None = None  # "intro" | "outro"
    card_kicker: str = ""
    card_title: str = ""
    card_subtitle: str = ""
    chapter: int = 0


SECTIONS: list[Section] = [
    Section(
        key="intro",
        title="",
        subtitle="",
        narration=(
            "Bienvenida a Fashion Glam Stylee. En este video te muestro cómo usar el "
            "panel de mantenimiento para gestionar tu tienda: productos, pedidos, "
            "contenido, historias y reseñas. Es tu centro de control, sin tocar código."
        ),
        image="11_portada_tienda.png",
        card="intro",
        card_kicker="FASHION GLAM STYLEE",
        card_title="Panel de mantenimiento",
        card_subtitle="Guía rápida para gestionar tu tienda",
    ),
    Section(
        key="acceso",
        title="Acceso al panel",
        subtitle="Tu usuario y contraseña son personales.",
        narration=(
            "Para entrar, abre la dirección de tu tienda seguida de barra panel. "
            "Ingresa tu usuario y contraseña, y pulsa Entrar. El acceso es personal: "
            "no compartas tus credenciales."
        ),
        image="00_login.png",
        chapter=1,
    ),
    Section(
        key="dashboard",
        title="Resumen de la tienda",
        subtitle="Productos, pedidos y stock bajo, de un vistazo.",
        narration=(
            "Al iniciar sesión llegas al resumen. Aquí ves cuántos productos tienes, "
            "cuántos están activos, el total de categorías, los pedidos pendientes y "
            "las variantes con stock bajo. Más abajo aparecen los pedidos recientes y "
            "los accesos al contenido editable."
        ),
        image="01_dashboard.png",
        chapter=2,
    ),
    Section(
        key="productos",
        title="Productos",
        subtitle="Busca, crea y administra todo tu catálogo.",
        narration=(
            "En Productos está tu catálogo completo. Puedes buscar por nombre, marca, "
            "código interno o categoría, y usar Nuevo producto para crear uno. En cada "
            "fila ves la categoría, el precio, el stock total, las tallas y si está "
            "activo. Desde aquí puedes ver la ficha pública, editar o eliminar."
        ),
        image="02_productos.png",
        chapter=3,
    ),
    Section(
        key="producto_datos",
        title="Editar un producto",
        subtitle="Datos, precio, imagen y visibilidad.",
        narration=(
            "Al editar un producto cambias sus datos principales: nombre, categoría, "
            "código interno, marca, descripción, precio, imagen, género y visibilidad. "
            "Los cambios se guardan con el botón Guardar y se reflejan en la tienda."
        ),
        image="03_producto_editar.png",
        chapter=4,
    ),
    Section(
        key="producto_stock",
        title="Tallas y stock",
        subtitle="Una variante por talla, con su propio inventario.",
        narration=(
            "Más abajo administras las tallas y el stock por talla, por ejemplo S "
            "igual a diez y M igual a quince. También puedes cargar color, material, "
            "peso y medidas para calcular el despacho. Si falta una talla, la creas "
            "en Tallas y queda disponible aquí."
        ),
        image="03b_producto_editar_inventario.png",
        chapter=5,
    ),
    Section(
        key="categorias",
        title="Categorías",
        subtitle="Organiza las colecciones de la tienda.",
        narration=(
            "En Categorías organizas las colecciones que aparecen en la tienda. Cada "
            "categoría muestra su dirección y cuántos productos tiene. Puedes crear, "
            "editar o eliminar categorías en cualquier momento."
        ),
        image="04_categorias.png",
        chapter=6,
    ),
    Section(
        key="tallas",
        title="Tallas",
        subtitle="La base del inventario por variante.",
        narration=(
            "En Tallas defines la base del inventario: cada talla genera una variante "
            "con su propio stock. Si necesitas una talla nueva, la creas aquí y queda "
            "disponible al editar tus productos."
        ),
        image="05_tallas.png",
        chapter=7,
    ),
    Section(
        key="pedidos",
        title="Pedidos",
        subtitle="Del pedido recibido a la entrega.",
        narration=(
            "En Pedidos verás todas las compras con el cliente, el código de "
            "seguimiento, el estado, el total y la fecha. Al principio puede estar "
            "vacío; cuando recibas tu primer pedido aparecerá aquí. Puedes filtrar por "
            "estado y abrir cada pedido para ver los productos, la entrega y el pago."
        ),
        image="06_pedidos.png",
        chapter=8,
    ),
    Section(
        key="contenido_identidad",
        title="Contenido del sitio",
        subtitle="Logo, identidad y descripción para Google.",
        narration=(
            "En Contenido del sitio está la identidad de la tienda. En Identidad "
            "cambias el nombre, el logo, el favicon y la descripción para Google. "
            "El logo se usa en la cabecera y en el pie de página."
        ),
        image="07_contenido.png",
        chapter=9,
    ),
    Section(
        key="contenido_portada",
        title="Portada y anuncios",
        subtitle="El mensaje y la imagen principal.",
        narration=(
            "En Barra de anuncio y portada editas el mensaje superior, el título, el "
            "subtítulo, el video o la imagen principal y los textos de los botones. Es "
            "lo primero que ve quien entra a la tienda."
        ),
        image="07b_contenido_portada.png",
        chapter=10,
    ),
    Section(
        key="contenido_contacto",
        title="Contacto y redes",
        subtitle="WhatsApp, Instagram y correo.",
        narration=(
            "En Contacto y redes actualizas el WhatsApp, Instagram y correo. Estos "
            "datos alimentan los botones de contacto y el pie de página."
        ),
        image="07c_contenido_contacto.png",
        chapter=11,
    ),
    Section(
        key="contenido_pie",
        title="Pie de página",
        subtitle="Textos de confianza, pagos y envíos.",
        narration=(
            "En Pie de página editas los textos de confianza, pagos, envíos y "
            "copyright. Todo se guarda con el botón Guardar cambios."
        ),
        image="07d_contenido_pie.png",
        chapter=12,
    ),
    Section(
        key="menu",
        title="Menús",
        subtitle="Enlaces del menú superior y del pie.",
        narration=(
            "En Menús administras los enlaces del menú superior y del pie. Puedes "
            "enlazar una categoría, una historia publicada o un enlace manual, definir "
            "la ubicación, el orden y si el enlace es visible. Así la navegación se "
            "adapta a tu catálogo sin tocar plantillas."
        ),
        image="08_menu.png",
        chapter=13,
    ),
    Section(
        key="historias",
        title="Historias",
        subtitle="Contenido editorial para tu comunidad.",
        narration=(
            "En Historias publicas contenido editorial: título, resumen, texto, imagen "
            "de portada, autor y fecha. Si marcas Publicada, la historia aparece en la "
            "portada y en la sección Historias de la tienda."
        ),
        image="09_historias.png",
        chapter=14,
    ),
    Section(
        key="historia_nueva",
        title="Nueva historia",
        subtitle="Título, texto, imagen y publicación.",
        narration=(
            "Para crear una historia completa el título, el resumen y el texto. Puedes "
            "subir una imagen de portada y elegir la fecha. Si dejas la dirección "
            "vacía, se genera automáticamente desde el título."
        ),
        image="09b_historia_nueva.png",
        chapter=15,
    ),
    Section(
        key="resenas",
        title="Reseñas",
        subtitle="La opinión de tus clientes.",
        narration=(
            "En Reseñas registras la opinión de tus clientes: nombre, ubicación, "
            "estrellas, texto y foto. Puedes asociarla a un producto para que "
            "aparezca en su ficha y marcarla como destacada para que salga primero "
            "en la portada."
        ),
        image="10_resenas.png",
        chapter=16,
    ),
    Section(
        key="resena_nueva",
        title="Nueva reseña",
        subtitle="Estrellas, texto y producto asociado.",
        narration=(
            "Al crear una reseña eliges las estrellas y escribes el comentario. Si "
            "seleccionas un producto, la reseña también se muestra en su ficha. Las "
            "reseñas destacadas tienen prioridad en la portada."
        ),
        image="10b_resena_nueva.png",
        chapter=17,
    ),
    Section(
        key="tienda",
        title="Ver tienda",
        subtitle="Revisa el resultado de tus cambios.",
        narration=(
            "Todo lo que edites se refleja en la tienda. Usa Ver tienda para revisar "
            "el resultado. Recuerda guardar los cambios y cerrar sesión al terminar."
        ),
        image="11_portada_tienda.png",
        chapter=18,
    ),
    Section(
        key="outro",
        title="",
        subtitle="",
        narration=(
            "Con este panel puedes mantener Fashion Glam Stylee actualizada sin "
            "depender de un programador. Si tienes dudas, revisa esta guía o contacta "
            "a soporte."
        ),
        image="11b_portada_tienda_scroll.png",
        card="outro",
        card_kicker="FASHION GLAM STYLEE",
        card_title="Tu tienda, siempre al día",
        card_subtitle="Gestiona productos, pedidos y contenido desde un solo lugar.",
    ),
]

TOTAL_CHAPTERS = max(s.chapter for s in SECTIONS)


def font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size=size)


def text_width(draw: ImageDraw.ImageDraw, text: str, f: ImageFont.FreeTypeFont) -> int:
    box = draw.textbbox((0, 0), text, font=f)
    return box[2] - box[0]


def wrap(
    draw: ImageDraw.ImageDraw,
    text: str,
    f: ImageFont.FreeTypeFont,
    max_width: int,
) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        test = f"{current} {word}".strip()
        if text_width(draw, test, f) <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def cover(path: Path, size: tuple[int, int]) -> Image.Image:
    img = Image.open(path).convert("RGB")
    src_ratio = img.width / img.height
    dst_ratio = size[0] / size[1]
    if src_ratio > dst_ratio:
        new_h = size[1]
        new_w = int(new_h * src_ratio)
    else:
        new_w = size[0]
        new_h = int(new_w / src_ratio)
    img = img.resize((new_w, new_h), Image.LANCZOS)
    left = (new_w - size[0]) // 2
    top = (new_h - size[1]) // 2
    return img.crop((left, top, left + size[0], top + size[1]))


def make_card(section: Section) -> Path:
    out = CARDS / f"{section.key}.png"
    bg = cover(CAPTURES / section.image, (W, H)).filter(ImageFilter.GaussianBlur(9))
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(shade)
    d.rectangle([0, 0, W, H], fill=(5, 5, 5, 155))
    d.rectangle([0, 0, 1180, H], fill=(5, 5, 5, 95))
    bg = Image.alpha_composite(bg.convert("RGBA"), shade)
    d = ImageDraw.Draw(bg)

    f_kicker = font(FONT_SANS_BOLD, 24)
    f_title = font(FONT_SERIF, 86)
    f_sub = font(FONT_SANS_LIGHT, 34)
    f_footer = font(FONT_SANS, 20)

    x = 140
    d.rectangle([x, 300, x + 90, 304], fill=GOLD)
    d.text((x, 330), section.card_kicker, font=f_kicker, fill=GOLD)

    title_lines = wrap(d, section.card_title, f_title, 1050)
    y = 392
    for line in title_lines:
        d.text((x, y), line, font=f_title, fill=CREAM)
        y += 100

    sub_lines = wrap(d, section.card_subtitle, f_sub, 980)
    y += 24
    for line in sub_lines:
        d.text((x, y), line, font=f_sub, fill=MUTED)
        y += 48

    d.line([(x, 960), (x + 580, 960)], fill=(255, 255, 255, 55), width=1)
    d.text(
        (x, 986),
        "PRODUCTOS  ·  PEDIDOS  ·  CONTENIDO  ·  HISTORIAS  ·  RESEÑAS",
        font=f_footer,
        fill=(235, 235, 235),
    )
    bg.convert("RGB").save(out, quality=95)
    return out


def make_overlay(section: Section) -> Path:
    out = OVERLAYS / f"{section.key}.png"
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Barra superior de marca
    d.rectangle([0, 0, W, 84], fill=(8, 8, 8, 250))
    d.line([(0, 84), (W, 84)], fill=(*GOLD, 190), width=2)
    d.text((70, 25), "FASHION GLAM STYLEE", font=font(FONT_SERIF, 25), fill=CREAM)
    right = "GUÍA DEL PANEL"
    f_right = font(FONT_SANS_BOLD, 16)
    d.text((W - 70 - text_width(d, right, f_right), 31), right, font=f_right, fill=GOLD)

    # Degradado inferior para leer los rótulos sobre pantallas claras.
    for i in range(180):
        y = 630 + i
        alpha = int(235 * (i / 180) ** 0.7)
        d.line([(0, y), (W, y)], fill=(6, 6, 6, alpha))
    d.rectangle([0, 810, W, H], fill=(6, 6, 6, 235))

    # Capítulo
    f_chapter = font(FONT_SANS_BOLD, 18)
    d.rectangle([80, 826, 88, 844], fill=GOLD)
    d.text(
        (104, 822),
        f"CAPÍTULO {section.chapter:02d} / {TOTAL_CHAPTERS:02d}",
        font=f_chapter,
        fill=GOLD,
    )

    # Título y subtítulo
    f_title = font(FONT_SERIF, 52)
    f_sub = font(FONT_SANS_LIGHT, 25)
    d.text((80, 856), section.title, font=f_title, fill=CREAM)
    sub_lines = wrap(d, section.subtitle, f_sub, 1500)[:2]
    y = 928
    for line in sub_lines:
        d.text((80, y), line, font=f_sub, fill=MUTED)
        y += 34

    # Progreso
    d.rectangle([0, H - 6, W, H], fill=(255, 255, 255, 35))
    d.rectangle([0, H - 6, int(W * section.chapter / TOTAL_CHAPTERS), H], fill=GOLD)

    img.save(out)
    return out


async def synthesize(section: Section) -> None:
    out = AUDIO / f"{section.key}.mp3"
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            communicate = edge_tts.Communicate(
                section.narration,
                voice=VOICE,
                rate=RATE,
                volume="+0%",
            )
            await communicate.save(str(out))
            return
        except Exception as exc:
            last_error = exc
            await asyncio.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"No se pudo generar la voz de {section.key}: {last_error}")


def probe_duration(path: Path) -> float:
    result = subprocess.run(
        [
            str(FFPROBE),
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=nw=1:nk=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(result.stdout.strip())


def run_ffmpeg(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(cmd, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        print("FFmpeg falló. Últimas líneas:", flush=True)
        print((exc.stderr or "")[-5000:], flush=True)
        raise


def build_segment(section: Section, duration: float) -> Path:
    out = SEGMENTS / f"{section.key}.mp4"
    audio = AUDIO / f"{section.key}.mp3"

    if section.card:
        image = CARDS / f"{section.key}.png"
        video_filter = (
            f"[0:v]scale={W}:{H},setsar=1,"
            f"fade=t=in:st=0:d=0.4,"
            f"fade=t=out:st={duration - 0.4:.3f}:d=0.4,format=yuv420p[v]"
        )
        cmd = [
            str(FFMPEG),
            "-y",
            "-loop",
            "1",
            "-i",
            str(image),
            "-i",
            str(audio),
            "-filter_complex",
            video_filter + ";" + "[1:a]adelay=350,apad=pad_dur=0.9,"
            "afade=t=in:st=0:d=0.2,"
            f"afade=t=out:st={duration - 0.5:.3f}:d=0.5[a]",
            "-map",
            "[v]",
            "-map",
            "[a]",
        ]
    else:
        image = CAPTURES / section.image
        overlay = OVERLAYS / f"{section.key}.png"
        filter_complex = (
            f"[0:v]scale={W}:{H},setsar=1,"
            f"zoompan=z='min(1.0+0.00009*on,1.06)':"
            f"x='iw/2-(iw/zoom)/2':y='ih/2-(ih/zoom)/2':"
            f"d=1:s={W}x{H}:fps={FPS}[bg];"
            f"[bg][2:v]overlay=0:0:format=auto[ov];"
            f"[ov]fade=t=in:st=0:d=0.3,"
            f"fade=t=out:st={duration - 0.35:.3f}:d=0.35,format=yuv420p[v];"
            f"[1:a]adelay=350,apad=pad_dur=0.9,"
            f"afade=t=in:st=0:d=0.2,"
            f"afade=t=out:st={duration - 0.5:.3f}:d=0.5[a]"
        )
        cmd = [
            str(FFMPEG),
            "-y",
            "-loop",
            "1",
            "-i",
            str(image),
            "-i",
            str(audio),
            "-loop",
            "1",
            "-i",
            str(overlay),
            "-filter_complex",
            filter_complex,
            "-map",
            "[v]",
            "-map",
            "[a]",
        ]

    cmd += [
        "-t",
        f"{duration:.3f}",
        "-r",
        str(FPS),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "48000",
        "-movflags",
        "+faststart",
        str(out),
    ]
    run_ffmpeg(cmd)
    return out


def fmt_srt_time(seconds: float) -> str:
    millis = round(seconds * 1000)
    hours, rem = divmod(millis, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def fmt_chapter_time(seconds: float) -> str:
    total = int(seconds)
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def main() -> None:
    print("1/5 Generando narración...", flush=True)
    asyncio.run(_synthesize_all())

    durations: list[float] = []
    for section in SECTIONS:
        audio = AUDIO / f"{section.key}.mp3"
        voice_duration = probe_duration(audio)
        durations.append(voice_duration)
        print(f"   {section.key:16} voz {voice_duration:5.1f}s", flush=True)

    print("2/5 Diseñando portadas y rótulos...", flush=True)
    for section in SECTIONS:
        if section.card:
            make_card(section)
        else:
            make_overlay(section)

    print("3/5 Montando segmentos...", flush=True)
    segment_files: list[Path] = []
    for section, voice_duration in zip(SECTIONS, durations, strict=True):
        duration = round(voice_duration + 1.15, 3)
        print(f"   {section.key:16} segmento {duration:5.1f}s", flush=True)
        segment_files.append(build_segment(section, duration))

    print("4/5 Uniendo el video...", flush=True)
    concat_file = SEGMENTS / "concat.txt"
    concat_file.write_text(
        "".join(f"file '{p.as_posix()}'\n" for p in segment_files), encoding="utf-8"
    )
    output = ROOT / "panel_fashion_glam_stylee.mp4"
    run_ffmpeg(
        [
            str(FFMPEG),
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_file),
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            "-metadata",
            "title=Panel de mantenimiento · Fashion Glam Stylee",
            "-metadata",
            "artist=Fashion Glam Stylee",
            "-metadata",
            "comment=Guía rápida para gestionar la tienda",
            str(output),
        ]
    )

    print("5/5 Generando subtítulos y miniatura...", flush=True)
    srt_lines: list[str] = []
    chapters: list[str] = []
    cursor = 0.0
    for index, (section, voice_duration) in enumerate(
        zip(SECTIONS, durations, strict=True), start=1
    ):
        segment_duration = voice_duration + 1.15
        start = cursor + 0.35
        end = start + voice_duration
        srt_lines.append(
            f"{index}\n{fmt_srt_time(start)} --> {fmt_srt_time(end)}\n"
            f"{textwrap.fill(section.narration, 78)}\n"
        )
        label = section.title or section.card_title or section.key
        chapters.append(f"{fmt_chapter_time(cursor)} {label}")
        cursor += segment_duration

    (ROOT / "panel_fashion_glam_stylee.srt").write_text(
        "\n".join(srt_lines), encoding="utf-8"
    )
    (ROOT / "panel_capitulos.txt").write_text("\n".join(chapters), encoding="utf-8")

    thumbnail = Image.open(CARDS / "intro.png").convert("RGB")
    thumbnail = thumbnail.resize((1280, 720), Image.LANCZOS)
    thumbnail.save(ROOT / "panel_miniatura.png", quality=92)

    total = probe_duration(output)
    print(f"\nVideo listo: {output}", flush=True)
    print(f"Duración: {total / 60:.1f} minutos ({total:.1f}s)", flush=True)
    print(f"Subtítulos: {ROOT / 'panel_fashion_glam_stylee.srt'}", flush=True)


async def _synthesize_all() -> None:
    for index, section in enumerate(SECTIONS, start=1):
        print(f"   {index:02d}/{len(SECTIONS)} {section.key}", flush=True)
        await synthesize(section)


if __name__ == "__main__":
    main()
