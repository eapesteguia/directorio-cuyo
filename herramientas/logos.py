#!/usr/bin/env python3
"""Extracción de logos de las empresas del directorio.

Para cada empresa publicada con web:
  1. Baja la home (y si hace falta /favicon.ico) y junta candidatos:
     <img|svg> con "logo" en src/class/alt/id, JSON-LD logo, apple-touch-icon,
     og:image, icon.
  2. Descarga cada candidato, mide dimensiones reales con PIL y puntúa.
  3. Guarda el mejor como app/logos/<slug>.<ext> + manifiesto datos/logos.json.

Solo escrituras dentro del proyecto. Uso:
  python3 herramientas/logos.py --probe     # solo reporta candidatos, no escribe
  python3 herramientas/logos.py             # descarga y escribe el manifiesto
"""
from __future__ import annotations

import io
import json
import re
import ssl
import sys
import urllib.error
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
NOTA_MANIFIESTO = ("Logos obtenidos del sitio oficial de cada empresa y guardados en local "
                   "(sin hotlink). Uso nominativo en la ficha; se retiran a pedido.")
DATOS = RAIZ / "app" / "datos" / "empresas.json"
DIR_LOGOS = RAIZ / "app" / "logos"
MANIFIESTO = RAIZ / "app" / "datos" / "logos.json"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
TIMEOUT = 20
MAX_BYTES = 3_000_000

_SSL_SIN_VERIFICAR = ssl.create_default_context()
_SSL_SIN_VERIFICAR.check_hostname = False
_SSL_SIN_VERIFICAR.verify_mode = ssl.CERT_NONE


def bajar(url: str, limite: int = MAX_BYTES) -> tuple[bytes, str, bool, str]:
    """Devuelve (bytes, content_type, cert_ok, url_final). Reintenta sin verificar si el TLS falla."""
    url = urllib.parse.quote(url, safe=":/?#[]@!$&*+,;=%~")
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,image/*,*/*;q=0.8",
        "Accept-Language": "es-AR,es;q=0.9,en;q=0.8",
    })
    for cert_ok, ctx in ((True, None), (False, _SSL_SIN_VERIFICAR)):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT, context=ctx) as r:
                final = r.geturl()
                datos = r.read(limite)
                return datos, (r.headers.get("Content-Type") or "").lower(), cert_ok, final
        except ssl.SSLError:
            continue
        except Exception:  # noqa: BLE001 - TLS roto, 404, DNS, timeout: se pasa al siguiente candidato
            return b"", "", True, url
    return b"", "", False, url


def texto_html(bruto: bytes, ct: str) -> str:
    if "html" not in ct and b"<html" not in bruto[:2000].lower():
        return ""
    for enc in ("utf-8", "latin-1"):
        try:
            return bruto.decode(enc)
        except UnicodeDecodeError:
            continue
    return bruto.decode("utf-8", "replace")


def ancla_que_contiene(html_txt: str, posicion: int) -> str | None:
    """href del <a> que envuelve a la imagen, si lo hay."""
    previo = html_txt[max(0, posicion - 600):posicion]
    anclas = list(re.finditer(r'<a\b[^>]*href\s*=\s*"([^"]+)"', previo, re.I))
    if not anclas:
        return None
    ultima = anclas[-1]
    if previo.rfind("</a>", ultima.end()) != -1:
        return None  # el <a> ya cerró antes de la imagen
    return ultima.group(1)


def _host_limpio(netloc: str) -> str:
    netloc = (netloc or "").lower()
    return netloc[4:] if netloc.startswith("www.") else netloc


def ancla_externa(href: str | None, host: str) -> bool:
    """El logo enlaza a otro dominio: es el crédito de la agencia, no de la empresa."""
    if not href:
        return False
    try:
        destino = _host_limpio(urllib.parse.urlparse(href).netloc)
    except ValueError:
        return False
    if not destino:
        return False
    propio = _host_limpio(host)
    return destino != propio and not destino.endswith("." + propio)


def ancla_al_inicio(href: str | None, host: str) -> bool:
    """El logo enlaza a la home del propio sitio: el patrón del logo del encabezado."""
    if not href:
        return False
    partes = urllib.parse.urlparse(href)
    if partes.netloc and _host_limpio(partes.netloc) != _host_limpio(host):
        return False
    return partes.path in ("", "/") and not partes.query


def candidatos(html_txt: str, base: str) -> list[dict]:
    """Junta URLs candidatas con su motivo; el ranking se hace después de descargar."""
    out: list[dict] = []

    def agregar(u: str, motivo: str, peso: int, alt: str = "",
                externa: bool = False, al_inicio: bool = False):
        u = (u or "").strip().strip("'\"")
        if not u or u.startswith("data:"):
            return
        u = urllib.parse.urljoin(base, u)
        if not u.startswith(("http://", "https://")):
            return
        out.append({"url": u, "motivo": motivo, "peso": peso, "alt": alt[:200],
                    "externa": externa, "al_inicio": al_inicio})

    # JSON-LD "logo"
    for m in re.finditer(r'"logo"\s*:\s*(?:\{[^}]{0,200}?"url"\s*:\s*)?"([^"]{4,500})"', html_txt, re.I):
        agregar(m.group(1).replace("\\/", "/"), "json-ld", 5)

    # <img|source> con logo en algún atributo
    for m in re.finditer(r"<(?:img|source)\b([^>]{0,600})>", html_txt, re.I):
        attrs = m.group(1)
        blob = attrs.lower()
        if "logo" not in blob:
            continue
        src = re.search(r'(?:src|data-src|srcset|data-lazy-src)\s*=\s*["\']([^"\']{4,500})["\']', attrs, re.I)
        if not src:
            continue
        valor = src.group(1).split(",")[0].strip().split(" ")[0]
        cabecera = "svg" in valor.lower() or ".svg" in valor.lower()
        alt = re.search(r'alt\s*=\s*["\']([^"\']{0,200})["\']', attrs, re.I)
        href = ancla_que_contiene(html_txt, m.start())
        host = urllib.parse.urlparse(base).netloc
        agregar(valor, "img-logo" + ("-svg" if cabecera else ""), 6 if cabecera else 5,
                alt.group(1) if alt else "",
                externa=ancla_externa(href, host), al_inicio=ancla_al_inicio(href, host))

    # <header> ... cualquier img (muchos sitios no dicen "logo")
    header = re.search(r"<header\b[\s\S]{0,4000}?</header>", html_txt, re.I)
    if header:
        for m in re.finditer(r"<img\b([^>]{0,400})>", header.group(0), re.I):
            src = re.search(r'(?:src|data-src)\s*=\s*["\']([^"\']{4,500})["\']', m.group(1), re.I)
            alt = re.search(r'alt\s*=\s*["\']([^"\']{0,200})["\']', m.group(1), re.I)
            if src:
                agregar(src.group(1), "header-img", 3, alt.group(1) if alt else "")

    # apple-touch-icon / icon
    for m in re.finditer(r'<link\b([^>]{0,400})>', html_txt, re.I):
        attrs = m.group(1)
        rel = re.search(r'rel\s*=\s*["\']?([^"\'>]+)', attrs, re.I)
        href = re.search(r'href\s*=\s*["\']([^"\']{4,500})["\']', attrs, re.I)
        if not (rel and href):
            continue
        r = rel.group(1).lower()
        if "apple-touch-icon" in r:
            agregar(href.group(1), "apple-touch", 4)
        elif "icon" in r:
            grandes = re.search(r'sizes\s*=\s*["\']([^"\']+)', attrs, re.I)
            peso = 3 if grandes and any(int(n) >= 192 for n in re.findall(r"\d+", grandes.group(1))) else 2
            agregar(href.group(1), "icon", peso)

    # og:image (suele ser un banner social: solo como último recurso)
    for m in re.finditer(r'<meta\b([^>]{0,400})>', html_txt, re.I):
        if re.search(r'property\s*=\s*["\']og:image(?::url)?["\']', m.group(1), re.I):
            c = re.search(r'content\s*=\s*["\']([^"\']{4,500})["\']', m.group(1), re.I)
            if c:
                agregar(c.group(1), "og-image", 1)

    # favicon de respaldo
    agregar(urllib.parse.urljoin(base, "/favicon.ico"), "favicon", 1)

    vistos, limpio = set(), []
    for c in out:
        clave = c["url"].split("#")[0]
        if clave in vistos:
            continue
        vistos.add(clave)
        c["url"] = clave
        limpio.append(c)
    return limpio


def medir(bruto: bytes, ct: str) -> dict:
    """Valida que sea una imagen usable como logo y devuelve sus medidas."""
    es_svg = "svg" in ct or b"<svg" in bruto[:400].lower()
    if not bruto or len(bruto) < (120 if es_svg else 300):
        return {"ok": False, "motivo": "vacío o muy chico"}
    if "svg" in ct or bruto.lstrip()[:200].lower().startswith(b"<svg") or b"<svg" in bruto[:400].lower():
        txt = bruto.decode("utf-8", "replace")
        vb = re.search(r'viewBox\s*=\s*["\']?([\d.\s,-]+)', txt)
        w = h = 0
        if vb:
            partes = re.split(r"[\s,]+", vb.group(1).strip())
            if len(partes) == 4:
                w, h = float(partes[2]), float(partes[3])
        return {"ok": True, "fmt": "svg", "w": round(w), "h": round(h), "bytes": len(bruto)}
    try:
        im = Image.open(io.BytesIO(bruto))
        im.load()
        w, h = im.size
        return {"ok": True, "fmt": (im.format or "").lower(), "w": w, "h": h, "bytes": len(bruto),
                "alpha": im.mode in ("RGBA", "LA", "P")}
    except Exception as exc:  # noqa: BLE001 - cualquier archivo corrupto cae acá
        return {"ok": False, "motivo": f"no es imagen: {exc.__class__.__name__}"}


def normalizar(bruto: bytes, m: dict) -> tuple[bytes, str, dict]:
    """Deja el logo listo para la web: SVG tal cual, raster recortado y <=512 px en PNG."""
    if m["fmt"] == "svg":
        return bruto, "svg", {"claro": _svg_claro(bruto), "alpha": True}
    im = Image.open(io.BytesIO(bruto))
    im.load()
    if im.mode in ("P", "LA", "RGBA"):
        im = im.convert("RGBA")
        caja = im.getbbox()
        if caja:
            im = im.crop(caja)
        luminancia = _luminancia_opaca(im)
    else:
        im = im.convert("RGB")
        luminancia = _luminancia_opaca(im.convert("RGBA"))
    if max(im.size) > 512:
        im.thumbnail((512, 512), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return buf.getvalue(), "png", {"claro": luminancia > 200, "alpha": im.mode == "RGBA"}


def _luminancia_opaca(im: Image.Image) -> float:
    """Luminancia media de los píxeles visibles: detecta logos blancos."""
    rgba = im.convert("RGBA")
    px = list(rgba.getdata())
    visibles = [p for p in px if p[3] > 40]
    if not visibles:
        return 0.0
    total = sum(0.299 * r + 0.587 * g + 0.114 * b for r, g, b, _ in visibles)
    return total / len(visibles)


def _sin_fondo_plano(im: Image.Image, tolerancia: int = 12) -> Image.Image:
    """Hace transparente el fondo liso de un PNG entregado sin alfa (export de Figma).

    Solo actúa cuando el PNG es opaco y el color de la esquina cubre más de la mitad del
    lienzo: un logo con fondo de color plano exportado sin canal alfa. Si el fondo no es
    plano, el archivo se deja igual — adivinarlo empeora el logo.
    """
    if im.mode == "RGBA" and im.getextrema()[3][0] < 255:
        return im
    im = im.convert("RGBA")
    w, h = im.size
    base = im.getpixel((0, 0))
    px = im.load()
    iguales = sum(1 for y in range(0, h, max(1, h // 200))
                  for x in range(0, w, max(1, w // 200))
                  if max(abs(a - b) for a, b in zip(px[x, y][:3], base[:3])) <= tolerancia)
    muestras = len(range(0, h, max(1, h // 200))) * len(range(0, w, max(1, w // 200)))
    if iguales / muestras < 0.5:
        return im
    for y in range(h):
        for x in range(w):
            r, g, b, _ = px[x, y]
            if max(abs(r - base[0]), abs(g - base[1]), abs(b - base[2])) <= tolerancia:
                px[x, y] = (r, g, b, 0)
    return im


def _svg_claro(bruto: bytes) -> bool:
    txt = bruto.decode("utf-8", "replace").lower()
    if any(t in txt for t in ("#fff", "#ffffff", "white", "f8fafc", "#fafafa")):
        return True
    return False


AJENOS = {
    "partner", "partners", "cliente", "clientes", "client", "clients", "evento", "eventos",
    "event", "events", "sponsor", "sponsors", "nasa", "odoo", "aws", "azure", "microsoft",
    "google", "meta", "whatsapp", "facebook", "instagram", "linkedin", "twitter", "youtube",
    "furukawa", "europ", "premio", "premios", "award", "awards", "certificacion",
    "certificaciones", "iso9001", "sello", "badge", "banner", "hero", "portada", "og",
}


def sin_acentos(t: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKD", t or "")
                  .encode("ascii", "ignore").decode().lower()).strip()


def afinidad(c: dict, empresa: dict) -> int:
    """Suma si el archivo o el alt hablan de la empresa; resta si es un logo de tercero."""
    crudo = " ".join([c.get("alt", ""), urllib.parse.unquote(c["url"]).rsplit("/", 1)[-1]])
    txt = sin_acentos(crudo)
    palabras = {sin_acentos(w) for w in re.split(r"[\s\-_./]+", empresa["nombre"] + " " + empresa["slug"])}
    palabras = {w for w in palabras if len(w) >= 4}
    puntos = 0
    if any(w in txt for w in palabras):
        puntos += 14
    puntos -= 16 * sum(1 for w in AJENOS if re.search(rf"\b{w}\b", txt))
    return puntos


def puntuar(c: dict, m: dict) -> float:
    if not m.get("ok"):
        return -1
    ancho, alto = m["w"], m["h"]
    if ancho and alto:
        # Un SVG escala; un PNG/ICO de 20 px de alto queda borroso aunque sea "un logo".
        if m["fmt"] != "svg" and min(ancho, alto) < 44:
            return -1
        aspecto = ancho / alto if alto else 9
        # Un logotipo con bajada ("GLOBALIS / TECHNOLOGY AND SOFTWARE DEVELOPMENT") es
        # ancho por definición: rechazarlo por aspecto obliga a elegir un ícono o un banner.
        if aspecto > 10 or aspecto < 0.18:
            return -1
    p = m["bytes"] and 1 or 0
    puntos = c["peso"] * 10
    if m["fmt"] == "svg":
        puntos += 12
    elif min(ancho or 0, alto or 0) >= 200:
        puntos += 8
    elif min(ancho or 0, alto or 0) >= 100:
        puntos += 4
    elif min(ancho or 0, alto or 0) >= 64:
        puntos += 1
    else:
        puntos -= 6
    if m["fmt"] in ("png", "svg") or m.get("alpha"):
        puntos += 2
    if c["motivo"] == "og-image":
        puntos -= 6
    if c.get("externa"):
        puntos -= 40  # logo de la agencia que hizo el sitio, no de la empresa
    if c.get("al_inicio"):
        puntos += 25  # el logo que enlaza a la home del sitio es el del encabezado
    return puntos


MANUALES = Path(__file__).with_name("logos-manuales.json")


def _quitar_fondo(bruto: bytes, tolerancia: int = 26) -> bytes:
    """Hace transparente el fondo plano de una captura de pantalla.

    Un logo hecho con tipografía (no con un archivo de imagen) sólo se puede capturar
    renderizado, y la captura trae el fondo del header pegado. Si las cuatro esquinas
    coinciden, ese color es fondo y se vuelve transparente.
    """
    im = Image.open(io.BytesIO(bruto)).convert("RGBA")
    w, h = im.size
    base = im.getpixel((0, 0))
    esquinas = [im.getpixel(p) for p in ((w - 1, 0), (0, h - 1), (w - 1, h - 1))]
    if any(max(abs(a - b) for a, b in zip(base[:3], e[:3])) > 12 for e in esquinas):
        return bruto  # fondo no uniforme: no se toca
    px = im.load()
    for y in range(h):
        for x in range(w):
            r, g, b, _ = px[x, y]
            if max(abs(r - base[0]), abs(g - base[1]), abs(b - base[2])) <= tolerancia:
                px[x, y] = (r, g, b, 0)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def renderizar(url: str, selector: str, escala: int = 3) -> tuple[bytes, int, int] | None:
    """Captura un elemento de la página: la vía para logos que son texto estilizado."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None
    if not CHROMIUM.exists():
        return None
    with sync_playwright() as pw:
        navegador = pw.chromium.launch(executable_path=str(CHROMIUM), args=["--no-sandbox"])
        pagina = navegador.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=escala)
        try:
            pagina.goto(url, wait_until="load", timeout=45000)
            pagina.wait_for_timeout(2000)
            elemento = pagina.query_selector(selector)
            if not elemento:
                navegador.close()
                return None
            png = elemento.screenshot(omit_background=True)
        except Exception:  # noqa: BLE001 - red, timeout o selector que no aparece
            navegador.close()
            return None
        navegador.close()
    png = _quitar_fondo(png)
    im = Image.open(io.BytesIO(png))
    return png, im.size[0], im.size[1]


def relevar(x: dict, probe: bool = False) -> dict:
    slug, web = x["slug"], x["web"]
    manual = {}
    if MANUALES.exists():
        manual = json.loads(MANUALES.read_text(encoding="utf-8")).get("logos", {})
    entrada = manual.get(slug)
    if isinstance(entrada, dict) and entrada.get("archivo"):
        # El logo lo entregó el fundador (export original de la marca). Es la fuente más
        # confiable: no se scrapea ni se compite con el scorer. Ruta relativa al taller.
        ruta = Path(__file__).resolve().parent.parent / entrada["archivo"]
        if ruta.exists():
            bruto = ruta.read_bytes()
            im = _sin_fondo_plano(Image.open(io.BytesIO(bruto)))
            buf = io.BytesIO()
            im.save(buf, "PNG", optimize=True)
            bruto = buf.getvalue()
            m = medir(bruto, "image/png")
            if m.get("ok"):
                out, ext, meta = normalizar(bruto, m)
                return {
                    "slug": slug, "estado": "ok", "cert_ok": True, "intentos": [],
                    "claro": meta["claro"], "archivo": f"{slug}.{ext}",
                    "url": entrada["archivo"], "motivo": "archivo",
                    "w": m["w"], "h": m["h"], "fmt": m["fmt"], "puntos": 1000.0, "_bytes": out,
                }
        else:
            print(f"  ! {slug}: falta {ruta}, se sigue con el sitio", file=sys.stderr)
    if isinstance(entrada, dict) and entrada.get("render"):
        # El logo no es un archivo: es tipografía en el sitio. Se captura el elemento.
        render = renderizar(entrada["render"], entrada.get("selector", "header a"))
        if render:
            png, ancho, alto = render
            m = {"ok": True, "fmt": "png", "w": ancho, "h": alto, "bytes": len(png), "alpha": True}
            out, ext, meta = normalizar(png, m)
            return {
                "slug": slug, "estado": "ok", "cert_ok": True, "intentos": [],
                "claro": meta["claro"], "archivo": f"{slug}.{ext}",
                "url": entrada["render"], "motivo": "render",
                "w": m["w"], "h": m["h"], "fmt": "png", "puntos": 1000.0, "_bytes": out,
            }

    base = "https://" + web.strip().strip("/")
    bruto, ct, cert_ok, final = bajar(base)
    if not bruto:
        return {"slug": slug, "estado": "sin_respuesta", "intentos": [{"url": base, "motivo": "sin respuesta"}]}
    base = final if final.startswith("http") else base
    html_txt = texto_html(bruto, ct)
    if not html_txt:
        return {"slug": slug, "estado": "sin_html", "intentos": []}

    lista = candidatos(html_txt, base)[:8]
    if isinstance(entrada, str):
        # Corrección a mano: la home no expone el logo correcto (partner, cliente, banner).
        lista = [{"url": entrada, "motivo": "manual", "peso": 100}] + lista[:2]

    evaluados = []
    for c in lista:
        try:
            img, ict, _, _ = bajar(c["url"])
            m = medir(img, ict)
        except Exception as exc:  # noqa: BLE001
            m = {"ok": False, "motivo": exc.__class__.__name__}
        base = puntuar(c, m) if m.get("ok") else -1
        # La afinidad con el nombre ordena candidatos válidos; no rescata uno descartado por tamaño.
        p = -1 if base < 0 else base + afinidad(c, x)
        evaluados.append({**c, **m, "puntos": p, "_bytes": img})
    evaluados.sort(key=lambda z: z["puntos"], reverse=True)
    mejor = next((z for z in evaluados if z["puntos"] > 0), None)

    salida = {
        "slug": slug,
        "estado": "ok" if mejor else "sin_logo",
        "cert_ok": cert_ok,
        "intentos": [{k: v for k, v in z.items() if k != "_bytes"} for z in evaluados[:6]],
    }
    if mejor and mejor.get("_bytes"):
        salida_bytes, ext, meta = normalizar(mejor["_bytes"], mejor)
        mejor["_bytes"] = salida_bytes
        salida.update({
            "claro": meta["claro"],
            "archivo": f"{slug}.{ext}",
            "url": mejor["url"],
            "motivo": mejor["motivo"],
            "w": mejor["w"], "h": mejor["h"], "fmt": mejor["fmt"],
            "puntos": mejor["puntos"],
            "_bytes": mejor["_bytes"],
        })
    return salida


CHROMIUM = Path("/opt/playwright/chromium-1248/chrome-linux64/chrome")
CELDA = 140
COLUMNAS = 6


def _hoja_fondos(logos: dict, destino: Path) -> Path:
    html_partes = []
    for fondo in ("#ffffff", "#14181d"):
        i = 0
        for fila in range((len(logos) + COLUMNAS - 1) // COLUMNAS):
            html_partes.append(f'<div class="fila" style="background:{fondo}">')
            for _ in range(COLUMNAS):
                if i < len(logos):
                    v = list(logos.values())[i]
                    html_partes.append(
                        f'<div class="celda"><img src="file://{DIR_LOGOS / v["archivo"]}"></div>')
                else:
                    html_partes.append('<div class="celda"></div>')
                i += 1
            html_partes.append("</div>")
    doc = f"""<!doctype html><meta charset="utf-8"><style>
*{{box-sizing:border-box}} body{{margin:0}}
.fila{{display:grid;grid-template-columns:repeat({COLUMNAS},{CELDA}px);width:{COLUMNAS * CELDA}px}}
.celda{{width:{CELDA}px;height:{CELDA}px;display:grid;place-items:center;padding:22px}}
.celda img{{max-width:100%;max-height:100%;object-fit:contain;display:block}}
</style>{''.join(html_partes)}"""
    destino.write_text(doc, encoding="utf-8")
    return destino


def detectar_fondos(logos: dict) -> dict:
    """Elige fondo claro u oscuro según dónde el logo tiene más tinta visible.

    Un logo blanco sobre blanco no existe: medir la tinta renderizada lo detecta
    sin depender de cómo vino el archivo (SVG con #fff, PNG transparente, etc.).
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {}
    hoja = _hoja_fondos(logos, Path("/tmp/_fondos.html"))
    png = Path("/tmp/_fondos.png")
    with sync_playwright() as pw:
        navegador = pw.chromium.launch(executable_path=str(CHROMIUM), args=["--no-sandbox"])
        pagina = navegador.new_page(viewport={"width": COLUMNAS * CELDA, "height": 900})
        pagina.goto(hoja.as_uri())
        pagina.wait_for_timeout(1200)
        pagina.screenshot(path=str(png), full_page=True)
        navegador.close()

    im = Image.open(png).convert("RGB")
    filas_por_bloque = (len(logos) + COLUMNAS - 1) // COLUMNAS
    alto_bloque = filas_por_bloque * CELDA
    resultado = {}
    for indice, (slug, _v) in enumerate(logos.items()):
        fila, col = divmod(indice, COLUMNAS)
        tinta = {}
        for nombre, base_y in (("claro", 0), ("oscuro", alto_bloque)):
            x0, y0 = col * CELDA, base_y + fila * CELDA
            recorte = im.crop((x0 + 20, y0 + 20, x0 + CELDA - 20, y0 + CELDA - 20))
            px = list(recorte.getdata())
            piso = 255.0 if nombre == "claro" else 20.0
            distintos = sum(1 for r, g, b in px
                            if abs((0.299 * r + 0.587 * g + 0.114 * b) - piso) > 18)
            tinta[nombre] = distintos / len(px)
        # Fondo claro por defecto; solo se pasa a oscuro si el logo desaparece ahí.
        mejor = "claro" if tinta["claro"] >= 0.05 else "oscuro"
        resultado[slug] = {"fondo": mejor, "tinta_claro": round(tinta["claro"], 3),
                           "tinta_oscuro": round(tinta["oscuro"], 3)}
    return resultado


def main() -> int:
    probe = "--probe" in sys.argv
    solo_fondos = "--solo-fondos" in sys.argv
    if solo_fondos:
        # Recalcula el fondo de los logos ya descargados, sin volver a bajar nada.
        manifiesto = json.loads(MANIFIESTO.read_text(encoding="utf-8"))
        fondos = detectar_fondos(manifiesto["logos"])
        for slug, f in fondos.items():
            manifiesto["logos"][slug].update({"fondo": f["fondo"],
                                              "tinta": [f["tinta_claro"], f["tinta_oscuro"]]})
            marca = "!" if max(f["tinta_claro"], f["tinta_oscuro"]) < 0.02 else " "
            print(f"{marca} {slug:<14} claro={f['tinta_claro']:<6} oscuro={f['tinta_oscuro']:<6} -> {f['fondo']}")
        MANIFIESTO.write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 0
    data = json.loads(DATOS.read_text(encoding="utf-8"))
    empresas = [x for x in data["empresas"] if x.get("estado") == "publicada" and x.get("web")]
    # --solo slug[,slug]: releva solo esas fichas y actualiza el manifiesto sin tocar las demás.
    # Un relevamiento completo vuelve a bajar 118 sitios y pisa picks ya aprobados.
    solo = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--solo=")), None)
    if solo:
        objetivo = {s.strip() for s in solo.split(",")}
        empresas = [x for x in empresas if x["slug"] in objetivo]
        manifiesto = json.loads(MANIFIESTO.read_text(encoding="utf-8")) if MANIFIESTO.exists() else {"logos": {}}
    DIR_LOGOS.mkdir(parents=True, exist_ok=True)

    resultados = []
    for x in empresas:
        r = relevar(x, probe)
        resultados.append(r)
        marca = {"ok": "✓", "sin_logo": "·", "sin_respuesta": "✗", "sin_html": "✗"}[r["estado"]]
        extra = ""
        if r["estado"] == "ok":
            extra = f" {r['fmt']} {r['w']}x{r['h']} [{r['motivo']}] {r['url'][:90]}"
        print(f"{marca} {x['slug']:<14}{extra}", flush=True)
        if r["estado"] == "ok" and not probe:
            (DIR_LOGOS / r["archivo"]).write_bytes(r["_bytes"])

    ok = [r for r in resultados if r["estado"] == "ok"]
    if ok and not probe:
        logos_ok = {r["slug"]: r for r in ok}
        fondos = detectar_fondos(logos_ok)
        for slug, f in fondos.items():
            if slug in logos_ok:
                logos_ok[slug]["fondo"] = f["fondo"]
                logos_ok[slug]["tinta"] = [f["tinta_claro"], f["tinta_oscuro"]]
        print("\nFondo por logo (tinta clara/oscura):")
        for slug, f in fondos.items():
            if logos_ok[slug].get("tinta", [0, 0])[max(0, f["fondo"] == "oscuro")] < 0.02:
                print(f"  ! {slug:<14} casi sin tinta en ningún fondo {f}")
    print(f"\n{len(ok)}/{len(empresas)} con logo.")
    if not probe and solo:
        # Modo --solo: se actualizan las entradas relevadas y se conserva el resto del manifiesto.
        for r in ok:
            manifiesto["logos"][r["slug"]] = {k: v for k, v in r.items() if k != "_bytes" and k != "intentos"}
        manifiesto.setdefault("version", "1.0")
        manifiesto.setdefault("nota", NOTA_MANIFIESTO)
        manifiesto["sin_logo"] = sorted({*manifiesto.get("sin_logo", []),
                                         *(r["slug"] for r in resultados if r["estado"] != "ok")} - set(manifiesto["logos"]))
        MANIFIESTO.write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Manifiesto: {MANIFIESTO.relative_to(RAIZ)} · {len(manifiesto['logos'])} logos")
    elif not probe:
        manifiesto = {
            "version": "1.0",
            "nota": NOTA_MANIFIESTO,
            "logos": {r["slug"]: {k: v for k, v in r.items() if k != "_bytes" and k != "intentos"}
                      for r in ok},
            "sin_logo": [r["slug"] for r in resultados if r["estado"] != "ok"],
        }
        MANIFIESTO.write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Manifiesto: {MANIFIESTO.relative_to(RAIZ)}")
    else:
        (RAIZ / "datos" / "logos-probe.json").write_text(
            json.dumps([{k: v for k, v in r.items() if k != "_bytes"} for r in resultados],
                       ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
