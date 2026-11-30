#!/usr/bin/env python3
"""Build del Directorio Tech Cuyo (marca: Tech Cuyo).

Lee datos/empresas.json y emite un sitio estático en site/:
  index.html            landing del directorio + listado con filtros
  empresa/<slug>.html   una ficha por empresa publicada
  ecosistema.html       cámaras, parques y universidades
  estilos.css

Sin dependencias externas. Uso: python3 build.py
"""
from __future__ import annotations

import html
import json
import math
import re
import shutil
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).parent
DATOS = RAIZ / "datos" / "empresas.json"
LOGOS_JSON = RAIZ / "datos" / "logos.json"
DIR_LOGOS = RAIZ / "logos"
PLANTILLAS = RAIZ / "plantillas"
SITIO = RAIZ / "site"

VERTICALES = {
    "software": "Software",
    "saas": "SaaS",
    "datos": "Datos",
    "infraestructura": "Infraestructura",
    "seguridad": "Seguridad",
    "fintech": "Fintech",
    "agtech": "Agtech",
    "mineria": "Minería",
    "salud": "Salud",
    "iot": "IoT",
    "educacion": "Educación",
    "ecommerce": "E-commerce",
    "marketing": "Marketing",
    "consultoria": "Consultoría",
}

OFERTAS = {
    "servicios": "Servicios a medida",
    "producto": "Producto propio",
    "mixto": "Servicios y producto",
    "staff_aug": "Staff augmentation",
    "hardware": "Hardware",
    "consultoria": "Consultoría",
}

# Etiquetas del stack. Igual que las verticales: un slug que no está acá rompe el build, así
# ninguna tarjeta muestra un slug crudo. Para sumar una tecnología nueva, se agrega acá primero.
STACK = {
    "3d": "3D", "api": "APIs", "azure": "Azure", "blockchain": "Blockchain", "chatbots": "Chatbots",
    "cloud": "Cloud", "comunidad": "Comunidad", "conectividad": "Conectividad", "cursos": "Cursos",
    "datos": "Datos", "dotnet": ".NET", "drones": "Drones", "ecommerce": "E-commerce",
    "electronica": "Electrónica", "erp": "ERP", "fibra": "Fibra óptica", "firmware": "Firmware",
    "flotas": "Gestión de flotas", "gestion-documental": "Gestión documental", "govtech": "GovTech",
    "hardware": "Hardware", "ia": "IA", "iiot": "IIoT", "instrumentacion": "Instrumentación",
    "iot": "IoT", "isp": "ISP", "java": "Java", "low-code": "Low-code", "machine-learning": "Machine learning",
    "microsoft": "Microsoft", "mikrotik": "MikroTik", "mobile": "Mobile", "odoo": "Odoo",
    "oil-gas": "Oil & gas", "power-platform": "Power Platform", "qr": "QR", "react": "React",
    "redes": "Redes", "robotica": "Robótica", "sap": "SAP", "seguridad-electronica": "Seguridad electrónica",
    "sensores": "Sensores", "totvs": "TOTVS", "vr": "Realidad virtual",
}

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

# Dominio público del sitio (ADR-016). Se usa para sitemap y canonical.
SITIO_URL = "https://techcuyo.ar"

# Google Tag Manager. Excepción documentada a la regla 4 (cero recursos externos):
# única dependencia remota del sitio, decidida para medir audiencia. Con GTM el
# snippet es el único script en el HTML; la etiqueta de GA4 se configura dentro del
# contenedor (no se hardcodea el G-...). Vacío = no se inyecta nada.
GTM_ID = "GTM-5THZZXB4"

if GTM_ID and not re.fullmatch(r"GTM-[A-Z0-9]{5,9}", GTM_ID):
    raise SystemExit(f"GTM_ID inválido: {GTM_ID!r} (formato GTM-XXXXXXX)")

GTM_HEAD = (
    f"""<script>(function(w,d,s,l,i){{w[l]=w[l]||[];w[l].push({{'gtm.start':
new Date().getTime(),event:'gtm.js'}});var f=d.getElementsByTagName(s)[0],
j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;j.src=
'https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);
}})(window,document,'script','dataLayer','{GTM_ID}');</script>"""
    if GTM_ID
    else ""
)

GTM_BODY = (
    f"""<noscript><iframe src="https://www.googletagmanager.com/ns.html?id={GTM_ID}"
height="0" width="0" style="display:none;visibility:hidden" title="Google Tag Manager"></iframe></noscript>"""
    if GTM_ID
    else ""
)

PROVINCIAS = ["Mendoza", "San Juan", "San Luis"]
PROV_SLUG = {"Mendoza": "mendoza", "San Juan": "san-juan", "San Luis": "san-luis"}
MAX_DESC = 140


def e(t: str) -> str:
    return html.escape(t or "", quote=True)


def normalizar(t: str) -> str:
    """Minúsculas y sin acentos, para que 'mendoza' encuentre 'Mendoza' y 'diseno' encuentre 'diseño'."""
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", t.lower()).strip()


def url_externa(u: str) -> str:
    u = (u or "").strip()
    if u.startswith("http://") or u.startswith("https://"):
        return u
    return "https://" + u


def cargar() -> dict:
    with DATOS.open(encoding="utf-8") as f:
        return json.load(f)


def cargar_logos() -> dict[str, dict]:
    """Manifiesto de logos generado por herramientas/logos.py. Opcional: sin archivo, todo monograma."""
    if not LOGOS_JSON.exists():
        return {}
    return json.loads(LOGOS_JSON.read_text(encoding="utf-8")).get("logos", {})


LOGOS: dict[str, dict] = {}


def marca(x: dict, root: str, tam: str = "lg") -> str:
    """Logo de la página de empresa (caja grande); sin logo, el monograma de siempre.

    Las tarjetas del directorio no la usan: van con placa(), que tiene placa fija y ancho óptico.
    """
    lg = LOGOS.get(x["slug"])
    if lg:
        clases = "marca" + (" marca-oscura" if lg.get("fondo") == "oscuro" else "")
        if tam == "lg":
            clases += " marca-lg"
        return (
            f'<span class="{clases}" style="--ar:{lg["w"] / lg["h"]:.3f}"><img src="{root}logos/{e(lg["archivo"])}" '
            f'alt="Logo de {e(x["nombre"])}" width="{lg["w"]}" height="{lg["h"]}" '
            f'loading="lazy" decoding="async"></span>'
        )
    return (f'<span class="mono mono-{tam}" style="{mono_estilo(x["nombre"])}" '
            f'aria-hidden="true">{e(inicial(x["nombre"]))}</span>')


# Ancho óptico de los logos en la tarjeta: misma área de tinta para todos, no misma altura.
# Con la misma altura, un wordmark 11:1 queda como una línea y un isotipo cuadrado, como un bloque.
LOGO_AREA = 3000      # px² que ocupa cada logo
LOGO_ALTO_MAX = 54    # tope para los logos altos (la placa mide 104 px)
LOGO_ANCHO_MAX = 200  # tope para los wordmarks muy anchos


def logo_de(x: dict) -> dict | None:
    """Datos del logo de la tarjeta, con el ancho que le toca por área; None si no hay archivo."""
    lg = LOGOS.get(x["slug"]) or {}
    if not lg.get("archivo") or not (DIR_LOGOS / lg["archivo"]).exists():
        return None
    w, h = float(lg.get("w") or 300), float(lg.get("h") or 100)
    aspecto = w / h
    ancho = math.sqrt(LOGO_AREA * aspecto)
    if ancho / aspecto > LOGO_ALTO_MAX:
        ancho = LOGO_ALTO_MAX * aspecto
    return {
        "archivo": lg["archivo"], "w": round(w), "h": round(h),
        "ancho": round(min(ancho, LOGO_ANCHO_MAX)), "oscura": lg.get("fondo") == "oscuro",
    }


def placa(x: dict, root: str, clase: str = "placa", etiqueta: str = "div") -> str:
    """Placa de tamaño fijo con el logo (o la inicial). alt vacío: el nombre está al lado."""
    lg = logo_de(x)
    if not lg:
        return (f'<{etiqueta} class="{clase}"><span class="monograma" aria-hidden="true">'
                f'{e(inicial(x["nombre"]))}</span></{etiqueta}>')
    oscura = " placa--oscura" if lg["oscura"] else ""
    return (f'<{etiqueta} class="{clase}{oscura}" style="--w:{lg["ancho"]}px">'
            f'<img src="{root}logos/{e(lg["archivo"])}" alt="" width="{lg["w"]}" height="{lg["h"]}" '
            f'loading="lazy" decoding="async"></{etiqueta}>')


def validar(empresas: list[dict]) -> list[str]:
    """Un campo obligatorio vacío es un error de build, no un warning."""
    errores, slugs = [], set()
    for x in empresas:
        if x.get("estado") != "publicada":
            continue
        for campo in ("nombre", "provincia", "ciudad", "vertical", "tipo_oferta", "ultima_revision"):
            if not x.get(campo):
                errores.append(f"{x.get('slug','?')}: falta {campo}")
        if x.get("slug") in slugs:
            errores.append(f"{x.get('slug')}: slug duplicado")
        slugs.add(x.get("slug"))
        if not x.get("web"):
            errores.append(f"{x.get('slug')}: sin web")
        if not x.get("descripcion"):
            errores.append(f"{x.get('slug')}: sin descripcion")
        elif len(x["descripcion"]) > MAX_DESC:
            errores.append(f"{x.get('slug')}: descripcion {len(x['descripcion'])}>{MAX_DESC}")
        if x.get("vertical") and x["vertical"] not in VERTICALES:
            errores.append(f"{x.get('slug')}: vertical desconocida {x['vertical']}")
        if x.get("tipo_oferta") and x["tipo_oferta"] not in OFERTAS:
            errores.append(f"{x.get('slug')}: tipo_oferta desconocida {x['tipo_oferta']}")
        for s in x.get("stack") or []:
            if s not in STACK:
                errores.append(f"{x.get('slug')}: stack desconocido {s!r} (agregá su etiqueta a STACK en build.py)")
        if x.get("provincia") not in PROVINCIAS:
            errores.append(f"{x.get('slug')}: provincia inválida")
    return errores


def contar(empresas: list[dict], campo: str, universo: list[str]) -> dict[str, int]:
    cuenta = {k: 0 for k in universo}
    for x in empresas:
        if x.get(campo) in cuenta:
            cuenta[x[campo]] += 1
    return cuenta


def inicial(nombre: str) -> str:
    for c in nombre:
        if c.isalnum():
            return c.upper()
    return "·"


def mono_estilo(nombre: str) -> str:
    """Color estable derivado del nombre. Todos los tonos usan L=32% para que el texto blanco tenga contraste."""
    hue = sum((i + 1) * ord(c) for i, c in enumerate(nombre)) % 360
    return f"--mono-h:{hue}"


def fecha_corta(iso: str) -> str:
    """'2026-11-28' → '28 nov 2026'."""
    anio, mes, dia = iso[:10].split("-")
    return f"{int(dia)} {MESES[int(mes) - 1]} {anio}"


def dominio(web: str) -> str:
    """Dominio legible: sin protocolo, sin www y sin barra final."""
    w = re.sub(r"^https?://", "", (web or "").strip(), flags=re.I)
    return re.sub(r"^www\.", "", w, flags=re.I).rstrip("/")


def lugar(x: dict) -> str:
    """La ciudad solo cuando agrega algo a la provincia ("San Juan, San Juan" no dice nada)."""
    if normalizar(x["ciudad"]) == normalizar(x["provincia"]):
        return x["provincia"]
    return f"{x['ciudad']}, {x['provincia']}"


def texto_busqueda(x: dict) -> str:
    stack = list(x.get("stack") or [])
    return normalizar(" ".join([
        x["nombre"],
        x.get("razon_social", ""),
        x["descripcion"],
        x["ciudad"],
        x["provincia"],
        VERTICALES[x["vertical"]],
        OFERTAS[x["tipo_oferta"]],
        dominio(x["web"]),
    ] + stack + [STACK[s] for s in stack] + list(x.get("mercados") or [])))


def por_cantidad(cuenta: dict[str, int]) -> list[tuple[str, int]]:
    """Valores con al menos una empresa, de más a menos (a igual cantidad, alfabético)."""
    return sorted(((k, n) for k, n in cuenta.items() if n), key=lambda kv: (-kv[1], normalizar(kv[0])))


# ---------- Íconos (SVG inline: cero recursos externos) ----------
def svg(trazos: str, caja: str = "0 0 24 24", grosor: float = 1.8) -> str:
    """Ícono decorativo: el texto que lo acompaña es el que lo nombra."""
    return (f'<svg viewBox="{caja}" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" '
            f'stroke-width="{grosor}" stroke-linecap="round" stroke-linejoin="round">{trazos}</svg>')


ICONO = {
    "lupa": svg('<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>', grosor=2),
    "check": svg('<path d="m3.5 8.5 3 3 6-7"/>', "0 0 16 16", 2),
    "mail": svg('<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3.5 6.5 8.5 6.5 8.5-6.5"/>'),
    "fichas": svg('<rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/>'
                  '<rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/>'),
    "tabla": svg('<path d="M3 6h18M3 12h18M3 18h18"/>'),
    "filtro": svg('<path d="M4 6h16M7 12h10M10 18h4"/>', grosor=2),
    "exporta": svg('<circle cx="8" cy="8" r="6"/><path d="M2 8h12M8 2a9 9 0 0 1 0 12M8 2a9 9 0 0 0 0 12"/>', "0 0 16 16", 1.5),
}

ILUSTRACION_VACIO = svg('<path d="M2 50 22 18l10 15 7-9 17 26"/><circle cx="58" cy="22" r="10"/><path d="m65 29 9 9"/>',
                        "0 0 80 56", 2)


def curvas(cx: int = 860, cy: int = 420, anillos: int = 13) -> str:
    """Curvas de nivel decorativas detrás del hero. Se calculan acá: el sitio no carga imágenes de fondo."""
    caminos = []
    for k in range(1, anillos + 1):
        r = 34 * k
        puntos = []
        for t in range(0, 360, 5):
            a = math.radians(t)
            ondula = 1 + 0.09 * math.sin(3 * a + k * 0.7) + 0.05 * math.sin(5 * a - k * 0.45)
            puntos.append(f"{cx + r * 1.7 * ondula * math.cos(a):.1f},{cy + r * ondula * math.sin(a):.1f}")
        caminos.append(f'<path d="M{" L".join(puntos)}Z"/>')
    return ('<svg class="curvas" viewBox="0 0 1200 700" preserveAspectRatio="xMidYMid slice" aria-hidden="true" '
            f'focusable="false"><g fill="none" stroke="currentColor" stroke-width="1">{"".join(caminos)}</g></svg>')


def cordillera(c_prov: dict[str, int]) -> str:
    """Gráfico del hero: un cerro por provincia, con el alto proporcional a sus empresas publicadas.

    Una sola serie sobre una base común, así comparar alturas es honesto. Cada cerro enlaza a
    ?p=<provincia>: con JS filtra el directorio en el lugar; sin JS es un enlace común al listado.
    """
    base, alto_max = 262, 196
    maximo = max(c_prov.values()) or 1
    # (provincia, x del pico, media falda) dentro del viewBox de 500 x 270.
    disposicion = [("Mendoza", 262, 130), ("San Juan", 132, 118), ("San Luis", 392, 100)]

    def x_en(lado, y):
        """x del borde de la falda a la altura y (para recortar la nieve contra la ladera)."""
        for (x1, y1), (x2, y2) in zip(lado, lado[1:]):
            if y1 <= y <= y2:
                t = (y - y1) / (y2 - y1) if y2 != y1 else 0
                return x1 + (x2 - x1) * t
        return lado[-1][0]

    def puntos(lista):
        return " ".join(f"{px:.1f},{py:.1f}" for px, py in lista)

    cerros = []
    for i, (prov, x, media) in enumerate(d for d in disposicion if c_prov.get(d[0])):
        n = c_prov[prov]
        h = alto_max * n / maximo
        cima = base - h
        izq = [(x, cima), (x - media * .12, base - h * .92), (x - media * .3, base - h * .62),
               (x - media * .5, base - h * .48), (x - media, base)]
        der = [(x, cima), (x + media * .2, base - h * .8), (x + media * .34, base - h * .7),
               (x + media * .55, base - h * .45), (x + media, base)]
        forma = list(reversed(izq)) + der[1:]
        cara = der + [(x + media * .15, base), (x + media * .05, base - h * .55)]
        s = max(8, min(26, h * .2))

        def en_ladera(lado, prof, f, x=x, cima=cima):
            y = cima + prof
            return (x + (x_en(lado, y) - x) * f, y)

        nieve = [(x, cima), en_ladera(der, s, .92), en_ladera(der, s * .72, .4), (x, cima + s * .95),
                 en_ladera(izq, s * .75, .45), en_ladera(izq, s, .92)]
        etiqueta = f"{prov}: {n} empresa{'s' if n != 1 else ''}. Ver en el directorio"
        cerros.append(
            f'<a class="cerro" href="?p={PROV_SLUG[prov]}#directorio" data-atajo aria-label="{e(etiqueta)}">'
            f'<g class="cerro-cuerpo" style="--i:{i}"><polygon class="cerro-forma" points="{puntos(forma)}"/>'
            f'<polygon class="cerro-cara" points="{puntos(cara)}"/><polygon class="cerro-nieve" points="{puntos(nieve)}"/></g>'
            f'<text class="cerro-n" x="{x}" y="{cima - 30:.0f}" text-anchor="middle">{n}</text>'
            f'<text class="cerro-nombre" x="{x}" y="{cima - 12:.0f}" text-anchor="middle">{e(prov)}</text></a>'
        )
    return (f'<figure class="cordillera aparece" style="--i:2">'
            f'<svg viewBox="0 0 500 270" role="group" aria-label="Empresas publicadas por provincia">'
            f'<circle class="sol" cx="448" cy="74" r="30"/>{"".join(cerros)}'
            f'<line class="cordillera-base" x1="0" y1="{base}" x2="500" y2="{base}"/></svg>'
            f'<figcaption><span>Empresas publicadas por provincia</span><span class="solo-js">Tocá un cerro para filtrar</span></figcaption>'
            f'</figure>')


def tarjeta(x: dict, root: str, i: int = 0) -> str:
    """Tarjeta del directorio. El único enlace es el nombre: su ::after estira el área de clic a toda la tarjeta."""
    etiquetas = [STACK[s] for s in x.get("stack") or []]
    items = "".join(f"<li>{e(t)}</li>" for t in etiquetas[:3])
    resto = len(etiquetas) - 3
    if resto > 0:
        items += f'<li><span aria-hidden="true">+{resto}</span><span class="vo">y {resto} más</span></li>'
    stack = f'<ul class="stack" aria-label="Stack">{items}</ul>' if items else ""
    exporta = x.get("exporta") == "si"
    sello = f'<span class="sello">{ICONO["exporta"]}Exporta</span>' if exporta else ""
    return f"""          <li class="ficha aparece" style="--i:{min(i, 10)}" data-slug="{e(x['slug'])}" data-p="{PROV_SLUG[x['provincia']]}" data-v="{e(x['vertical'])}" data-o="{e(x['tipo_oferta'])}" data-x="{'1' if exporta else ''}" data-q="{e(texto_busqueda(x))}">
            {placa(x, root)}
            <div class="ficha-cuerpo">
              <p class="ficha-meta"><span class="rubro">{e(VERTICALES[x['vertical']])}</span><span aria-hidden="true">·</span><span>{e(lugar(x))}</span></p>
              <h3 class="ficha-nombre"><a class="ficha-enlace" href="{root}empresa/{e(x['slug'])}.html">{e(x['nombre'])}</a></h3>
              <p class="ficha-desc">{e(x['descripcion'])}</p>
              {stack}
            </div>
            <div class="ficha-pie"><span class="dominio">{e(dominio(x['web']))}</span>{sello}</div>
          </li>"""


def fila(x: dict, root: str) -> str:
    """Fila de la vista tabla: los mismos datos de la tarjeta, para comparar de un vistazo."""
    etiquetas = [STACK[s] for s in x.get("stack") or []]
    if x.get("exporta") == "si":
        mercados = ", ".join(x.get("mercados") or [])
        exporta = '<span class="t-si">Sí</span>' + (f' <span class="t-dato">· {e(mercados)}</span>' if mercados else "")
    elif x.get("exporta") == "no":
        exporta = "No"
    else:
        exporta = '<span class="t-dato">No declarado</span>'
    return f"""              <tr data-slug="{e(x['slug'])}">
                <td><div class="t-empresa">{placa(x, root, "mini-placa", "span")}<a href="{root}empresa/{e(x['slug'])}.html">{e(x['nombre'])}</a></div></td>
                <td>{e(VERTICALES[x['vertical']])}</td>
                <td>{e(OFERTAS[x['tipo_oferta']])}</td>
                <td>{e(lugar(x))}</td>
                <td>{exporta}</td>
                <td class="t-dato">{e(", ".join(etiquetas[:4])) or "—"}</td>
              </tr>"""


def opcion(k: str, v: str, texto: str, n: int, barra: bool = False) -> str:
    """Botón de una faceta. "Todas" (valor vacío) arranca activo; el JS recalcula el número."""
    return (f'<button type="button" class="opcion" data-filtro="{k}" data-valor="{e(v)}" '
            f'aria-pressed="{"false" if v else "true"}"><span>{e(texto)}</span><span class="n">{n}</span>'
            + ('<span class="barra" aria-hidden="true"><i></i></span>' if barra else "") + "</button>")


def filtros_html(c_prov: dict[str, int], c_vert: dict[str, int], c_ofer: dict[str, int], total: int, exportan: int) -> str:
    prov = [opcion("p", "", "Todas", total)] + [opcion("p", PROV_SLUG[p], p, n) for p, n in por_cantidad(c_prov)]
    vert = [opcion("v", "", "Todos", total)] + [opcion("v", k, VERTICALES[k], n, True) for k, n in por_cantidad(c_vert)]
    ofer = [opcion("o", "", "Todas", total)] + [opcion("o", k, OFERTAS[k], n, True) for k, n in por_cantidad(c_ofer)]
    return f"""<aside class="filtros solo-js" aria-label="Filtros">
        <details id="filtros-panel">
          <summary>{ICONO["filtro"]}Filtros <span class="filtros-n" id="filtros-n" hidden>0</span></summary>
          <div class="filtros-cuerpo">
            <fieldset class="grupo"><legend>Provincia</legend><div class="opciones segmentado">{"".join(prov)}</div></fieldset>
            <fieldset class="grupo"><legend>Rubro</legend><div class="opciones opciones-lista">{"".join(vert)}</div></fieldset>
            <fieldset class="grupo"><legend>Tipo de oferta</legend><div class="opciones opciones-lista">{"".join(ofer)}</div></fieldset>
            <fieldset class="grupo"><legend>Mercado</legend>
              <button type="button" class="interruptor" role="switch" aria-checked="false" data-filtro="x" data-valor="1" data-etiqueta="Exportadoras"><span>Solo exportadoras<span class="n">{exportan}</span></span><span class="riel" aria-hidden="true"></span></button>
            </fieldset>
          </div>
        </details>
      </aside>"""


JS_DIRECTORIO = r"""
<script>
/* Directorio: facetas (p provincia, v rubro, o tipo de oferta, x exporta), búsqueda (q) y vista
   (vista=tabla). El estado vive en la URL para compartirlo; un valor desconocido se ignora.
   Sin JS esto no corre: el HTML ya trae todas las fichas y los controles quedan ocultos. */
(function () {
  'use strict';
  var d = document;
  var lista = d.getElementById('lista-fichas');
  if (!lista) return;

  var aArray = function (nodos) { return Array.prototype.slice.call(nodos); };
  var fichas = aArray(lista.querySelectorAll('[data-slug]'));
  var filas = {};
  aArray(d.querySelectorAll('#tabla tbody tr[data-slug]')).forEach(function (tr) {
    filas[tr.getAttribute('data-slug')] = tr;
  });

  var FACETAS = ['p', 'v', 'o', 'x'];
  var estado = { p: '', v: '', o: '', x: '', q: '', vista: 'fichas' };
  var palabras = [];

  var controles = aArray(d.querySelectorAll('[data-filtro]'));
  var botonesVista = aArray(d.querySelectorAll('[data-vista]'));
  var buscar = d.getElementById('buscar');
  var heroForm = d.getElementById('hero-buscador');
  var heroInput = d.getElementById('q-hero');
  var conteo = d.getElementById('conteo');
  var activos = d.getElementById('activos');
  var limpiar = d.getElementById('limpiar');
  var vacio = d.getElementById('vacio');
  var tabla = d.getElementById('tabla');
  var insignia = d.getElementById('filtros-n');
  var panel = d.getElementById('filtros-panel');
  var directorio = d.getElementById('directorio');

  function normalizar(s) {
    return (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
  }

  function control(k, v) {
    return controles.filter(function (c) {
      return c.getAttribute('data-filtro') === k && c.getAttribute('data-valor') === v;
    })[0];
  }

  // Una ficha pasa si cumple las facetas activas (salvo `omitir`) y contiene cada palabra buscada.
  function pasa(el, omitir) {
    for (var i = 0; i < FACETAS.length; i++) {
      var k = FACETAS[i];
      if (k === omitir || !estado[k]) continue;
      if (el.getAttribute('data-' + k) !== estado[k]) return false;
    }
    var texto = el.getAttribute('data-q');
    for (var j = 0; j < palabras.length; j++) {
      if (texto.indexOf(palabras[j]) === -1) return false;
    }
    return true;
  }

  function fijarBusqueda(texto) {
    estado.q = texto.trim();
    [buscar, heroInput].forEach(function (input) {
      if (input && input.value !== texto) input.value = texto;
    });
  }

  function chipActivo(texto, alQuitar) {
    var b = d.createElement('button');
    b.type = 'button';
    b.className = 'activo';
    b.setAttribute('aria-label', 'Quitar filtro: ' + texto);
    var span = d.createElement('span');
    span.textContent = texto;
    b.appendChild(span);
    b.insertAdjacentHTML('beforeend', '<svg viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path d="M4 4l8 8M12 4l-8 8" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>');
    b.addEventListener('click', function () {
      alQuitar();
      render();
      buscar.focus();
    });
    return b;
  }

  function guardarUrl() {
    var ps = [];
    FACETAS.forEach(function (k) { if (estado[k]) ps.push(k + '=' + encodeURIComponent(estado[k])); });
    if (estado.q) ps.push('q=' + encodeURIComponent(estado.q));
    if (estado.vista === 'tabla') ps.push('vista=tabla');
    var query = ps.length ? '?' + ps.join('&') : '';
    // Queda guardada para que la ficha de empresa pueda volver a estos mismos resultados.
    try { sessionStorage.setItem('tc-directorio', query); } catch (err) { /* sin storage (modo privado) */ }
    try {
      history.replaceState(null, '', (query || location.pathname) + location.hash);
    } catch (err) {
      /* file:// y algunos previews no permiten tocar el historial. */
    }
  }

  function render() {
    palabras = estado.q ? normalizar(estado.q).split(/\s+/) : [];
    var visibles = 0;
    fichas.forEach(function (el) {
      var ok = pasa(el, null);
      el.hidden = !ok;
      var fila = filas[el.getAttribute('data-slug')];
      if (fila) fila.hidden = !ok;
      if (ok) visibles++;
    });

    // Conteo facetado: cada opción cuenta lo que quedaría al elegirla, con los demás filtros puestos.
    var grupos = {};
    controles.forEach(function (c) {
      var k = c.getAttribute('data-filtro');
      var v = c.getAttribute('data-valor');
      var n = 0;
      fichas.forEach(function (el) {
        if (pasa(el, k) && (v === '' || el.getAttribute('data-' + k) === v)) n++;
      });
      (grupos[k] = grupos[k] || []).push({ control: c, valor: v, n: n });
    });
    Object.keys(grupos).forEach(function (k) {
      var max = 0;
      grupos[k].forEach(function (o) { if (o.valor !== '' && o.n > max) max = o.n; });
      grupos[k].forEach(function (o) {
        var activo = estado[k] === o.valor;
        var attr = o.control.getAttribute('role') === 'switch' ? 'aria-checked' : 'aria-pressed';
        o.control.setAttribute(attr, activo ? 'true' : 'false');
        var num = o.control.querySelector('.n');
        if (num) num.textContent = o.n;
        var barra = o.control.querySelector('.barra i');
        if (barra) barra.style.width = (max ? o.n / max * 100 : 0) + '%';
        if (o.n === 0 && !activo) o.control.setAttribute('aria-disabled', 'true');
        else o.control.removeAttribute('aria-disabled');
      });
    });

    conteo.innerHTML = '<strong>' + visibles + '</strong> '
      + (visibles === fichas.length ? 'empresas' : 'de ' + fichas.length + ' empresas');

    activos.textContent = '';
    FACETAS.forEach(function (k) {
      if (!estado[k]) return;
      var c = control(k, estado[k]);
      var texto = c.getAttribute('data-etiqueta') || c.querySelector('span').textContent;
      activos.appendChild(chipActivo(texto, function () { estado[k] = ''; }));
    });
    if (estado.q) {
      activos.appendChild(chipActivo('“' + estado.q + '”', function () { fijarBusqueda(''); }));
    }
    var nFacetas = FACETAS.filter(function (k) { return !!estado[k]; }).length;
    limpiar.hidden = nFacetas === 0 && !estado.q;
    insignia.textContent = nFacetas;
    insignia.hidden = nFacetas === 0;

    var esTabla = estado.vista === 'tabla';
    vacio.hidden = visibles > 0;
    lista.hidden = esTabla || visibles === 0;
    tabla.hidden = !esTabla || visibles === 0;
    botonesVista.forEach(function (b) {
      b.setAttribute('aria-pressed', b.getAttribute('data-vista') === estado.vista ? 'true' : 'false');
    });

    guardarUrl();
  }

  function limpiarTodo() {
    FACETAS.forEach(function (k) { estado[k] = ''; });
    fijarBusqueda('');
    render();
    buscar.focus();
  }

  // Estado inicial desde la URL: solo se aceptan valores que tienen un control en la página.
  var params = new URLSearchParams(location.search);
  FACETAS.forEach(function (k) {
    var v = params.get(k);
    if (v && control(k, v)) estado[k] = v;
  });
  if (params.get('q')) fijarBusqueda(params.get('q').slice(0, 80));
  if (params.get('vista') === 'tabla') estado.vista = 'tabla';
  var conFiltros = estado.q || estado.vista === 'tabla' || FACETAS.some(function (k) { return !!estado[k]; });

  controles.forEach(function (c) {
    c.addEventListener('click', function () {
      if (c.getAttribute('aria-disabled') === 'true') return;
      var k = c.getAttribute('data-filtro');
      var v = c.getAttribute('data-valor');
      estado[k] = estado[k] === v ? '' : v;
      render();
    });
  });

  buscar.addEventListener('input', function () {
    fijarBusqueda(buscar.value);
    render();
  });

  if (heroForm) {
    heroForm.addEventListener('submit', function (ev) {
      ev.preventDefault();
      fijarBusqueda(heroInput.value);
      render();
      directorio.scrollIntoView();
    });
  }

  limpiar.addEventListener('click', limpiarTodo);
  d.getElementById('vacio-limpiar').addEventListener('click', limpiarTodo);

  botonesVista.forEach(function (b) {
    b.addEventListener('click', function () {
      estado.vista = b.getAttribute('data-vista');
      render();
    });
  });

  // Atajos del hero (cerros y rubros): filtran en el lugar en vez de recargar la página.
  aArray(d.querySelectorAll('[data-atajo]')).forEach(function (a) {
    a.addEventListener('click', function (ev) {
      var u = new URLSearchParams((a.getAttribute('href') || '').split('#')[0].split('?')[1] || '');
      ev.preventDefault();
      FACETAS.forEach(function (k) {
        var v = u.get(k);
        estado[k] = v && control(k, v) ? v : '';
      });
      fijarBusqueda('');
      render();
      directorio.scrollIntoView();
    });
  });

  // "/" lleva al buscador, como en la mayoría de los catálogos.
  d.addEventListener('keydown', function (ev) {
    if (ev.key !== '/' || ev.ctrlKey || ev.metaKey || ev.altKey) return;
    var t = ev.target;
    if (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable) return;
    ev.preventDefault();
    var enVista = heroInput && heroInput.getBoundingClientRect().bottom > 0;
    (enVista ? heroInput : buscar).focus();
  });

  // Panel de filtros: siempre abierto en escritorio; en pantallas chicas se despliega a pedido.
  var escritorio = window.matchMedia('(min-width: 960px)');
  function sincronizarPanel() { if (escritorio.matches) panel.open = true; }
  if (escritorio.addEventListener) escritorio.addEventListener('change', sincronizarPanel);
  sincronizarPanel();

  render();

  // Un enlace compartido con filtros y sin #ancla abre directo en los resultados.
  if (conFiltros && !location.hash) {
    setTimeout(function () {
      directorio.scrollIntoView({ behavior: 'auto', block: 'start' });
    }, 60);
  }
})();
</script>
"""


def pagina_index(empresas: list[dict], data: dict, base: str) -> str:
    total = len(empresas)
    c_prov = contar(empresas, "provincia", PROVINCIAS)
    c_vert = contar(empresas, "vertical", list(VERTICALES))
    c_ofer = contar(empresas, "tipo_oferta", list(OFERTAS))
    exportan = sum(1 for x in empresas if x.get("exporta") == "si")
    rubros_cubiertos = sum(1 for n in c_vert.values() if n)
    instituciones = len(data.get("instituciones", []))
    ultima = max(x["ultima_revision"] for x in empresas)

    # El directorio va en orden alfabético; el resto del sitio sigue ordenado por provincia.
    orden = sorted(empresas, key=lambda x: normalizar(x["nombre"]))
    tarjetas = "\n".join(tarjeta(x, "", i) for i, x in enumerate(orden))
    filas = "\n".join(fila(x, "") for x in orden)
    atajos = "".join(
        f'<a href="?v={k}#directorio" data-atajo>{e(VERTICALES[k])}</a>' for k, _ in por_cantidad(c_vert)[:3]
    ) + '<a href="?x=1#directorio" data-atajo>Exportadoras</a>'

    # Solo cifras que el JSON sostiene: nada de "tecnologías" contadas a ojo ni provincias obvias.
    registro = [
        ("Empresas publicadas", total),
        ("Exportan", exportan),
        ("Rubros con empresas", rubros_cubiertos),
        ("Instituciones", instituciones),
    ]
    registro_html = "".join(f"<div><dt>{t}</dt><dd>{n}</dd></div>" for t, n in registro)
    registro_html += (f'<div><dt>Última revisión</dt><dd class="registro-fecha">'
                      f'<time datetime="{e(ultima)}">{fecha_corta(ultima)}</time></dd></div>')
    check = ICONO["check"]

    contenido = f"""<section class="hero" aria-labelledby="titulo-hero">
  {curvas()}
  <div class="envoltura">
    <div class="hero-grilla">
      <div class="hero-texto">
        <p class="sobretitulo aparece" style="--i:0"><span class="pulso" aria-hidden="true"></span>Directorio verificado · Mendoza · San Juan · San Luis</p>
        <h1 id="titulo-hero" class="aparece" style="--i:1">La tecnología de Cuyo, <em>empresa por empresa.</em></h1>
        <p class="bajada aparece" style="--i:2">{total} empresas de tecnología con ficha comparable: qué hacen, con qué stack trabajan, a quién le venden y cómo contactarlas.</p>
        <form class="buscador aparece solo-js" style="--i:3" id="hero-buscador" role="search" action="#directorio">
          <label for="q-hero">Buscá por empresa, tecnología o rubro</label>
          <div class="buscador-campo">{ICONO["lupa"]}<input id="q-hero" name="q" type="search" placeholder="Ej.: .NET, IoT, minería, San Juan" autocomplete="off" spellcheck="false"><kbd aria-hidden="true">/</kbd><button class="boton" type="submit">Buscar</button></div>
        </form>
        <p class="atajos aparece solo-js" style="--i:4"><span>Atajos:</span>{atajos}</p>
      </div>
      {cordillera(c_prov)}
    </div>
    <dl class="registro aparece" style="--i:5">{registro_html}</dl>
  </div>
</section>

<section class="porque" aria-labelledby="titulo-porque">
  <div class="envoltura">
    <div class="seccion-cabecera">
      <h2 id="titulo-porque">Un listado de socios no alcanza para ver el ecosistema.</h2>
      <p>Mendoza tiene su polo. San Juan tiene su consorcio. San Luis tiene su parque. Necesitábamos un mapa mejor para conocernos, conectar y hacer negocios.</p>
    </div>
    <div class="porque-grilla">
      <article class="porque-item"><span class="porque-num" aria-hidden="true">01</span><h3>Fichas comparables</h3><p>Cada ficha responde lo mismo: rubro, tipo de oferta, stack, mercados y contacto. Se pueden comparar sin abrir veinte sitios distintos.</p></article>
      <article class="porque-item"><span class="porque-num" aria-hidden="true">02</span><h3>Datos chequeables</h3><p>Contrastamos contra el sitio de la empresa. Cada ficha dice cuándo fue la última revisión y si la descripción fue inferida.</p></article>
      <article class="porque-item"><span class="porque-num" aria-hidden="true">03</span><h3>El filtro vive en la URL</h3><p>Provincia, rubro, tipo de oferta, exportación y búsqueda libre. El filtro queda en la URL, así se comparte un enlace concreto.</p></article>
    </div>
  </div>
</section>

<section class="directorio" id="directorio" aria-labelledby="titulo-directorio">
  <div class="envoltura">
    <div class="seccion-cabecera">
      <h2 id="titulo-directorio">Directorio</h2>
      <p>{total} fichas ordenadas alfabéticamente. Todas revisadas a mano; la fecha de cada revisión está en la ficha.</p>
    </div>
    <div class="directorio-grilla">
      {filtros_html(c_prov, c_vert, c_ofer, total, exportan)}
      <div class="resultados">
        <div class="resultados-barra solo-js">
          <label class="buscar-dir">{ICONO["lupa"]}<span class="vo">Buscar en el directorio</span><input id="buscar" type="search" placeholder="Buscar en las {total} fichas" autocomplete="off" spellcheck="false"></label>
          <div class="vista" role="group" aria-label="Vista del directorio">
            <button type="button" data-vista="fichas" aria-pressed="true">{ICONO["fichas"]}Fichas</button>
            <button type="button" data-vista="tabla" aria-pressed="false">{ICONO["tabla"]}Tabla</button>
          </div>
        </div>
        <div class="estado-filtros">
          <p class="conteo" id="conteo" aria-live="polite"><strong>{total}</strong> empresas</p>
          <div class="activos solo-js" id="activos"></div>
          <button type="button" class="limpiar solo-js" id="limpiar" hidden>Limpiar filtros</button>
        </div>
        <ul class="fichas" id="lista-fichas" role="list">
{tarjetas}
        </ul>
        <div class="tabla-envoltura" id="tabla" role="region" aria-label="Tabla de empresas" tabindex="0" hidden>
          <table class="tabla">
            <caption>Comparación rápida de las empresas filtradas</caption>
            <thead><tr><th scope="col">Empresa</th><th scope="col">Rubro</th><th scope="col">Oferta</th><th scope="col">Provincia</th><th scope="col">Exporta</th><th scope="col">Stack</th></tr></thead>
            <tbody>
{filas}
            </tbody>
          </table>
        </div>
        <div class="vacio" id="vacio" hidden>
          {ILUSTRACION_VACIO}
          <h3>No hay empresas con esos filtros</h3>
          <p>Probá con menos filtros o con otra palabra. Si conocés una empresa que debería estar, avisanos.</p>
          <div class="vacio-acciones"><button type="button" class="boton" id="vacio-limpiar">Limpiar filtros</button><a class="boton boton--fantasma" href="#sumar">Sumar una empresa</a></div>
        </div>
      </div>
    </div>
  </div>
</section>

<section class="sumar" id="sumar" aria-labelledby="titulo-sumar">
  <div class="envoltura">
    <div class="sumar-caja">
      <div>
        <p class="sobretitulo">Sumá tu empresa</p>
        <h2 id="titulo-sumar">¿Tu empresa está en el mapa?</h2>
        <p>Si tu empresa es de Cuyo y trabaja en tecnología, tiene que estar acá. No hay alta automática y no se cobra por figurar: la revisamos a mano contra tu sitio, con fuente y fecha.</p>
        <a class="boton" href="mailto:techcuyo@gmail.com?subject=Alta%20o%20correcci%C3%B3n%20de%20ficha">{ICONO["mail"]}Escribinos a techcuyo@gmail.com</a>
        <p class="nota">La fecha de revisión queda visible en la ficha. Los logos son propiedad de cada empresa: se muestran para identificarla y se retiran a pedido.</p>
      </div>
      <div class="lista-check">
        <h3>Qué mandar</h3>
        <ul>
          <li>{check}<span>Nombre y sitio web</span></li>
          <li>{check}<span>Ciudad y provincia</span></li>
          <li>{check}<span>Rubro y tipo de oferta</span></li>
          <li>{check}<span>Una descripción de hasta {MAX_DESC} caracteres</span></li>
          <li>{check}<span>Stack, mercados y contacto público <small>(opcional)</small></span></li>
        </ul>
      </div>
      <svg class="sumar-cerros" viewBox="0 0 560 120" aria-hidden="true" focusable="false"><path d="M0 120 110 40l50 38 70-70 90 80 50-30 70 52 60-28 60 38v0z" fill="currentColor"/></svg>
    </div>
  </div>
</section>
{JS_DIRECTORIO}"""

    return render_base(
        base,
        titulo="Tech Cuyo — las empresas de tecnología de Mendoza, San Juan y San Luis",
        descripcion=f"Directorio de {total} empresas de tecnología de Cuyo: software, SaaS, datos, infraestructura, IoT y consultoría en Mendoza, San Juan y San Luis. Fichas comparables, buscador y filtros.",
        contenido=contenido,
        root="",
        activo="inicio",
        ruta="",
    )


def pagina_ficha(x: dict, base: str) -> str:
    filas = []
    razon = x.get("razon_social")
    if razon and normalizar(razon) != normalizar(x["nombre"]):
        filas.append(("Razón social", e(razon)))
    filas.append(("Rubro", e(VERTICALES[x["vertical"]])))
    filas.append(("Tipo de oferta", e(OFERTAS[x["tipo_oferta"]])))
    if x.get("stack"):
        filas.append(("Stack", '<div class="stack-list">' + "".join(f"<span>{e(s)}</span>" for s in x["stack"]) + "</div>"))
    else:
        filas.append(("Stack", "No publicado"))

    if x.get("exporta") == "si":
        mercados = ", ".join(x.get("mercados") or [])
        valor_exporta = "Sí" + (f" — {e(mercados)}" if mercados else "")
    elif x.get("exporta") == "no":
        valor_exporta = "No"
    else:
        valor_exporta = "No declarado"
    filas.append(("Exporta", valor_exporta))

    contactos = []
    if x.get("web"):
        contactos.append(("Sitio", f'<a href="{e(url_externa(x["web"]))}" target="_blank" rel="noopener noreferrer">{e(x["web"])}</a>'))
    if x.get("linkedin"):
        contactos.append(("LinkedIn", f'<a href="{e(url_externa(x["linkedin"]))}" target="_blank" rel="noopener noreferrer">{e(x["linkedin"])}</a>'))

    cont = x.get("contacto") or {}
    if cont.get("email"):
        contactos.append(("Email", f'<a href="mailto:{e(cont["email"])}">{e(cont["email"])}</a>'))
    if cont.get("telefono"):
        contactos.append(("Teléfono", f'<strong>{e(cont["telefono"])}</strong>'))
    if cont.get("formulario"):
        contactos.append(("Formulario", f'<a href="{e(url_externa(cont["formulario"]))}" target="_blank" rel="noopener noreferrer">Formulario en el sitio</a>'))

    if contactos:
        contacto_html = "\n".join(
            f'        <div class="contact-item"><span>{k}</span>{v}</div>'
            for k, v in contactos
        )
    else:
        contacto_html = '        <p class="contact-empty">No hay datos de contacto públicos. El sitio de la empresa es el canal disponible.</p>'

    conf = x.get("confianza") or {}
    inferida = conf.get("descripcion") == "inferida"
    if inferida:
        sello = '<span class="sello sello--inferida">Descripción inferida del sitio</span>'
        nota_confianza = "La descripción se infirió del sitio y puede estar incompleta."
    else:
        sello = '<span class="sello">Datos verificados en el sitio</span>'
        nota_confianza = "La descripción y los datos de contacto se contrastaron contra el sitio de la empresa."

    exporta_chip = '<span class="tag tag-exp">Exporta</span>' if x.get("exporta") == "si" else ""
    filas_html = "\n".join(f"        <dt>{k}</dt><dd>{v}</dd>" for k, v in filas)

    contenido = f"""<article class="ficha">
  <a class="back-link" href="../index.html#directorio">← Volver al directorio</a>
  <header class="ficha-head">
    {marca(x, "../", "lg")}
    <div class="ficha-head-text">
      <p class="eyebrow">{e(VERTICALES[x['vertical']])}</p>
      <h1>{e(x['nombre'])}</h1>
      <p class="ficha-sub">{e(x['ciudad'])} · {e(x['provincia'])}</p>
    </div>
  </header>
  <div class="ficha-chips">
    <span class="tag">{e(VERTICALES[x['vertical']])}</span>
    <span class="tag">{e(OFERTAS[x['tipo_oferta']])}</span>
    {exporta_chip}
  </div>
  <p class="ficha-lead">{e(x['descripcion'])}</p>
  <div class="ficha-grid">
    <section class="ficha-panel ficha-main" aria-labelledby="datos-titulo">
      <h2 id="datos-titulo">Datos de la empresa</h2>
      <dl class="data-list">
{filas_html}
      </dl>
    </section>
    <aside class="ficha-side">
      <section class="ficha-panel" aria-labelledby="contacto-titulo">
        <h2 id="contacto-titulo">Contacto</h2>
        <div class="contact-list">
{contacto_html}
        </div>
      </section>
      <section class="ficha-panel" aria-labelledby="confianza-titulo">
        <h2 id="confianza-titulo">Confianza</h2>
        {sello}
        <p class="review-date">Última revisión: {e(x['ultima_revision'])}</p>
        <p class="ficha-note">{nota_confianza} ¿Sos parte de {e(x['nombre'])} y hay algo para corregir? <a href="mailto:techcuyo@gmail.com?subject=Correcci%C3%B3n%20de%20ficha">Escribinos</a>.</p>
      </section>
    </aside>
  </div>
</article>"""

    return render_base(
        base,
        titulo=f"{x['nombre']} — {VERTICALES[x['vertical']]} en {x['provincia']} · Tech Cuyo",
        descripcion=x["descripcion"],
        contenido=contenido,
        root="../",
        activo="inicio",
        ruta=f"empresa/{x['slug']}.html",
    )


def pagina_ecosistema(data: dict, base: str) -> str:
    inst = data.get("instituciones", [])
    grupos = [
        ("cámara", "Cámaras y asociaciones"),
        ("consorcio", "Consorcios"),
        ("parque", "Parques tecnológicos"),
        ("ecosistema", "Programas y redes"),
        ("evento", "Eventos"),
        ("red", "Redes federales"),
        ("universidad", "Universidades"),
    ]
    bloques = []
    for clave, titulo in grupos:
        items = [i for i in inst if i.get("tipo") == clave]
        if not items:
            continue
        tarjetas = []
        for i in items:
            dom = ""
            if i.get("web"):
                dom = f'<a class="eco-dom" href="{e(url_externa(i["web"]))}" target="_blank" rel="noopener noreferrer">{e(i["web"])}</a>'
            tarjetas.append(
                f'        <article class="eco-card"><h3>{e(i["nombre"])}</h3><p>{e(i["detalle"])}</p>{dom}</article>'
            )
        bloques.append(
            f"""<section class="eco-group">
  <div class="eco-head"><h2><span class="eco-count">{len(items)}</span>{e(titulo)}</h2></div>
  <div class="eco-grid">
{chr(10).join(tarjetas)}
  </div>
</section>"""
        )

    camaras = sum(1 for i in inst if i.get("tipo") == "cámara")
    universidades = sum(1 for i in inst if i.get("tipo") == "universidad")

    contenido = f"""<section class="eco-hero">
  <p class="eyebrow">El ecosistema</p>
  <h1>Las instituciones que sostienen el sector tech de Cuyo.</h1>
  <p>Cámaras, consorcios, parques, programas y universidades de Mendoza, San Juan y San Luis. Las listamos aparte de las empresas a propósito ;)</p>
  <div class="eco-meta">
    <span class="tag">{len(inst)} instituciones</span>
    <span class="tag">{camaras} cámaras</span>
    <span class="tag">{universidades} universidades</span>
  </div>
</section>
{chr(10).join(bloques)}"""

    return render_base(
        base,
        titulo="Ecosistema tech de Cuyo — cámaras, parques y universidades · Tech Cuyo",
        descripcion="Cámaras, consorcios, parques tecnológicos, programas y universidades del ecosistema tech de Mendoza, San Juan y San Luis.",
        contenido=contenido,
        root="",
        activo="eco",
        ruta="ecosistema.html",
    )


def sitemap(publicadas: list[dict]) -> str:
    """El directorio se descubre por Google: sin sitemap, las 31 fichas tardan meses."""
    urls = [
        (f"{SITIO_URL}/", max(x["ultima_revision"] for x in publicadas)),
        (f"{SITIO_URL}/ecosistema.html", max(x["ultima_revision"] for x in publicadas)),
    ]
    urls += [(f"{SITIO_URL}/empresa/{x['slug']}.html", x["ultima_revision"]) for x in publicadas]
    filas = "\n".join(
        f"  <url><loc>{e(u)}</loc><lastmod>{e(f)}</lastmod></url>" for u, f in urls
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{filas}\n</urlset>\n"
    )


def robots() -> str:
    return f"User-agent: *\nAllow: /\n\nSitemap: {SITIO_URL}/sitemap.xml\n"


def pagina_404(base: str, total: int) -> str:
    """Vercel sirve 404.html para cualquier ruta que no exista: usamos rutas absolutas."""
    contenido = f"""<section class="section" style="padding-top:clamp(40px,8vw,96px)">
  <div class="section-head centrado">
    <p class="eyebrow">Error 404</p>
    <h2>Esta página no existe (o cambió de lugar).</h2>
    <p>Las {total} fichas del directorio y el ecosistema siguen donde estaban.</p>
  </div>
  <p class="ficha-chips">
    <a class="tag" href="/">Ir al directorio</a>
    <a class="tag" href="/ecosistema.html">Ver el ecosistema</a>
  </p>
</section>"""
    return render_base(
        base,
        titulo="Página no encontrada · Tech Cuyo",
        descripcion="La página que buscás no existe. Volvé al directorio de empresas tech de Cuyo.",
        contenido=contenido,
        root="/",
        activo="",
        ruta=None,
    )


def render_base(
    base: str, *, titulo: str, descripcion: str, contenido: str, root: str, activo: str, ruta: str | None
) -> str:
    """`ruta` es el path público de la página ("", "ecosistema.html", "empresa/<slug>.html").

    canonical y og:url tienen que ser la URL absoluta que responde 200 sin redirect: el apex,
    que es el que Vercel sirve sin salto (`www` redirige 308 acá). `None` = página que no se
    indexa (404): se omite la etiqueta en vez de declarar una canónica falsa.
    """
    url_canonica = f"{SITIO_URL}/{ruta}" if ruta is not None else ""
    tags_url = (
        f'<link rel="canonical" href="{e(url_canonica)}">\n'
        f'<meta property="og:url" content="{e(url_canonica)}">'
        if url_canonica
        else ""
    )
    return (
        base.replace("__TITULO__", e(titulo))
        .replace("__DESCRIPCION__", e(descripcion))
        .replace("__TAGS_URL__\n", tags_url + "\n" if tags_url else "")
        .replace("__CSS__", root + "estilos.css")
        .replace("__ROOT__", root)
        .replace("__CONTENIDO__", contenido)
        .replace("__GTM_HEAD__", GTM_HEAD)
        .replace("__GTM_BODY__", GTM_BODY)
        # La sección activa se marca con aria-current (la cabecera lo usa también para el estilo):
        # "page" cuando el enlace es la página misma, "true" cuando es la sección que la contiene.
        .replace("__NAV_INICIO__", ' aria-current="true"' if activo == "inicio" else "")
        .replace("__NAV_ECO__", ' aria-current="page"' if activo == "eco" else "")
    )


def main() -> int:
    global LOGOS
    data = cargar()
    LOGOS = cargar_logos()
    todas = data["empresas"]
    publicadas = [x for x in todas if x.get("estado") == "publicada"]
    publicadas.sort(key=lambda x: (PROVINCIAS.index(x["provincia"]), x["nombre"]))

    errores = validar(todas)
    if errores:
        print("ERRORES DE VALIDACIÓN:")
        for err in errores:
            print("  ✗", err)
        return 1

    base = (PLANTILLAS / "base.html").read_text(encoding="utf-8")

    if SITIO.exists():
        shutil.rmtree(SITIO)
    (SITIO / "empresa").mkdir(parents=True)

    (SITIO / "estilos.css").write_text((RAIZ / "estilos.css").read_text(encoding="utf-8"), encoding="utf-8")
    if DIR_LOGOS.exists():
        shutil.copytree(DIR_LOGOS, SITIO / "logos")
    (SITIO / "index.html").write_text(pagina_index(publicadas, data, base), encoding="utf-8")
    (SITIO / "ecosistema.html").write_text(pagina_ecosistema(data, base), encoding="utf-8")
    for x in publicadas:
        (SITIO / "empresa" / f"{x['slug']}.html").write_text(pagina_ficha(x, base), encoding="utf-8")

    (SITIO / "404.html").write_text(pagina_404(base, len(publicadas)), encoding="utf-8")
    (SITIO / "sitemap.xml").write_text(sitemap(publicadas), encoding="utf-8")
    (SITIO / "robots.txt").write_text(robots(), encoding="utf-8")

    pendientes = []
    for archivo in SITIO.rglob("*.html"):
        if re.search(r"__[A-Z_]+__", archivo.read_text(encoding="utf-8")):
            pendientes.append(archivo.relative_to(SITIO).as_posix())
    if pendientes:
        print("ERROR: placeholders sin reemplazar en:", ", ".join(pendientes))
        return 1

    borradores = [x for x in todas if x.get("estado") == "borrador"]
    archivadas = [x for x in todas if x.get("estado") == "archivada"]
    print(f"OK · {len(publicadas)} fichas publicadas · {len(borradores)} en borrador · {len(archivadas)} archivadas")
    for p in PROVINCIAS:
        print(f"   {p}: {sum(1 for x in publicadas if x['provincia'] == p)}")
    print(f"   exportan: {sum(1 for x in publicadas if x.get('exporta') == 'si')}")
    print(f"   rubros con empresas: {sum(1 for n in contar(publicadas, 'vertical', list(VERTICALES)).values() if n)}")
    print(f"   ecosistema: {len(data.get('instituciones', []))} instituciones")
    print(f"   logos propios: {sum(1 for x in publicadas if x['slug'] in LOGOS)} de {len(publicadas)}")
    print(f"   páginas: {len(publicadas) + 3} html (incluye 404) + sitemap + robots")
    print(f"   salida: {SITIO}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
