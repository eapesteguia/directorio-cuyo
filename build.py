#!/usr/bin/env python3
"""Build del Directorio Tech Cuyo (marca: Tech Cuyo).

Lee datos/empresas.json y emite un sitio estático en site/:
  index.html            landing del directorio + listado con filtros
  empresa/<slug>.html   una ficha por empresa publicada
  ecosistema.html       cámaras, parques y universidades
  mapa-empresas-tech-cuyo.html  mapa de mercado: todas las empresas por rubro, descargable como imagen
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
from urllib.parse import quote

RAIZ = Path(__file__).parent
DATOS = RAIZ / "datos" / "empresas.json"
LOGOS_JSON = RAIZ / "datos" / "logos.json"
AMIGOS_JSON = RAIZ / "datos" / "sitios-amigos.json"
DIR_LOGOS = RAIZ / "logos"
PLANTILLAS = RAIZ / "plantillas"
SITIO = RAIZ / "site"

# Rubros: nombre visible + sinónimos con los que la industria los nombra (es/en). La clave es el
# slug que usan los datos; `alias` resuelve el rubro cuando llega por otro nombre (?v=agtech) y
# alimenta `site/rubros.json`, que es la base para las páginas por rubro.
RUBROS = {
    "software": ("Software", ["software a medida", "software factory", "desarrollo de software", "software development", "IT services"]),
    "saas": ("SaaS", ["software as a service", "suscripción", "suscripcion", "nube"]),
    "datos": ("Datos", ["data", "analytics", "business intelligence", "BI", "big data", "data science", "inteligencia artificial", "AI"]),
    "infraestructura": ("Infraestructura", ["infrastructure", "IaaS", "infrastructure as a service", "ISP", "datacenter", "hosting", "cloud", "redes", "conectividad"]),
    "seguridad": ("Seguridad", ["security", "ciberseguridad", "cybersecurity"]),
    "fintech": ("Fintech", ["pagos", "payments", "banca digital", "financial technology"]),
    "agro": ("Agro", ["agtech", "agritech", "agricultura", "agriculture", "agrifood", "agroindustria", "agricultura de precisión", "wine tech", "viticultura", "vino", "enoturismo"]),
    "biotech": ("Biotech", ["biotecnología", "biotecnologia", "biotechnology", "biomateriales", "biotech research"]),
    "construccion": ("Construcción", ["construccion", "contech", "construction", "construction tech", "proptech", "obras"]),
    "cleantech": ("Cleantech", ["clean tech", "energía", "energia", "energy", "sustentabilidad", "ambiente", "environment", "climatetech"]),
    "mineria": ("Minería", ["mineria", "mining", "mining tech"]),
    "salud": ("Salud", ["health", "healthtech", "salud digital", "healthcare"]),
    "iot": ("IoT", ["internet de las cosas", "hardware", "sensores", "drones", "robótica", "robotica"]),
    "educacion": ("Educación", ["educacion", "education", "edtech", "e-learning"]),
    "ecommerce": ("E-commerce", ["comercio electrónico", "comercio electronico", "marketplace", "retail", "tienda online"]),
    "marketing": ("Marketing", ["adtech", "publicidad", "growth", "medios"]),
    "videojuegos": ("Videojuegos", ["gaming", "games", "game dev", "esports"]),
    "consultoria": ("Consultoría", ["consultoria", "consulting", "servicios profesionales"]),
    "rrhh": ("RRHH", ["recursos humanos", "human resources", "HR", "hrtech", "talento"]),
    "legal": ("Legal", ["legaltech", "legal tech", "estudios jurídicos", "estudio juridico", "derecho", "abogacía", "compliance"]),
    "turismo": ("Turismo", ["turismo tech", "tourism", "travel tech", "viajes", "turismo receptivo"]),
    "deportes": ("Deportes", ["sports tech", "sport tech", "sports", "deporte", "clubes deportivos"]),
}

VERTICALES = {k: nombre for k, (nombre, _) in RUBROS.items()}


def _clave_rubro(valor: str) -> str:
    """Normaliza un nombre de rubro: sin mayúsculas, sin acentos y sin signos."""
    s = unicodedata.normalize("NFKD", valor or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


# slug, nombre y sinónimos apuntan todos al mismo rubro: así `?v=agtech` cae en `agro`.
ALIAS_RUBRO = {}
for _k, (_nombre, _alias) in RUBROS.items():
    for _v in [_k, _nombre, *_alias]:
        ALIAS_RUBRO[_clave_rubro(_v)] = _k


def rubro_de(valor: str) -> str:
    """Slug canónico de un rubro escrito con cualquiera de sus nombres; "" si no existe."""
    return ALIAS_RUBRO.get(_clave_rubro(valor), "")


def sinonimos_rubro(slug: str) -> list[str]:
    """Sinónimos registrados para un rubro (sin el nombre visible ni el slug)."""
    nombre, alias = RUBROS[slug]
    propio = {_clave_rubro(nombre), _clave_rubro(slug)}
    return [a for a in alias if _clave_rubro(a) not in propio]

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
    "3d": "3D", "api": "APIs", "aws": "AWS", "azure": "Azure", "blockchain": "Blockchain", "chatbots": "Chatbots",
    "cloud": "Cloud", "comunidad": "Comunidad", "conectividad": "Conectividad", "cursos": "Cursos",
    "datos": "Datos", "devops": "DevOps", "dotnet": ".NET", "drones": "Drones", "ecommerce": "E-commerce",
    "electronica": "Electrónica", "erp": "ERP", "fibra": "Fibra óptica", "firma-digital": "Firma digital", "firmware": "Firmware",
    "flotas": "Gestión de flotas", "genexus": "GeneXus", "gestion-documental": "Gestión documental", "godot": "Godot", "govtech": "GovTech",
    "hardware": "Hardware", "ia": "IA", "iiot": "IIoT", "instrumentacion": "Instrumentación",
    "iot": "IoT", "isp": "ISP", "java": "Java", "low-code": "Low-code", "machine-learning": "Machine learning",
    "microsoft": "Microsoft", "mikrotik": "MikroTik", "mobile": "Mobile", "odoo": "Odoo",
    "oil-gas": "Oil & gas", "postgresql": "PostgreSQL", "power-platform": "Power Platform", "qr": "QR", "react": "React",
    "redis": "Redis", "redes": "Redes", "robotica": "Robótica", "saas": "SaaS", "sap": "SAP", "seguridad-electronica": "Seguridad electrónica",
    "satelital": "Internet satelital", "wifi": "WiFi", "sdn": "Redes SDN",
    "sensores": "Sensores", "seguridad": "Seguridad", "totvs": "TOTVS", "unity": "Unity", "vr": "Realidad virtual",
}

# Node.js se muestra como «Node.js» y no como «Node»: en un directorio el nombre solo no dice
# que sea el runtime y no una herramienta de diseño de grafos.
STACK["nodejs"] = "Node.js"

# En la página de empresa el stack se parte en dos: plataformas, lenguajes y productos concretos
# ("Tecnologías") y todo lo demás ("Capacidades y sectores"). Cada slug de acá tiene que existir en STACK.
TECNOLOGIAS = {"aws", "azure", "blockchain", "dotnet", "genexus", "godot", "java", "low-code", "microsoft", "mikrotik", "nodejs", "odoo",
               "postgresql", "power-platform", "react", "redis", "sap", "totvs", "unity", "cloud", "api", "firmware"}
if TECNOLOGIAS - STACK.keys():
    raise SystemExit(f"TECNOLOGIAS con slugs que no están en STACK: {sorted(TECNOLOGIAS - STACK.keys())}")

# Campos que pueden llevar estado de confianza o fuente. Igual que STACK: uno que no está acá rompe
# el build, así la ficha nunca muestra una clave cruda.
CONFIANZA_CAMPOS = {
    "descripcion": "Descripción", "contacto": "Contacto", "exporta": "Exportación",
    "tipo_oferta": "Tipo de oferta", "vertical": "Rubro", "sitio": "Sitio", "stack": "Stack",
    "mercados": "Mercados", "razon_social": "Razón social", "anio_fundacion": "Año de fundación",
    "tamano": "Tamaño", "radicada_en": "Oficina en el PIC",
    "adquirida_por": "Empresa adquirente", "adquirida_en": "Año de la adquisición",
    "origen": "Origen en Cuyo",
    "cierre": "Cierre",
    "logros": "Reconocimientos",
    "personas": "Personas", "videos": "Video", "linkedin": "LinkedIn de la empresa",
    "instagram": "Instagram de la empresa",
}
ESTADOS_CONFIANZA = ("verificada", "declarada", "inferida")

# La empresa confirma los datos de su propia ficha. No es un estado de `confianza` —ahí manda la
# evidencia del directorio— sino la contracara: la voz de la empresa sobre el dato publicado. Se
# muestra como línea de origen en la tarjeta y como banda + fila en el panel de la ficha.
# Semántica y qué NO promete: `02_ficha.md` §2.7. Cómo llegó el dato, cerrado para que la banda no
# invente el canal: el texto se arma con este rótulo.
VIAS_VALIDACION = {
    "mail": "por mail",
    "formulario": "por formulario",
    "llamada": "por teléfono",
    "reunion": "en una reunión",
    "web": "desde su propio sitio",
}

# Origen en Cuyo: la empresa nació en la provincia —fundador documentado o prensa— aunque hoy no se
# pueda confirmar que siga operando ahí. Excepción a «el directorio publica donde opera hoy»: cambia
# la etiqueta de provincia por «Nacida en <provincia>» y suma una línea al panel
# de confianza. Sin este campo la provincia se sigue leyendo como sede actual.
ORIGEN_MOTIVOS = {"fundador", "prensa", "padron"}

# Motivos de cierre de una ficha histórica. Cerrado, igual que los rubros: el build frena si
# aparece uno que no está acá, para que la ficha no muestre un motivo inventado.
CIERRES = {
    "cerro": "Cerró sus operaciones",
    "absorbida": "Fue absorbida por otra empresa",
    "sin_actividad": "Dejó de operar",
}
# Rótulo corto para contar el archivo por motivo («absorbida: 1»), no para la ficha.
CIERRES_CORTO = {"cerro": "cerró", "absorbida": "absorbida", "sin_actividad": "sin actividad"}

# Vínculos entre una organización del ecosistema y una empresa o una persona del directorio.
# Es el dato que sostiene el mapa: sin tipo cerrado, cada relación es una frase suelta en `detalle`.
# `dirige` es el único que apunta a una persona (cargo dentro de la organización) y exige `rol`.
TIPOS_VINCULO = {
    "cubre": "publica notas sobre la empresa",     # medio → empresa
    "radica": "tiene oficina en el predio",        # parque → empresa
    "acelera": "la aceleró o la incubó",           # programa → empresa
    "apoya": "la respaldó como institución",       # red/programa → empresa
    "socia": "la empresa es socia",                # cámara → empresa
    "representa": "es la cara institucional de la empresa",  # organización → la empresa de la que es fundación/brazo
    "dirige": "una persona ocupa un cargo",         # organización → persona
}
UNIVERSO_ORIGEN = (None,) + tuple(sorted(ORIGEN_MOTIVOS))

# Leyenda del panel Confianza. AGENTS.md no define los tres estados uno por uno: el texto sale de su
# regla 2 ("Nunca inventar un dato... Si no hay fuente, la ficha queda en borrador"), del criterio
# del home ("Contrastamos contra el sitio de la empresa") y de cómo se cargaron los datos (lo
# "declarado" cita lo que la empresa informa de sí misma en un padrón o perfil).
LEYENDA_CONFIANZA = (
    "<b>Validada:</b> la empresa aportó los datos. "
    "<b>Verificada:</b> la contrastamos contra el sitio oficial o redes. "
    "<b>Declarada:</b> la informa la empresa en otra fuente pública. "
    "<b>Inferida:</b> la dedujimos y puede estar incompleta. "
    "Sin fuente, un dato no se publica."
)

MESES =["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

# Dominio público del sitio (ADR-016). Se usa para sitemap y canonical.
SITIO_URL = "https://techcuyo.ar"

# Ruta pública del mapa de mercado. Se nombra una sola vez porque la usan el build, los enlaces del
# nav, el canonical, el JSON-LD, el sitemap y `llms.txt`: un slug escrito a mano en seis lugares es
# un enlace muerto esperando. Antes era `mapa.html`; `REDIRECTS` conserva la URL vieja.
PAGINA_MAPA = "mapa-empresas-tech-cuyo.html"

# El archivo se llama como se busca, igual que el mapa: tipo de página + sujeto + lugar. El
# nombre corto `archivo.html` queda como 301 en vercel.json para los enlaces ya compartidos.
PAGINA_ARCHIVO = "archivo-empresas-tech-cuyo.html"

# Google Analytics 4, cargado directo con gtag.js. Excepción documentada a la regla 4 (cero recursos
# externos): es la única dependencia remota del sitio, decidida para medir audiencia.
#
# Hasta el 2026-12-04 iba por un contenedor de GTM (GTM-5THZZXB4). Se sacó porque la **medición
# mejorada** —clics de salida, desplazamientos, búsquedas, formularios, descargas— la ejecuta gtag.js,
# y a través del contenedor esos eventos no se disparaban nunca, con los toggles prendidos en GA4
# (medido: `typeof gtag === "undefined"`, cero `scroll`, cero `click`; `08_analitica.md` §6).
# Con la etiqueta directa el `G-...` queda escrito en el HTML: no es un secreto, es un identificador
# público del flujo, y a cambio desaparece el contenedor y toda su configuración.
# Para volver a GTM: reponer el contenedor en Google, cambiar este bloque por el loader y devolver
# `__MEDICION_HEAD__` en la plantilla. El contenedor quedó pausado, no borrado.
GA4_ID = "G-7SX0HHQCDY"

if GA4_ID and not re.fullmatch(r"G-[A-Z0-9]{6,12}", GA4_ID):
    raise SystemExit(f"GA4_ID inválido: {GA4_ID!r} (formato G-XXXXXXXXXX)")

MEDICION_HEAD = (
    # Tráfico interno: el navegador de Eze no cuenta. Se marca una sola vez por navegador con
    # https://techcuyo.ar/?interno=1 y se desmarca con ?interno=0. La marca vive en localStorage
    # (sobrevive a los cambios de IP, que es lo que rompe una regla por IP en GA4) y con el
    # navegador marcado el loader no se carga: no sale ningún hit a Google. Por eso la exclusión
    # no depende de configurar nada en la cuenta de Google.
    """<script>(function(w){try{
var m=/[?&]interno=([01])/.exec(location.search);
if(m)localStorage.setItem('tc-interno',m[1]==='1'?'1':'');
w.__tcInterno=localStorage.getItem('tc-interno')==='1';
}catch(e){}})(window);</script>"""
    + f"""<script>if(!window.__tcInterno){{var s=document.createElement('script');s.async=true;
s.src='https://www.googletagmanager.com/gtag/js?id={GA4_ID}';document.head.appendChild(s);
window.dataLayer=window.dataLayer||[];function gtag(){{window.dataLayer.push(arguments)}}
window.gtag=gtag;gtag('js',new Date());gtag('config','{GA4_ID}');
// Clic de salida, medido por nosotros y no por la "medición mejorada" de GA4: con los toggles
// prendidos, gtag.js registra sus listeners pero no emite el evento `click` de salida (medido el
// 2026-12-04 con Chromium, enlace normal y target=_blank: cero hits). Acá el evento se manda solo
// cuando el destino lleva `ref=techcuyo.ar`, y viaja con el slug de la ficha: es el dato que arma
// el ranking de "qué empresa se lleva los clics". Sin slug (índice, ecosistema) va vacío.
document.addEventListener('click',function(ev){{
  var a=ev.target&&ev.target.closest?ev.target.closest('a[href]'):null;
  if(!a)return;
  var href=a.href||'';
  if(href.indexOf('ref=techcuyo.ar')<0)return;
  var m=/\\/empresa\\/([^\\/]+)\\.html/.exec(location.pathname);
  var dominio='';try{{dominio=new URL(href).hostname}}catch(e){{}}
  gtag('event','clic_salida',{{empresa:m?m[1]:'',link_url:href,link_domain:dominio}});
}},{{capture:true}});}}</script>"""
    if GA4_ID
    else ""
)

PROVINCIAS = ["Mendoza", "San Juan", "San Luis"]
PROV_SLUG = {"Mendoza": "mendoza", "San Juan": "san-juan", "San Luis": "san-luis"}
MAX_DESC = 140

# CUIT, CUIL y DNI no se publican: son dato de referencia interna, no de ficha. El build frena
# si aparecen en un campo que se muestra (descripción o personas). Regla en `02_ficha.md` §2.1.4.
PII_PUBLICO = re.compile(r"\b(?:CUIT|CUIL|DNI)\b|\b\d{2}[-\s]?\d{8}[-\s]?\d\b", re.I)

# Correo del directorio: el único ajeno al dominio de la empresa que puede aparecer en una fuente
# publicada, porque lo escribimos nosotros. Cualquier otro correo en `fuentes` es el de alguien que
# escribió a pedir un cambio y no se publica (02_ficha.md §2.1.4).
CORREO_DIRECTORIO = "techcuyo@gmail.com"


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


# Todo enlace que saca al visitante del directorio se marca con ?ref=techcuyo.ar: es el dato que
# el sitio de destino ve en su analítica (y en sus logs) cuando le derivamos tráfico. Va por
# parámetro y no por UTM: el UTM pisa el canal del destino y ensucia la URL si alguien la copia.
REF = "ref=techcuyo.ar"

# target + rel de los enlaces salientes. Sin `noreferrer` a propósito: el Referer (sólo el origen,
# por la política strict-origin-when-cross-origin del navegador) es la vía pasiva por la que el
# destino también se entera; `noopener` alcanza para que la ventana nueva no toque la nuestra.
ATRIBUTOS_EXTERNO = ' target="_blank" rel="noopener"'

# Aviso para lectores de pantalla, como en las tarjetas del ecosistema: .vo queda oculto a la vista.
VO = '<span class="vo"> (se abre en otra pestaña)</span>'


URL_LIMPIA = re.compile(r"^https?://\S+$", re.I)
URL_CON_DETALLE = re.compile(r"^(https?://\S+)\s+\((.*)\)$", re.I | re.S)


def url_fuente(destino: str) -> tuple[str, str]:
    """Separa una `fuentes[].url` en (url, detalle).

    El campo es una URL, pero se cargó con el detalle pegado —`https://sitio (contexto de la fuente)`— y
    eso producía un `href` con espacios y paréntesis que no resolvía. Devuelve la parte enlazable y el
    detalle para mostrarlo como texto; si no es una URL, la url vuelve vacía y el llamador publica texto.
    """
    d = (destino or "").strip()
    if URL_LIMPIA.match(d):
        return d, ""
    m = URL_CON_DETALLE.match(d)
    if m:
        return m.group(1), m.group(2).strip()
    return "", d


def url_con_ref(u: str) -> str:
    """Agrega ?ref=techcuyo.ar sin tocar query ni fragmento que el destino ya traiga."""
    url = (u or "").strip()
    if not url or re.match(r"^(mailto:|tel:|/|#|\?)", url, re.I):
        return url
    url = url_externa(url)
    if not re.match(r"https?://", url, re.I):
        return url
    base, _, fragmento = url.partition("#")
    if re.search(r"[?&]ref=", base):
        return url
    separador = "&" if "?" in base else "?"
    return f"{base}{separador}{REF}" + (f"#{fragmento}" if fragmento else "")


def cargar() -> dict:
    with DATOS.open(encoding="utf-8") as f:
        return json.load(f)


def cargar_logos() -> dict[str, dict]:
    """Manifiesto de logos generado por herramientas/logos.py. Opcional: sin archivo, todo monograma."""
    if not LOGOS_JSON.exists():
        return {}
    return json.loads(LOGOS_JSON.read_text(encoding="utf-8")).get("logos", {})


def cargar_sitios_amigos() -> list[dict]:
    """Sitios amigos del pie: directorios o mapas regionales hermanos, no empresas ni auspiciantes.

    Las reglas editoriales viven acá, no en un checklist (regla 3): nombre acotado, URL https de un
    dominio ajeno, sin repetidos y con tope. Un archivo sin la clave `sitios` es un error de tipeo,
    no un pie vacío silencioso.
    """
    if not AMIGOS_JSON.exists():
        return []
    crudo = json.loads(AMIGOS_JSON.read_text(encoding="utf-8"))
    if "sitios" not in crudo:
        raise SystemExit("ERROR: datos/sitios-amigos.json no tiene la clave 'sitios'.")
    sitios = crudo["sitios"]
    errores: list[str] = []
    if len(sitios) > MAX_AMIGOS:
        errores.append(f"hay {len(sitios)} sitios y el máximo es {MAX_AMIGOS}")
    vistos: set[str] = set()
    for i, s in enumerate(sitios, 1):
        nombre = (s.get("nombre") or "").strip()
        url = (s.get("url") or "").strip()
        if not 0 < len(nombre) <= 40:
            errores.append(f"sitio {i}: 'nombre' vacío o de más de 40 caracteres")
        if not re.fullmatch(r"https://[\w-]+(\.[\w-]+)+(/\S*)?", url):
            errores.append(f"sitio {i} ({nombre}): 'url' tiene que ser https:// y un dominio con punto")
        elif "techcuyo.ar" in url:
            errores.append(f"sitio {i} ({nombre}): techcuyo.ar no puede ser su propio sitio amigo")
        elif url.split("?")[0].rstrip("/") in vistos:
            errores.append(f"sitio {i} ({nombre}): URL repetida")
        else:
            vistos.add(url.split("?")[0].rstrip("/"))
    if errores:
        raise SystemExit("ERRORES EN datos/sitios-amigos.json:\n" + "\n".join(f"  ✗ {err}" for err in errores))
    return sitios


LOGOS: dict[str, dict] = {}

# Sitios amigos del pie: directorios regionales hermanos, curados a mano. Igual que los logos, se
# cargan en main() y el pie no se emite si no hay ninguno. El tope es editorial: el pie del sitio
# no es un directorio de directorios.
AMIGOS: list[dict] = []
MAX_AMIGOS = 6

# El archivo solo existe cuando hay fichas históricas: el enlace del pie se emite desde main()
# y nunca se publica una página vacía.
HAY_ARCHIVO = False
CH_ARCHIVO = ""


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


def placa(x: dict, root: str, clase: str = "placa", etiqueta: str = "div", perezoso: bool = True,
          check: bool = False) -> str:
    """Placa de tamaño fijo con el logo (o la inicial). alt vacío: el nombre está al lado.

    `perezoso=False` para la placa grande de la página de empresa: está arriba de todo y no
    tiene sentido demorarla. `check=True` suma el sello de validación en la esquina: en la tarjeta
    la marca va dos veces —el sello sobre el logo y la línea de origen—, que es el experimento.
    """
    lg = logo_de(x)
    sello = (f'<span class="placa-check" role="img" aria-label="Validada por la empresa" '
             f'title="La empresa validó estos datos">{ICONO["check"]}</span>'
             if check else "")
    marca = " placa--validada" if check else ""
    if not lg:
        return (f'<{etiqueta} class="{clase}{marca}"><span class="monograma" aria-hidden="true">'
                f'{e(inicial(x["nombre"]))}</span>{sello}</{etiqueta}>')
    oscura = " placa--oscura" if lg["oscura"] else ""
    carga = ' loading="lazy"' if perezoso else ""
    return (f'<{etiqueta} class="{clase}{oscura}{marca}" style="--w:{lg["ancho"]}px">'
            f'<img src="{root}logos/{e(lg["archivo"])}" alt="" width="{lg["w"]}" height="{lg["h"]}"'
            f'{carga} decoding="async">{sello}</{etiqueta}>')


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
        if x.get("vertical"):
            canonico = rubro_de(x["vertical"])
            if not canonico:
                errores.append(f"{x.get('slug')}: vertical desconocida {x['vertical']}")
            elif canonico != x["vertical"]:
                x["vertical"] = canonico  # llegó con un sinónimo («agtech», «ConTech»): se normaliza
        if x.get("tipo_oferta") and x["tipo_oferta"] not in OFERTAS:
            errores.append(f"{x.get('slug')}: tipo_oferta desconocida {x['tipo_oferta']}")
        publico = " ".join([x["descripcion"]] + [f"{p.get('nombre','')} {p.get('rol','')}"
                                                 for p in x.get("personas") or []])
        if PII_PUBLICO.search(publico):
            errores.append(f"{x.get('slug')}: publica CUIT/CUIL/DNI (va en notas_internas)")
        for s in x.get("stack") or []:
            if s not in STACK:
                errores.append(f"{x.get('slug')}: stack desconocido {s!r} (agregá su etiqueta a STACK en build.py)")
        slugs_persona = set()
        for p in x.get("personas") or []:
            if not p.get("nombre") or not p.get("rol"):
                errores.append(f"{x.get('slug')}: persona sin nombre o sin rol {p.get('nombre')!r}")
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", p.get("slug") or ""):
                errores.append(f"{x.get('slug')}: persona sin slug válido {p.get('nombre')!r}")
            elif p["slug"] in slugs_persona:
                errores.append(f"{x.get('slug')}: persona repetida en la ficha ({p['slug']})")
            else:
                slugs_persona.add(p["slug"])
            if p.get("sello") and not isinstance(p["sello"], str):
                errores.append(f"{x.get('slug')}: sello de {p.get('nombre')!r} no es texto")
            if not (p.get("fuente") or p.get("fuente_url")):
                errores.append(f"{x.get('slug')}: persona sin fuente {p.get('nombre')!r} (no se publica)")
            for campo in ("desde", "hasta"):
                if p.get(campo) is not None and not (isinstance(p[campo], int) and 1900 <= p[campo] <= 2100):
                    errores.append(f"{x.get('slug')}: {campo} de {p.get('nombre')!r} tiene que ser un año")
            if isinstance(p.get("desde"), int) and isinstance(p.get("hasta"), int) and p["desde"] > p["hasta"]:
                errores.append(f"{x.get('slug')}: {p.get('nombre')!r} se fue antes de entrar")
            for r in p.get("enlaces") or []:
                if r.get("tipo") not in REDES:
                    errores.append(f"{x.get('slug')}: red desconocida {r.get('tipo')!r} (usar {', '.join(REDES)})")
                elif not (r.get("url") or "").startswith("http"):
                    errores.append(f"{x.get('slug')}: enlace sin URL en {p.get('nombre')!r}")
        for v in x.get("videos") or []:
            if not re.fullmatch(r"[\w-]{11}", v.get("youtube") or ""):
                errores.append(f"{x.get('slug')}: id de YouTube inválido {v.get('youtube')!r}")
            if not isinstance(v.get("segundo"), int):
                errores.append(f"{x.get('slug')}: video sin segundo de arranque ({v.get('youtube')})")
        for i, lg in enumerate(x.get("logros") or [], 1):
            if not (lg.get("titulo") or "").strip():
                errores.append(f"{x.get('slug')}: logro {i} sin título")
            if lg.get("tipo") not in TIPOS_LOGRO:
                errores.append(f"{x.get('slug')}: logro {i} con tipo desconocido {lg.get('tipo')!r} "
                               f"(usar {', '.join(TIPOS_LOGRO)})")
            if lg.get("anio") is not None and not (isinstance(lg["anio"], int) and 1900 <= lg["anio"] <= 2100):
                errores.append(f"{x.get('slug')}: logro {i} con año inválido {lg.get('anio')!r}")
            url_fuente = (lg.get("fuente") or {}).get("url") or ""
            if not re.match(r"https?://", url_fuente, re.I):
                errores.append(f"{x.get('slug')}: logro {i} sin fuente (no se publica)")
        for campo, estado in (x.get("confianza") or {}).items():
            if campo not in CONFIANZA_CAMPOS:
                errores.append(f"{x.get('slug')}: confianza de un campo desconocido {campo!r} (agregalo a CONFIANZA_CAMPOS)")
            if estado not in ESTADOS_CONFIANZA:
                errores.append(f"{x.get('slug')}: confianza {campo}={estado!r} (usar {', '.join(ESTADOS_CONFIANZA)})")
        for f in x.get("fuentes") or []:
            if f.get("campo") not in CONFIANZA_CAMPOS:
                errores.append(f"{x.get('slug')}: fuente de un campo desconocido {f.get('campo')!r} (agregalo a CONFIANZA_CAMPOS)")
            # Regla de privacidad (02_ficha.md §2.1.4): una fuente pública no cita el correo de una
            # persona. Se admite el del dominio de la empresa fichada y el del directorio; cualquier
            # otro es el mail de alguien que escribió, y eso no se publica.
            propios = {dominio(x["web"]).lower()} if x.get("web") else set()
            for correo in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", f.get("url") or ""):
                correo = correo.lower()
                if correo != CORREO_DIRECTORIO and correo.split("@")[-1] not in propios:
                    errores.append(f"{x.get('slug')}: la fuente publica un correo ajeno ({correo}): "
                                   "va sin el correo de la persona (02_ficha.md §2.1.4)")
        v = x.get("validada_por_empresa")
        if v is not None:
            # La marca dice «la empresa confirmó estos datos»: sin fecha y sin canal no hay nada que decir.
            if not isinstance(v, dict):
                errores.append(f"{x.get('slug')}: validada_por_empresa tiene que ser {{fecha, via}}")
            else:
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v.get("fecha") or "")):
                    errores.append(f"{x.get('slug')}: validada_por_empresa sin fecha ISO (AAAA-MM-DD)")
                if v.get("via") not in VIAS_VALIDACION:
                    errores.append(f"{x.get('slug')}: validada_por_empresa con via desconocida {v.get('via')!r} "
                                   f"(usar {', '.join(VIAS_VALIDACION)})")
                if x.get("estado") != "publicada":
                    errores.append(f"{x.get('slug')}: validada_por_empresa sólo en fichas publicadas")
                # La trazabilidad de la validación es interna: no se publica el nombre de quien
                # escribió ni el detalle de lo que compartió (02_ficha.md §2.1.4). El build exige
                # que la fecha quede anotada en `notas_internas`, que es lo que la sostiene.
                if v.get("fecha") and str(v.get("fecha")) not in (x.get("notas_internas") or ""):
                    errores.append(f"{x.get('slug')}: validada_por_empresa sin la fecha en notas_internas")
        if x.get("provincia") not in PROVINCIAS:
            errores.append(f"{x.get('slug')}: provincia inválida")
        if x.get("origen") is not None:
            if x["origen"] not in ORIGEN_MOTIVOS:
                errores.append(f"{x.get('slug')}: origen desconocido {x['origen']!r} (usar {', '.join(sorted(ORIGEN_MOTIVOS))})")
            elif (x.get("confianza") or {}).get("origen") != "verificada":
                errores.append(f"{x.get('slug')}: origen sin confianza «verificada» (es lo que sostiene la ficha)")
            elif not any(f.get("campo") == "origen" for f in x.get("fuentes") or []):
                errores.append(f"{x.get('slug')}: origen sin fuente (no se publica)")
    return errores


def validar_historica(empresas: list[dict]) -> list[str]:
    """Una ficha histórica se publica igual que las demás, pero con el cierre probado.

    Sin año, motivo y fuente no hay ficha: «dejó de operar» es un dato, no una impresión.
    Web no es obligatorio justamente porque la empresa puede haber apagado su sitio.
    """
    errores, slugs = [], set()
    for x in empresas:
        if x.get("estado") != "historica":
            continue
        for campo in ("nombre", "provincia", "ciudad", "vertical", "tipo_oferta", "descripcion", "ultima_revision"):
            if not x.get(campo):
                errores.append(f"{x.get('slug','?')} (histórica): falta {campo}")
        if x.get("slug") in slugs:
            errores.append(f"{x.get('slug')} (histórica): slug duplicado")
        slugs.add(x.get("slug"))
        if x.get("descripcion") and len(x["descripcion"]) > MAX_DESC:
            errores.append(f"{x.get('slug')} (histórica): descripcion {len(x['descripcion'])}>{MAX_DESC}")
        if x.get("vertical") and not rubro_de(x["vertical"]):
            errores.append(f"{x.get('slug')} (histórica): vertical desconocida {x['vertical']}")
        if x.get("tipo_oferta") and x["tipo_oferta"] not in OFERTAS:
            errores.append(f"{x.get('slug')} (histórica): tipo_oferta desconocida {x['tipo_oferta']}")
        for s in x.get("stack") or []:
            if s not in STACK:
                errores.append(f"{x.get('slug')} (histórica): stack desconocido {s!r}")
        cierre = x.get("cierre") or {}
        if not (isinstance(cierre.get("anio"), int) and 1900 <= cierre["anio"] <= 2100):
            errores.append(f"{x.get('slug')} (histórica): cierre sin año válido")
        if cierre.get("motivo") not in CIERRES:
            errores.append(f"{x.get('slug')} (histórica): motivo de cierre desconocido {cierre.get('motivo')!r} "
                           f"(usar {', '.join(CIERRES)})")
        if cierre.get("motivo") == "absorbida" and not x.get("adquirida_por"):
            errores.append(f"{x.get('slug')} (histórica): absorbida sin adquirida_por")
        fuente = cierre.get("fuente") or {}
        if not (fuente.get("url") or "").startswith("http") or not fuente.get("nombre"):
            errores.append(f"{x.get('slug')} (histórica): el cierre no tiene fuente (nombre + URL)")
        if x.get("provincia") not in PROVINCIAS:
            errores.append(f"{x.get('slug')} (histórica): provincia inválida")
    return errores


def validar_vinculos(data: dict) -> list[str]:
    """Los vínculos del ecosistema son datos, no copy: un slug roto o un tipo inventado frena el build."""
    errores: list[str] = []
    empresas = data.get("empresas") or []
    slugs_empresa = {x.get("slug") for x in empresas}
    slugs_persona = {p.get("slug") for x in empresas for p in (x.get("personas") or [])}
    for x in empresas:
        adq = x.get("adquirida_por_slug")
        if adq is not None and adq not in slugs_empresa:
            errores.append(f"{x.get('slug')}: adquirida_por_slug no existe ({adq})")
    for i in data.get("instituciones") or []:
        vistos = set()
        for v in i.get("vinculos") or []:
            tipo, empresa, persona = v.get("tipo"), v.get("empresa"), v.get("persona")
            donde = f"institución {i.get('nombre')!r}"
            if tipo not in TIPOS_VINCULO:
                errores.append(f"{donde}: tipo de vínculo desconocido {tipo!r}")
            if bool(empresa) == bool(persona):
                errores.append(f"{donde}: cada vínculo apunta a una empresa O a una persona {v}")
            if empresa and empresa not in slugs_empresa:
                errores.append(f"{donde}: la empresa {empresa!r} no existe")
            if persona:
                if persona not in slugs_persona:
                    errores.append(f"{donde}: la persona {persona!r} no existe")
                if not (v.get("rol") or "").strip():
                    errores.append(f"{donde}: vínculo con persona sin rol ({persona})")
            clave = (tipo, empresa or persona)
            if clave in vistos:
                errores.append(f"{donde}: vínculo repetido {clave}")
            vistos.add(clave)
            for campo in ("desde", "hasta"):
                if v.get(campo) is not None and not (isinstance(v[campo], int) and 1900 <= v[campo] <= 2100):
                    errores.append(f"{donde}: {campo} del vínculo {clave} tiene que ser un año")
            if isinstance(v.get("desde"), int) and isinstance(v.get("hasta"), int) and v["desde"] > v["hasta"]:
                errores.append(f"{donde}: el vínculo {clave} termina antes de empezar")
        # La fuente de una institución sin sitio propio: sin nombre y URL no se publica el pie.
        fuente = i.get("fuente") or {}
        if fuente and (not (fuente.get("url") or "").startswith("http") or not (fuente.get("nombre") or "").strip()):
            errores.append(f"institución {i.get('nombre')!r}: la fuente necesita nombre y URL")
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


def fecha_corta(iso: str) -> str:
    """'2026-11-28' → '28 nov 2026'."""
    anio, mes, dia = iso[:10].split("-")
    return f"{int(dia)} {MESES[int(mes) - 1]} {anio}"


def fecha_mes(iso: str) -> str:
    """'2026-12-01' → 'dic 2026'. En el hero no hace falta el día: la revisión es un corte, no un evento."""
    anio, mes = iso[:10].split("-")[:2]
    return f"{MESES[int(mes) - 1]} {anio}"


def dominio(web: str, corto: bool = False) -> str:
    """Dominio legible: sin protocolo, sin www y sin barra final.

    `corto=True` —sólo para el pie de las tarjetas del ecosistema— se queda con el host y «/…» cuando el destino
    es una sección con un path largo: esa etiqueta no es una URL y no puede comerse dos líneas del pie. En las
    fichas de empresa, donde el enlace es el dato, el path se publica completo."""
    w = re.sub(r"^https?://", "", (web or "").strip(), flags=re.I)
    w = re.sub(r"^www\.", "", w, flags=re.I).rstrip("/")
    host, _, path = w.partition("/")
    return f"{host}/…" if corto and len(path) > 20 else w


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
    # Origen: la provincia donde nació, no donde está. Semilla, no pin de mapa.
    "origen": svg('<path d="M12 21v-8"/><path d="M12 13c0-3 2-5 5-5 0 3-2 5-5 5Z"/><path d="M12 16c0-2.5-1.5-4-4-4 0 2.5 1.5 4 4 4Z"/>'),
    "mail": svg('<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3.5 6.5 8.5 6.5 8.5-6.5"/>'),
    "fichas": svg('<rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/>'
                  '<rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/>'),
    "tabla": svg('<path d="M3 6h18M3 12h18M3 18h18"/>'),
    "filtro": svg('<path d="M4 6h16M7 12h10M10 18h4"/>', grosor=2),
    "adquirida": svg('<path d="M4 21V6a2 2 0 0 1 2-2h5v17M13 21V11h4a2 2 0 0 1 2 2v8M6.5 8h2M6.5 12h2M6.5 16h2"/>', "0 0 24 24", 1.8),
    # Tumba: la marca del archivo. Lápida con cruz y dos líneas de inscripción; el RIP va en texto,
    # no dibujado, para que se lea a 12 px.
    "tumba": svg('<path d="M7 20V10a5 5 0 0 1 10 0v10"/><path d="M4.5 20h15"/>'
                 '<path d="M10.9 6.2h2.2M12 5.1v2.2"/><path d="M9.3 12.4h5.4M9.3 15.3h5.4"/>'),
    "exporta": svg('<circle cx="8" cy="8" r="6"/><path d="M2 8h12M8 2a9 9 0 0 1 0 12M8 2a9 9 0 0 0 0 12"/>', "0 0 16 16", 1.5),
    "externo": svg('<path d="M6 3h7v7M13 3 4 12"/>', "0 0 16 16", 1.7),
    "telefono": svg('<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/>'),
    "globo": svg('<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>'),
    "perfil": svg('<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M8 10.5V17M8 7.2v.01M12 17v-6.5M12 13.5a2.5 2.5 0 0 1 5 0V17"/>'),
    "formulario": svg('<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6M9 12h6M9 16h4"/>'),
    "volver": svg('<path d="M19 12H5M11 18l-6-6 6-6"/>', grosor=2),
    "declarada": svg('<path d="M3 3.5h10v6.5H7.5L4.5 13v-3H3z"/>', "0 0 16 16", 1.6),
    "inferida": svg('<circle cx="8" cy="8" r="6"/><path d="M8 7.5v3.5M8 5v.01"/>', "0 0 16 16", 1.7),
    "play": svg('<path d="M8 5.5v13l11-6.5z" fill="currentColor" stroke="none"/>'),
    "instagram": svg('<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/>'
                    '<path d="M17.2 6.8v.01"/>', "0 0 24 24", 1.7),
    "x": svg('<path d="M4 4l16 16M20 4L4 20"/>', "0 0 24 24", 1.8),
    "descargar": svg('<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>', grosor=2),
    # Logros: el ícono lo elige el tipo. Medalla para premios, estrella para hitos, red para alianzas.
    "medalla": svg('<circle cx="12" cy="9" r="6"/><path d="m8.6 14.2-1.6 7.8 5-3 5 3-1.6-7.8"/>'),
    "estrella": svg('<path d="m12 3.5 2.6 5.5 6 .7-4.5 4.1 1.2 6-5.3-3-5.3 3 1.2-6L3.4 9.7l6-.7z"/>'),
    "red": svg('<circle cx="6" cy="12" r="2.6"/><circle cx="18" cy="6" r="2.6"/><circle cx="18" cy="18" r="2.6"/>'
               '<path d="m8.4 10.7 7.2-3.4M8.4 13.3l7.2 3.4"/>'),
}
ESTADO_ICONO = {"verificada": ICONO["check"], "declarada": ICONO["declarada"], "inferida": ICONO["inferida"]}

# Ícono de «sale del sitio» para el pie de las tarjetas de institución (con web o con fuente).
IR = ICONO["externo"].replace("<svg ", '<svg class="ir" ', 1)

# Un logro se publica con tipo y fuente: el tipo elige ícono y etiqueta, la fuente es la prueba.
TIPOS_LOGRO = {
    "premio": {"etiqueta": "Premio", "icono": ICONO["medalla"]},
    "programa": {"etiqueta": "Programa", "icono": ICONO["estrella"]},
    "alianza": {"etiqueta": "Alianza", "icono": ICONO["red"]},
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
    parque = x.get("radicada_en") == "PIC"
    if parque:
        sello += '<span class="sello sello--parque">PIC</span>'
    if x.get("adquirida_por"):
        sello += f'<span class="sello sello--adquirida" title="Adquirida por {e(x["adquirida_por"])}">{ICONO["adquirida"]}Adquirida</span>'
    if any(lg.get("tipo") == "premio" for lg in x.get("logros") or []):
        sello += (f'<span class="sello sello--logros" title="Tiene un reconocimiento: el detalle y la fuente están en la ficha">'
                  f'{ICONO["medalla"]}Reconocida</span>')
    historica = x.get("estado") == "historica"
    if historica:
        sello += f'<span class="sello sello--historica">{ICONO["tumba"]}Histórica</span>'
    # Línea de origen: la marca va abajo del pie, no como una pastilla más. Las pastillas dicen
    # qué es la empresa (exporta, está en el PIC, la compraron); esta dice de dónde sale el dato.
    # Sin fecha: el día de la validación vive en la ficha, donde hay lugar para explicarlo.
    validada = x.get("validada_por_empresa")
    linea_validada = (f'\n            <p class="ficha-fuente">{ICONO["check"]}Validada por la empresa</p>'
                      if validada else "")
    clase = "ficha aparece ficha--historica" if historica else "ficha aparece"
    pie = (f'<span class="dominio">{e(dominio(x["web"]))}</span>' if x.get("web") else "<span></span>")
    return f"""          <li class="{clase}" style="--i:{min(i, 10)}" data-slug="{e(x['slug'])}" data-p="{PROV_SLUG[x['provincia']]}" data-v="{e(x['vertical'])}" data-o="{e(x['tipo_oferta'])}" data-x="{'1' if exporta else ''}" data-q="{e(texto_busqueda(x))}">
            {placa(x, root, check=bool(x.get("validada_por_empresa")))}
            <div class="ficha-cuerpo">
              <p class="ficha-meta"><span class="rubro">{e(VERTICALES[x['vertical']])}</span><span aria-hidden="true">·</span><span>{e(lugar(x))}</span></p>
              <h3 class="ficha-nombre"><a class="ficha-enlace" href="{root}empresa/{e(x['slug'])}.html">{e(x['nombre'])}</a></h3>
              <p class="ficha-desc">{e(x['descripcion'])}</p>
              {stack}
            </div>
            <div class="ficha-pie">{pie}{sello}</div>{linea_validada}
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
        exporta = '<span class="t-dato">Sin declarar</span>'
    return f"""              <tr data-slug="{e(x['slug'])}">
                <td><div class="t-empresa">{placa(x, root, "mini-placa", "span")}<a href="{root}empresa/{e(x['slug'])}.html">{e(x['nombre'])}</a>{'<span class="sello sello--parque">PIC</span>' if x.get("radicada_en") == "PIC" else ''}{'<span class="sello sello--adquirida" title="Adquirida por ' + e(x["adquirida_por"]) + '">Adquirida</span>' if x.get("adquirida_por") else ''}{'<span class="sello sello--logros">Reconocida</span>' if any(lg.get("tipo") == "premio" for lg in x.get("logros") or []) else ''}</div></td>
                <td>{e(VERTICALES[x['vertical']])}</td>
                <td>{e(OFERTAS[x['tipo_oferta']])}</td>
                <td>{e(lugar(x))}</td>
                <td>{exporta}</td>
                <td class="t-dato">{e(", ".join(etiquetas[:4])) or "—"}</td>
              </tr>"""


def opcion(k: str, v: str, texto: str, n: int, barra: bool = False, alias: str = "") -> str:
    """Botón de una faceta. "Todas" (valor vacío) arranca activo; el JS recalcula el número.

    `alias` sólo lo llevan los rubros: son los otros nombres con los que se los busca.
    """
    extra = f' data-alias="{e(alias)}"' if alias else ""
    return (f'<button type="button" class="opcion" data-filtro="{k}" data-valor="{e(v)}"{extra} '
            f'aria-pressed="{"false" if v else "true"}"><span>{e(texto)}</span><span class="n">{n}</span>'
            + ('<span class="barra" aria-hidden="true"><i></i></span>' if barra else "") + "</button>")


def filtros_html(c_prov: dict[str, int], c_vert: dict[str, int], c_ofer: dict[str, int], total: int, exportan: int) -> str:
    prov = [opcion("p", "", "Todas", total)] + [opcion("p", PROV_SLUG[p], p, n) for p, n in por_cantidad(c_prov)]
    vert = [opcion("v", "", "Todos", total)] + [
        opcion("v", k, VERTICALES[k], n, True, ", ".join([VERTICALES[k], *sinonimos_rubro(k)]))
        for k, n in por_cantidad(c_vert)]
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

  // Un rubro también puede llegar con cualquiera de sus nombres (?v=agtech, ?v=contech): se
  // resuelve contra los sinónimos que cada control declara en data-alias.
  function sinAcentos(s) {
    return String(s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
      .replace(/[^a-z0-9]+/g, ' ').trim();
  }
  function canonico(k, v) {
    if (!v) return '';
    var meta = sinAcentos(v);
    var cs = aArray(d.querySelectorAll('[data-filtro="' + k + '"][data-alias]'));
    for (var i = 0; i < cs.length; i++) {
      var al = String(cs[i].getAttribute('data-alias') || '').split(',');
      for (var j = 0; j < al.length; j++) {
        if (sinAcentos(al[j]) === meta) return cs[i].getAttribute('data-valor');
      }
    }
    return v;
  }

  // Estado inicial desde la URL: solo se aceptan valores que tienen un control en la página.
  var params = new URLSearchParams(location.search);
  FACETAS.forEach(function (k) {
    var v = canonico(k, params.get(k));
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
    # Tres atajos y no cuatro: en mobile la fila entra en una sola línea. El tercero es
    # Exportadoras (corte por mercado) en lugar del tercer rubro.
    atajos = "".join(
        f'<a href="?v={k}#directorio" data-atajo>{e(VERTICALES[k])}</a>' for k, _ in por_cantidad(c_vert)[:2]
    ) + '<a href="?x=1#directorio" data-atajo>Exportadoras</a>'

    # Solo cifras que el JSON sostiene: nada de "tecnologías" contadas a ojo ni provincias obvias.
    registro = [
        ("Empresas publicadas", total),
        ("Exportadoras", exportan),
        ("Rubros con empresas", rubros_cubiertos),
        ("ORGs del ecosistema", instituciones),
    ]
    registro_html = "".join(f"<div><dt>{t}</dt><dd>{n}</dd></div>" for t, n in registro)
    registro_html += (f'<div><dt>Última revisión</dt><dd class="registro-fecha">'
                      f'<time datetime="{e(ultima)}">{fecha_mes(ultima)}</time></dd></div>')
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
        <p class="atajos aparece solo-js" style="--i:4"><span class="atajos-etiqueta">Atajos:</span>{atajos}</p>
      </div>
      {cordillera(c_prov)}
    </div>
    <dl class="registro aparece" style="--i:5">{registro_html}</dl>
  </div>
</section>

<section class="porque" aria-labelledby="titulo-porque">
  <div class="envoltura">
    <div class="seccion-cabecera">
      <h2 id="titulo-porque">Un mapa para conectar y hacer negocios</h2>
      <p>Mendoza tiene su polo. San Juan su consorcio. San Luis su parque. Necesitábamos algo mejor.</p>
    </div>
    <div class="porque-grilla">
      <article class="porque-item"><span class="porque-num" aria-hidden="true">01</span><h3>Fichas comparables</h3><p>Cada ficha responde lo mismo: rubro, tipo de oferta, stack, mercados y contacto. Se pueden comparar sin abrir veinte sitios distintos.</p></article>
      <article class="porque-item"><span class="porque-num" aria-hidden="true">02</span><h3>Datos chequeables</h3><p>Contrastamos contra el sitio de la empresa. Cada ficha muestra sus fuentes, la fecha de revisión y qué tan verificado está cada dato.</p></article>
      <article class="porque-item"><span class="porque-num" aria-hidden="true">03</span><h3>Fácil de compartir</h3><p>El filtro por provincia, rubro, tipo de oferta, exportación o una búsqueda queda en la URL, así compartís un enlace concreto.</p></article>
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
        jsonld=jsonld_indice(empresas),
    )


# ---------- Página de empresa ----------
# "Volver a los resultados": el directorio guarda su última búsqueda en sessionStorage (ver
# guardarUrl() en JS_DIRECTORIO). Si no hay búsqueda o no hay storage, el enlace queda como vino:
# el directorio sin filtros.
JS_VOLVER = ("<script>(function(){var a=document.getElementById('volver');try{var q=sessionStorage.getItem('tc-directorio');"
             "if(q&&q.charAt(0)==='?')a.href='../index.html'+q+'#directorio'}catch(e){}})()</script>")


def asunto(texto: str) -> str:
    """Asunto de un mailto, codificado: el nombre de la empresa puede traer acentos o '&'."""
    return quote(texto, safe="")


def tiene_contacto_directo(x: dict) -> bool:
    """Un canal que no sea el sitio: email, teléfono, formulario o LinkedIn."""
    c = x.get("contacto") or {}
    return bool(c.get("email") or c.get("telefono") or c.get("formulario") or x.get("linkedin"))


def etiquetas_empresa(x: dict, root: str) -> str:
    """Una etiqueta por dato, cada una lleva al directorio filtrado por ese valor.

    Rubro y oferta comparten una etiqueta ("Consultoría"): si dicen lo mismo, queda solo el rubro.
    """
    directorio = f"{root}index.html"
    etiquetas = [
        f'<li><a class="etiqueta etiqueta--marca" href="{directorio}?v={e(x["vertical"])}#directorio">{e(VERTICALES[x["vertical"]])}</a></li>',
    ]
    if OFERTAS[x["tipo_oferta"]] != VERTICALES[x["vertical"]]:
        etiquetas.append(
            f'<li><a class="etiqueta" href="{directorio}?o={e(x["tipo_oferta"])}#directorio">{e(OFERTAS[x["tipo_oferta"]])}</a></li>')
    if x.get("origen"):
        # La provincia deja de leerse como sede: la etiqueta dice qué es y el común sigue filtrando.
        etiquetas.append(
            f'<li><a class="etiqueta etiqueta--origen" href="{directorio}?p={PROV_SLUG[x["provincia"]]}#directorio">'
            f'{ICONO["origen"]}Nacida en {e(x["provincia"])}</a></li>')
    else:
        etiquetas.append(
            f'<li><a class="etiqueta" href="{directorio}?p={PROV_SLUG[x["provincia"]]}#directorio">{e(lugar(x))}</a></li>')
    if x.get("radicada_en") == "PIC":
        etiquetas.append('<li><span class="etiqueta">PIC</span></li>')
    if x.get("adquirida_por"):
        absorcion = (x.get("cierre") or {}).get("motivo") == "absorbida"
        etiquetas.append(f'<li><span class="etiqueta etiqueta--adquirida">'
                         f'{"Absorbida" if absorcion else "Adquirida"} por {e(x["adquirida_por"])}</span></li>')
    if x.get("exporta") == "si":
        etiquetas.append(f'<li><span class="etiqueta etiqueta--ocre">{ICONO["exporta"]}Exporta</span></li>')
    if any(lg.get("tipo") == "premio" for lg in x.get("logros") or []):
        etiquetas.append(f'<li><span class="etiqueta etiqueta--logros">{ICONO["medalla"]}Reconocida</span></li>')
    return "".join(etiquetas)


def datos_empresa(x: dict, root: str, por_slug: dict[str, dict] | None = None) -> str:
    """Filas de "Datos de la empresa": solo las que tienen dato, nada de "No declarado"."""
    por_slug = por_slug or {}
    filas = [
        ("Rubro", f'<a href="{root}index.html?v={e(x["vertical"])}#directorio">{e(VERTICALES[x["vertical"]])}</a>'),
        ("Tipo de oferta", e(OFERTAS[x["tipo_oferta"]])),
        (("Origen", e(lugar(x))) if x.get("origen")
         else (("Última sede" if x.get("estado") == "historica" else "Ubicación"), e(lugar(x)))),
    ]
    def enlace_ficha(slug: str) -> str:
        return f'<a href="{root}empresa/{e(slug)}.html">{e(por_slug[slug]["nombre"])}</a>'
    if x.get("desarrollado_por") in por_slug:
        filas.append(("Desarrollado por", enlace_ficha(x["desarrollado_por"])))
    productos = [s for s in (x.get("desarrolla") or []) if s in por_slug]
    if productos:
        filas.append(("Productos", " · ".join(enlace_ficha(s) for s in productos)))
    razon = x.get("razon_social")
    if razon and normalizar(razon) != normalizar(x["nombre"]):
        filas.append(("Razón social", e(razon)))
    if x.get("radicada_en") == "PIC":
        filas.append(("Oficina en el PIC", f'<a href="{e(url_con_ref("https://pic.ulp.edu.ar"))}"{ATRIBUTOS_EXTERNO}>Parque de la Industria del Conocimiento</a>'))
    if x.get("adquirida_por"):
        anio = x.get("adquirida_en")
        filas.append((("Absorbida por" if (x.get("cierre") or {}).get("motivo") == "absorbida" else "Adquirida por"),
                      e(x["adquirida_por"]) + (f" ({anio})" if anio else "")))
    cierre = x.get("cierre") or {}
    if cierre.get("anio"):
        detalle = f"{cierre['anio']} · {CIERRES.get(cierre['motivo'], '')}"
        if (cierre.get("fuente") or {}).get("url"):
            filas.append(("Cierre", f'<a href="{e(cierre["fuente"]["url"])}"{ATRIBUTOS_EXTERNO}>{e(detalle)}</a>'))
        else:
            filas.append(("Cierre", e(detalle)))
    if x.get("exporta") == "si":
        mercados = ", ".join(x.get("mercados") or [])
        filas.append(("Exporta", "Sí" + (f" · {e(mercados)}" if mercados else "")))
    elif x.get("exporta") == "no":
        filas.append(("Exporta", "No"))
    if x.get("anio_fundacion"):
        filas.append(("Fundación", e(str(x["anio_fundacion"]))))
    if x.get("tamano"):
        filas.append(("Tamaño", e(str(x["tamano"]))))
    return "".join(f"<div><dt>{t}</dt><dd>{v}</dd></div>" for t, v in filas)


def stack_empresa(x: dict) -> str:
    """Stack en dos grupos: tecnologías concretas y capacidades o sectores. Sin stack, no hay panel."""
    stack = x.get("stack") or []
    grupos = [("Tecnologías", [s for s in stack if s in TECNOLOGIAS]),
              ("Capacidades y sectores", [s for s in stack if s not in TECNOLOGIAS])]
    bloques = "".join(
        f'<div class="grupo-stack"><h3>{titulo}</h3><ul class="chips">{"".join(f"<li>{e(STACK[s])}</li>" for s in slugs)}</ul></div>'
        for titulo, slugs in grupos if slugs
    )
    if not bloques:
        return ""
    return f'<section class="panel" aria-labelledby="t-stack"><h2 id="t-stack">Tecnologías y capacidades</h2>{bloques}</section>'


# Redes que puede tener una persona de la ficha. LinkedIn primero: es donde vive el cargo.
REDES = {"linkedin": ("LinkedIn", "perfil"), "instagram": ("Instagram", "instagram"), "x": ("X", "x")}

# El video se cita, no se copia: se reemplaza la tarjeta por el player recién cuando hay un clic,
# así la ficha no carga ~1 MB de JS de YouTube ni cookies de terceros para leer cuatro líneas.
JS_VIDEO = ("<script>(function(){document.querySelectorAll('.video-boton').forEach(function(b){"
            "b.addEventListener('click',function(ev){var c=b.closest('.video');if(!c)return;"
            "if(location.protocol==='file:')return;ev.preventDefault();"
            "var f=document.createElement('iframe');"
            "f.src='https://www.youtube-nocookie.com/embed/'+c.dataset.video+'?start='+c.dataset.desde+'&autoplay=1';"
            "f.title='Video';f.className='video-iframe';f.loading='lazy';"
            "f.allow='accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture';"
            "f.setAttribute('allowfullscreen','');c.classList.add('video--reproduce');c.replaceChildren(f);});});})();</script>")


def personas_empresa(x: dict) -> str:
    """Quiénes están detrás: nombre, rol y redes. Sin fuente cargada, la persona no se lista (regla 2)."""
    personas = x.get("personas") or []
    if not personas:
        return ""
    filas = []
    for p in personas:
        redes = "".join(
            f'<li><a href="{e(url_con_ref(r["url"]))}"{ATRIBUTOS_EXTERNO}>'
            f'{ICONO[REDES[r["tipo"]][1]]}<span>{e(REDES[r["tipo"]][0])}</span>{VO}</a></li>'
            for r in (p.get("enlaces") or []) if r.get("tipo") in REDES and r.get("url")
        )
        fuente = (p.get("fuente_url") or "").strip()
        if fuente:
            fuente_html = (f'Fuente: <a href="{e(url_con_ref(fuente))}"{ATRIBUTOS_EXTERNO}>'
                           f'{e(p.get("fuente") or dominio(fuente))}</a>')
        elif p.get("fuente"):
            fuente_html = f'Fuente: {e(p["fuente"])}'
        else:
            fuente_html = ""
        sello = f'<span class="persona-sello">{e(p["sello"])}</span>' if p.get("sello") else ""
        # Quien ya no está lleva el período y un estado explícito: la ficha mapea personas y vínculos,
        # no sólo a la plantilla de hoy, y sin fecha la relación con la empresa sería falsa.
        desde, hasta = p.get("desde"), p.get("hasta")
        if desde and hasta:
            periodo = f'<span class="persona-periodo">{desde}-{hasta}</span>'
        elif hasta:
            periodo = f'<span class="persona-periodo">hasta {hasta}</span>'
        elif desde:
            periodo = f'<span class="persona-periodo">desde {desde}</span>'
        else:
            periodo = ""
        estado = '<span class="persona-estado">Ya no está</span>' if hasta else ""
        rol = e(p.get("rol") or "")
        filas.append(
            f'<li class="persona"><div class="persona-identidad">'
            f'<p class="persona-nombre">{e(p["nombre"])}{sello}{estado}</p>'
            f'<p class="persona-rol">{rol}{" · " if periodo else ""}{periodo}</p></div>'
            + (f'<ul class="persona-redes">{redes}</ul>' if redes else "")
            + (f'<p class="persona-fuente">{fuente_html}</p>' if fuente_html else "")
            + "</li>"
        )
    return (f'<section class="panel" aria-labelledby="t-personas"><h2 id="t-personas">Personas</h2>'
            f'<ul class="personas">{"".join(filas)}</ul></section>')


def videos_empresa(x: dict) -> str:
    """Bloque «En video», con el minuto donde empieza el bloque de la empresa."""
    videos = x.get("videos") or []
    if not videos:
        return ""
    tarjetas = []
    for v in videos:
        vid = v["youtube"]
        seg = int(v.get("segundo") or 0)
        minuto = f"{seg // 60}:{seg % 60:02d}"
        url = f"https://www.youtube.com/watch?v={vid}&t={seg}s"
        portada = ""
        if (DIR_LOGOS / "miniaturas" / f"{vid}.jpg").exists():
            portada = (f'<img src="../logos/miniaturas/{vid}.jpg" alt="" width="320" height="180" '
                       f'loading="lazy" decoding="async">')
        quien = f' · {e(v["persona"])}' if v.get("persona") else ""
        fecha = (f'<time datetime="{e(v["fecha"])}">{fecha_corta(v["fecha"])}</time>'
                 if v.get("fecha") else "")
        tarjetas.append(
            f'<li class="video" data-video="{e(vid)}" data-desde="{seg}">'
            f'<a class="video-portada" href="{e(url_con_ref(url))}"{ATRIBUTOS_EXTERNO}>{portada}'
            f'<span class="video-play">{ICONO["play"]}</span></a>'
            f'<div class="video-texto">'
            f'<p class="video-programa">{e(v.get("programa") or "Video")}{fecha}{quien}</p>'
            f'<p class="video-titulo">{e(v.get("titulo") or "")}</p>'
            f'<a class="video-boton" href="{e(url_con_ref(url))}"{ATRIBUTOS_EXTERNO}>'
            f'{ICONO["play"]}Ver desde {minuto}{VO}</a>'
            f'</div></li>'
        )
    primero = videos[0]
    return (f'<section class="panel" aria-labelledby="t-video"><h2 id="t-video">En video</h2>'
            f'<ul class="videos">{"".join(tarjetas)}</ul>'
            f'<p class="nota-video">El video es de {e(primero.get("canal") or "sus autores")}.</p></section>')


def faltante_empresa(x: dict) -> str:
    """Lo que la ficha todavía no sabe se dice y se pide; nunca se completa a ojo (regla 2)."""
    faltan = []
    if x.get("exporta") not in ("si", "no"):
        faltan.append("si exporta")
    if not x.get("stack"):
        faltan.append("con qué stack trabaja")
    if not tiene_contacto_directo(x):
        faltan.append("un contacto directo")
    if not faltan:
        return ""
    lista = faltan[0] if len(faltan) == 1 else ", ".join(faltan[:-1]) + " y " + faltan[-1]
    return (f'<section class="panel panel--faltante" aria-labelledby="t-faltan"><h2 id="t-faltan">A esta ficha le faltan datos</h2>'
            f'<p>Todavía no sabemos {e(lista)}. No lo inventamos: lo pedimos.</p>'
            f'<a class="boton boton--fantasma" href="mailto:techcuyo@gmail.com?subject={asunto("Completar ficha: " + x["nombre"])}">'
            f'¿Trabajás en {e(x["nombre"])}? Completá la ficha</a></section>')


def contactos_empresa(x: dict) -> str:
    """Cada contacto es una acción: sitio, mailto:, tel: (solo dígitos y + en el href), LinkedIn y formulario."""
    c = x.get("contacto") or {}
    items = []
    if x.get("web"):
        items.append((ICONO["globo"], "Sitio web" if x.get("estado") != "historica" else "Sitio histórico",
                      dominio(x["web"]), url_con_ref(x["web"]), True))
    if c.get("email"):
        items.append((ICONO["mail"], "Email", c["email"], "mailto:" + c["email"], False))
    if c.get("telefono"):
        items.append((ICONO["telefono"], "Teléfono", c["telefono"], "tel:" + re.sub(r"[^\d+]", "", c["telefono"]), False))
    if x.get("linkedin"):
        items.append((ICONO["perfil"], "LinkedIn", dominio(x["linkedin"]), url_con_ref(x["linkedin"]), True))
    if x.get("instagram"):
        items.append((ICONO["instagram"], "Instagram", dominio(x["instagram"]), url_con_ref(x["instagram"]), True))
    if c.get("formulario"):
        items.append((ICONO["formulario"], "Formulario", dominio(c["formulario"]), url_con_ref(c["formulario"]), True))
    ir = ICONO["externo"].replace("<svg ", '<svg class="ir" ', 1)
    salida = []
    for icono, tipo, valor, href, externo in items:
        atributos = ATRIBUTOS_EXTERNO if externo else ""
        salida.append(f'<li><a href="{e(href)}"{atributos}>{icono}<span><span class="tipo">{tipo}</span>'
                      f'<span class="valor">{e(valor)}</span></span>{ir + VO if externo else ""}</a></li>')
    return "".join(salida)


def confianza_empresa(x: dict) -> str:
    """Estado por campo, leyenda, fecha de revisión y fuentes. validar() ya garantizó claves y estados.

    Con `validada_por_empresa` la ficha **no publica el estado campo por campo**: la empresa es la
    fuente primaria y el detalle sobra (02_ficha.md §2.7). Queda el hecho, la leyenda de la cuarta
    categoría y las fuentes públicas.
    """
    validada = x.get("validada_por_empresa")
    # La leyenda es global: las cuatro categorías se explican en todas las fichas, para que el
    # vocabulario del panel se aprenda una vez (02_ficha.md §2.7).
    filas = "" if validada else "".join(
        f'<li><span>{e(CONFIANZA_CAMPOS[campo])}</span>'
        f'<span class="estado estado--{estado}">{ESTADO_ICONO[estado]}{estado.capitalize()}</span></li>'
        for campo, estado in (x.get("confianza") or {}).items()
    )
    vistas, fuentes = set(), []
    for f in x.get("fuentes") or []:
        destino = (f.get("url") or "").strip()
        clave = (destino, f.get("campo"), f.get("fecha"))
        if clave in vistas:  # la misma fuente cargada dos veces se lista una sola vez
            continue
        vistas.add(clave)
        url, detalle = url_fuente(destino)
        if url:
            enlace = f'<a href="{e(url_con_ref(url))}"{ATRIBUTOS_EXTERNO}>{e(dominio(url))}</a>'
            if detalle:
                enlace += f' <span class="fuente-detalle">{e(detalle)}</span>'
        else:
            enlace = e(detalle)  # no es una URL: se publica como texto, nunca como enlace roto
        partes = [enlace, e(CONFIANZA_CAMPOS[f["campo"]].lower())]
        if f.get("fecha"):
            partes.append(f'<time datetime="{e(f["fecha"])}">{fecha_corta(f["fecha"])}</time>')
        fuentes.append(f"<li>{' · '.join(p for p in partes if p)}</li>")
    fuentes_html = (f'<h3 class="fuentes-titulo">Fuentes</h3><ul class="fuentes">{"".join(fuentes)}</ul>'
                    if fuentes else "")
    revision = x["ultima_revision"]
    # Fila de la empresa: va arriba de todo porque es la única que no habla de un campo, sino de
    # la ficha entera. El chip no es un `estado--*` de confianza: la evidencia acá es la palabra
    # de la empresa, no la nuestra.
    fila_empresa = (f'<li class="confianza-empresa"><span>Validada por la empresa</span>'
                    f'<span class="estado estado--empresa">{ICONO["check"]}{e(fecha_corta(validada["fecha"]))}</span>'
                    f'</li>') if validada else ""
    origen = ""
    if x.get("origen"):
        origen = (f'\n          <p class="aviso-origen">{ICONO["origen"]}<span>Nació en {e(lugar(x))}, pero '
                  f'<b>no podemos verificar que hoy tenga oficinas en Cuyo</b>: '
                  f'la ficha se publica por su origen.</span></p>')
    return f"""<section class="panel" aria-labelledby="t-confianza">
          <h2 id="t-confianza">Confianza</h2>
          <ul class="confianza">{fila_empresa}{filas}</ul>
          <p class="leyenda">{LEYENDA_CONFIANZA}</p>{origen}
          <p class="revision">Última revisión <time datetime="{e(revision)}">{fecha_corta(revision)}</time></p>
          {fuentes_html}
          <a class="enlace-sutil" href="mailto:techcuyo@gmail.com?subject={asunto("Corrección de ficha: " + x["nombre"])}">¿Ves un error? Avisanos</a>
        </section>"""


def similares_empresa(x: dict, publicadas: list[dict], root: str) -> str:
    """Hasta 3 del mismo rubro; si no alcanzan, se completa con empresas de la misma provincia."""
    otras = sorted((y for y in publicadas if y["slug"] != x["slug"]), key=lambda y: normalizar(y["nombre"]))
    similares = [y for y in otras if y["vertical"] == x["vertical"]][:3]
    similares += [y for y in otras if y["provincia"] == x["provincia"] and y not in similares][:3 - len(similares)]
    if not similares:
        return ""
    mismo_rubro = all(y["vertical"] == x["vertical"] for y in similares)
    titulo = f"Más empresas de {VERTICALES[x['vertical']]}" if mismo_rubro else "Otras empresas que te pueden interesar"
    tarjetas = "\n".join(tarjeta(y, root, i) for i, y in enumerate(similares))
    return f"""<section class="similares" aria-labelledby="t-similares">
      <h2 id="t-similares">{e(titulo)}</h2>
      <ul class="fichas" role="list">
{tarjetas}
      </ul>
    </section>"""


def logros_empresa(x: dict) -> str:
    """Panel de logros: tipo, año, título y la fuente. Un logro sin enlace a la evidencia no se publica."""
    logros = x.get("logros") or []
    if not logros:
        return ""
    # Cronológico inverso: lo más nuevo arriba y los que no tienen año al final (orden del JSON, estable).
    logros = sorted(logros, key=lambda lg: (lg.get("anio") is None, -(lg.get("anio") or 0)))
    items = []
    for lg in logros:
        fuente = lg["fuente"]
        tipo = TIPOS_LOGRO[lg["tipo"]]
        meta = " · ".join(p for p in (tipo["etiqueta"], str(lg["anio"]) if lg.get("anio") else "") if p)
        ir = ICONO["externo"].replace("<svg ", '<svg class="ir" ', 1)
        items.append(
            f'<li class="logro"><span class="logro-icono" aria-hidden="true">{tipo["icono"]}</span>'
            f'<div class="logro-cuerpo"><p class="logro-meta">{e(meta)}</p>'
            f'<p class="logro-titulo">{e(lg["titulo"])}</p></div>'
            f'<a class="logro-fuente" href="{e(url_con_ref(fuente["url"]))}"{ATRIBUTOS_EXTERNO}>'
            f'{e(fuente.get("nombre") or dominio(fuente["url"]))}{ir}{VO}</a></li>')
    return (f'<section class="panel panel--logros" aria-labelledby="t-logros">'
            f'<h2 id="t-logros">Logros y reconocimientos</h2>'
            f'<ul class="logros">{"".join(items)}</ul></section>')


def frase_cierre(x: dict) -> str:
    """«Belatrix fue absorbida por Globant en 2019»: frase armada con los datos del cierre."""
    cierre = x.get("cierre") or {}
    anio = cierre.get("anio")
    motivo = cierre.get("motivo")
    cuando = f" en {anio}" if anio else ""
    if motivo == "absorbida":
        quien = x.get("adquirida_por")
        return f"fue absorbida por {quien}{cuando}" if quien else f"fue absorbida{cuando}"
    if motivo == "cerro":
        return f"cerró sus operaciones{cuando}"
    return f"dejó de operar{cuando}"


def aviso_historica(x: dict, root: str) -> str:
    """Banda de la ficha histórica. Dice qué pasó, desde cuándo y con qué fuente, en una sola lectura."""
    if x.get("estado") != "historica":
        return ""
    cierre = x.get("cierre") or {}
    fuente = cierre.get("fuente") or {}
    enlace_fuente = (f'<a href="{e(fuente["url"])}"{ATRIBUTOS_EXTERNO}>{e(fuente.get("nombre", "Fuente"))}</a>'
                     if fuente.get("url") else "")
    return f"""<aside class="aviso-historica" role="note">
      <p class="aviso-historica__titulo">{ICONO["tumba"]}Ficha histórica</p>
      <p>{e(x['nombre'])} {e(frase_cierre(x))}. La ficha se conserva como registro del ecosistema: los datos son los de su
      última revisión, {e(fecha_corta(x['ultima_revision']))}, y ya no se actualizan.</p>
      <p class="aviso-historica__pies">{'Fuente del cierre: ' + enlace_fuente + ' · ' if enlace_fuente else ''}<a href="{root}{PAGINA_ARCHIVO}">Ver todo el archivo</a></p>
    </aside>"""


def aviso_validada(x: dict) -> str:
    """Banda de la ficha validada: una línea, el hecho y la fecha.

    Sin canal ni CTA: si la ficha está validada, con la empresa ya hay contacto directo, y pedirle
    al visitante que «pida la validación» en una ficha que ya la tiene no tiene destinatario. El
    detalle de lo que la empresa compartió no se publica (02_ficha.md §2.1.4).
    """
    v = x.get("validada_por_empresa")
    if not v:
        return ""
    return (f'\n    <aside class="aviso-validada" role="note">{ICONO["check"]}'
            f'<p>Ficha validada por la empresa el {e(fecha_corta(v["fecha"]))}</p></aside>')


def nota_contacto_historica(x: dict) -> str:
    """Sin contacto no se deja el panel vacío: se explica por qué no hay a quién escribir."""
    return ('La empresa ya no opera, así que no publicamos un canal de contacto. Si tenés un dato del cierre '
            'o querés corregir la ficha, <a href="mailto:techcuyo@gmail.com">escribinos</a>.')


def pagina_ficha(x: dict, publicadas: list[dict], base: str,
                 instituciones: list[dict] | None = None) -> str:
    root = "../"
    contacto = x.get("contacto") or {}
    razon = x.get("razon_social")
    razon_html = (f'<p class="razon">{e(razon)}</p>'
                  if razon and normalizar(razon) != normalizar(x["nombre"]) else "")
    escribir = (f'<a class="boton boton--fantasma" href="mailto:{e(contacto["email"])}">{ICONO["mail"]}Escribir</a>'
                if contacto.get("email") else "")
    # El bloque trae su propio salto: una línea vacía en la f-string regeneraría las 154 fichas por nada.
    logros = logros_empresa(x)
    logros_html = f"\n        {logros}" if logros else ""
    eco = panel_ecosistema(x, instituciones or [], root)
    ecosistema_html = f"        {eco}" if eco else ""
    historica = x.get("estado") == "historica"

    # La ficha histórica no pide datos ni recomienda vecinas: no hay a quién contactar y no
    # corresponde ofrecer una empresa muerta al lado de una viva.
    lista_contactos = contactos_empresa(x)
    # El panel de contacto es una lista de canales; cuando no hay ninguno es una nota en prosa,
    # no un `<li>`: `.contactos a` es un grid de 3 columnas y rompería el enlace dentro del texto.
    panel_contacto = (f'<ul class="contactos">{lista_contactos}</ul>' if lista_contactos
                      else f'<p class="contacto-nota">{nota_contacto_historica(x)}</p>')
    faltante = "" if historica else faltante_empresa(x)
    similares = "" if historica else similares_empresa(x, publicadas, root)

    acciones = ""
    if not historica and (contacto.get("email") or x.get("web")):
        acciones = ('<div class="ficha-acciones">'
                    + (f'<a class="boton" href="{e(url_con_ref(x["web"]))}"{ATRIBUTOS_EXTERNO}>Visitar sitio{ICONO["externo"]}{VO}</a>'
                       if x.get("web") else "")
                    + escribir + "</div>")

    contenido = f"""<div class="ficha-pagina{' ficha-pagina--historica' if x.get('estado') == 'historica' else ''}">
  <div class="envoltura">
    <nav class="migas" aria-label="Migas de pan">
      <ol>
        <li><a href="{root}{PAGINA_ARCHIVO if x.get('estado') == 'historica' else 'index.html#directorio'}">{'Archivo' if x.get('estado') == 'historica' else 'Directorio'}</a></li>
        <li><a href="{root}index.html?v={e(x['vertical'])}#directorio">{e(VERTICALES[x['vertical']])}</a></li>
        <li aria-current="page">{e(x['nombre'])}</li>
      </ol>
    </nav>
    <a class="volver" id="volver" href="{root}{PAGINA_ARCHIVO if x.get('estado') == 'historica' else 'index.html#directorio'}">{ICONO["volver"]}{'Volver al archivo' if x.get('estado') == 'historica' else 'Volver a los resultados'}</a>
{aviso_historica(x, root)}{aviso_validada(x)}

    <header class="ficha-cabecera">
      {placa(x, root, "placa placa--grande", perezoso=False)}
      <div class="ficha-titulo">
        <h1>{e(x['nombre'])}</h1>
        {razon_html}
        <ul class="etiquetas">{etiquetas_empresa(x, root)}</ul>
      </div>
      {acciones if acciones else ''}
    </header>

    <p class="ficha-lead">{e(x['descripcion'])}</p>

    <div class="ficha-grilla">
      <div class="ficha-principal">
        <section class="panel" aria-labelledby="t-datos"><h2 id="t-datos">Datos de la empresa</h2><dl class="datos">{datos_empresa(x, root, {y["slug"]: y for y in publicadas})}</dl></section>{logros_html}
        {stack_empresa(x)}
        {personas_empresa(x)}
        {videos_empresa(x)}
{ecosistema_html}
        {faltante if faltante else ''}
      </div>
      <aside class="ficha-lateral" aria-label="Contacto y confianza">
        <section class="panel" aria-labelledby="t-contacto"><h2 id="t-contacto">{'Contacto' if lista_contactos else 'Sobre el cierre'}</h2>{panel_contacto}</section>
        {confianza_empresa(x)}
      </aside>
    </div>
    {similares}
  </div>
</div>
{JS_VIDEO if x.get('videos') else ''}
{JS_VOLVER}"""

    titulo = f"{x['nombre']} — {VERTICALES[x['vertical']]} en {x['provincia']} · Tech Cuyo"
    if historica:
        titulo = f"{x['nombre']} (ficha histórica) — {VERTICALES[x['vertical']]} en {x['provincia']} · Tech Cuyo"
    return render_base(
        base,
        titulo=titulo,
        descripcion=x["descripcion"],
        contenido=contenido,
        root=root,
        activo="inicio",
        ruta=f"empresa/{x['slug']}.html",
        jsonld=jsonld_ficha(x, titulo),
    )


def pagina_archivo(historicas: list[dict], publicadas: list[dict], base: str) -> str:
    """El archivo: las empresas que pasaron por el directorio y dejaron de operar.

    No es una lista de descartes —esas no se publican— sino el registro de lo que existió.
    """
    root = ""
    orden = sorted(historicas, key=lambda x: (-((x.get("cierre") or {}).get("anio") or 0), normalizar(x["nombre"])))
    tarjetas = "\n".join(tarjeta(x, root, i) for i, x in enumerate(orden))
    cuenta = {k: 0 for k in CIERRES}
    for x in historicas:
        m = (x.get("cierre") or {}).get("motivo")
        if m in cuenta:
            cuenta[m] += 1
    detalle = " · ".join(f"{CIERRES_CORTO[k]}: {n}" for k, n in cuenta.items() if n)
    contenido = f"""<section class="archivo" aria-labelledby="titulo-archivo">
  <div class="envoltura">
    <p class="sobretitulo">{ICONO["tumba"]}{len(historicas)} ficha{'s' if len(historicas) != 1 else ''} · archivo del ecosistema</p>
    <h1 id="titulo-archivo">Archivo</h1>
    <p class="archivo-bajada">Empresas que tuvieron ficha en el directorio y dejaron de operar. No son descartes: son
    registro. La ficha se conserva con los datos de su última revisión para que el ecosistema no pierda la memoria de
    quién estuvo —y quién aprendió qué— y para que un agente que busca una empresa que ya no existe encuentre la
    respuesta en vez de un 404.</p>
    <p class="archivo-meta">{e(detalle)} · Las {len(publicadas)} empresas activas están en el
    <a href="{root}index.html#directorio">directorio</a>.</p>
    <ul class="fichas" role="list">
{tarjetas}
    </ul>
    <p class="archivo-pie">¿Conocés una empresa de Cuyo que cerró y no está acá? <a href="mailto:techcuyo@gmail.com">Escribinos</a>.</p>
  </div>
</section>
"""
    titulo = "Empresas de tecnología de Cuyo que cerraron — Archivo · Tech Cuyo"
    return render_base(
        base,
        titulo=titulo,
        descripcion=f"Archivo del directorio: {len(historicas)} empresas de tecnología de Cuyo que dejaron de operar, con la ficha y la fuente del cierre.",
        contenido=contenido,
        root=root,
        activo="inicio",
        ruta=PAGINA_ARCHIVO,
        jsonld=json_ld([{
            "@type": "CollectionPage",
            "@id": f"{SITIO_URL}/{PAGINA_ARCHIVO}",
            "url": f"{SITIO_URL}/{PAGINA_ARCHIVO}",
            "name": titulo,
            "inLanguage": "es-AR",
            "about": "Empresas de tecnología de Cuyo que dejaron de operar",
            "hasPart": [{"@type": "Organization", "@id": f"{SITIO_URL}/empresa/{x['slug']}.html#organizacion",
                         "name": x["nombre"]} for x in orden],
        }]),
    )


def ident_institucion(i: dict) -> str:
    """Ancla de la tarjeta del ecosistema: el nombre normalizado, porque `instituciones` no tiene slug.

    Los paréntesis de «Parque de la Industria del Conocimiento (PIC)» no sirven en un `id` ni en el
    `href` que lo busca: todo lo que no sea letra o número se colapsa en un guion.
    """
    return "org-" + re.sub(r"[^a-z0-9]+", "-", normalizar(i["nombre"])).strip("-")


# El mismo vínculo se lee desde los dos lados, y cada lado es el sujeto de su frase: en la ficha manda
# la empresa («Radica en…»), en la tarjeta manda la organización («6 empresas radican acá»). No es una
# etiqueta repetida: al revés, decir «radica» en la tarjeta del parque no dice nada.
VINCULO_EMPRESA = {
    "cubre": "La cubrió",   # pasado: la nota ya salió
    "radica": "Radica en",
    "acelera": "La aceleró",
    "apoya": "La respaldó",
    "socia": "Es socia de",
    "representa": "Su cara institucional es",
}


def vinculos_a_empresa(empresa: str, instituciones: list[dict]) -> list[tuple[dict, dict]]:
    """Las aristas que apuntan a esta empresa, en el orden del registro (organización, vínculo)."""
    return [(i, v) for i in instituciones for v in (i.get("vinculos") or []) if v.get("empresa") == empresa]


def panel_ecosistema(x: dict, instituciones: list[dict], root: str) -> str:
    """Lo que el ecosistema dice de esta empresa: dónde radica, quién la cubre, quién la aceleró."""
    aristas = vinculos_a_empresa(x["slug"], instituciones)
    if not aristas:
        return ""
    items = []
    for org, v in aristas:
        desde = f' <span class="vinculo-desde">desde {e(str(v["desde"]))}</span>' if v.get("desde") else ""
        items.append(f'<li><span class="vinculo-tipo">{e(VINCULO_EMPRESA[v["tipo"]])}</span>'
                     f'<a href="{root}ecosistema.html#{e(ident_institucion(org))}">{e(org["nombre"])}</a>{desde}</li>')
    return (f'<section class="panel" aria-labelledby="t-eco"><h2 id="t-eco">Ecosistema</h2>'
            f'<ul class="vinculos">{"".join(items)}</ul></section>')


def institucion(i: dict) -> str:
    """Tarjeta de institución: la misma .ficha de las empresas, sin placa (no hay logos de instituciones).

    Con web, el nombre es el único enlace y su ::after estira el clic a toda la tarjeta, como en el
    directorio; el dominio va al pie. Sin web pero con **fuente**, la tarjeta se comporta igual —el destino
    es la nota que la sostiene— y el pie dice de dónde sale en lugar del dominio: la institución no tiene
    sitio propio, pero el lector tiene que poder verificar el dato con el mismo gesto que en las demás.
    Sin web ni fuente, la tarjeta no reacciona al hover.
    """
    fuente = i.get("fuente") or {}
    destino = i.get("web") or fuente.get("url")
    ancla = f' id="{e(ident_institucion(i))}"'
    if not destino:
        return (f'<li class="ficha ficha--estatica"{ancla}><div class="ficha-cuerpo"><h3 class="ficha-nombre">{e(i["nombre"])}</h3>'
                f'<p class="ficha-desc">{e(i["detalle"])}</p></div></li>')
    pie_txt = dominio(i["web"], corto=True) if i.get("web") else f'Fuente: {fuente.get("nombre") or dominio(destino)}' 
    return (f'<li class="ficha"{ancla}><div class="ficha-cuerpo"><h3 class="ficha-nombre">'
            f'<a class="ficha-enlace" href="{e(url_con_ref(destino))}"{ATRIBUTOS_EXTERNO}>'
            f'{e(i["nombre"])}{VO}</a></h3>'
            f'<p class="ficha-desc">{e(i["detalle"])}</p></div>'
            f'<div class="ficha-pie"><span class="dominio">{e(pie_txt)}</span>{IR}</div></li>')


def pagina_ecosistema(data: dict, base: str) -> str:
    inst = data.get("instituciones", [])
    # Orden de las filas. Lo institucional arriba (quiénes son y qué sostienen el ecosistema: cámaras,
    # consorcios, parques, redes federales, universidades y plataformas) y después lo que se mueve —programas,
    # comunidades, eventos— hasta los medios. Redes, universidades y plataformas subieron detrás de Parques el
    # 2026-12-11: estaban tan abajo que no se veían (pedido de Eze).
    grupos = [
        ("cámara", "Cámaras y asociaciones"),
        ("consorcio", "Consorcios"),
        ("parque", "Parques tecnológicos"),
        ("red", "Redes federales"),
        ("universidad", "Universidades"),
        ("plataforma", "Plataformas internacionales"),
        ("ecosistema", "Programas y redes"),
        ("comunidad", "Comunidades"),
        ("evento", "Eventos"),
        ("medio", "Medios"),
    ]
    # Cada grupo es una fila del registro: título y cantidad a la izquierda, tarjetas a la derecha.
    bloques = []
    for clave, titulo in grupos:
        items = [i for i in inst if i.get("tipo") == clave]
        if not items:
            continue
        ident = f"grupo-{normalizar(clave)}"
        cantidad = f"{len(items)} organización" if len(items) == 1 else f"{len(items)} organizaciones"
        tarjetas = chr(10).join(f"        {institucion(i)}" for i in items)
        bloques.append(
            f"""    <section class="conjunto" aria-labelledby="{ident}">
      <div class="conjunto-cabecera"><h2 id="{ident}">{e(titulo)}</h2><p class="conjunto-n">{cantidad}</p></div>
      <ul class="fichas" role="list">
{tarjetas}
      </ul>
    </section>"""
        )

    camaras = sum(1 for i in inst if i.get("tipo") == "cámara")
    universidades = sum(1 for i in inst if i.get("tipo") == "universidad")
    medios = sum(1 for i in inst if i.get("tipo") == "medio")
    comunidades = sum(1 for i in inst if i.get("tipo") == "comunidad")
    registro = [("Organizaciones", len(inst)), ("Cámaras", camaras), ("Universidades", universidades),
                ("Comunidades", comunidades), ("Medios", medios)]
    registro_html = "".join(f"<div><dt>{t}</dt><dd>{n}</dd></div>" for t, n in registro)

    contenido = f"""<section class="hero hero--pagina" aria-labelledby="titulo-eco">
  {curvas()}
  <div class="envoltura">
    <p class="sobretitulo aparece" style="--i:0">El ecosistema · Mendoza · San Juan · San Luis</p>
    <h1 id="titulo-eco" class="aparece" style="--i:1">Las organizaciones del <em>ecosistema tech de Cuyo.</em></h1>
    <p class="bajada aparece" style="--i:2">Cámaras, consorcios, parques, programas, comunidades, eventos, universidades y medios de Mendoza, San Juan y San Luis. También plataformas internacionales que impulsan el desarrollo regional.</p>
    <dl class="registro-linea aparece" style="--i:3">{registro_html}</dl>
  </div>
</section>

<div class="ecosistema">
  <div class="envoltura">
{chr(10).join(bloques)}
  </div>
</div>"""

    return render_base(
        base,
        titulo="Ecosistema tech de Cuyo — cámaras, parques, comunidades, eventos, universidades y medios · Tech Cuyo",
        descripcion="Cámaras, consorcios, parques tecnológicos, programas, comunidades, eventos, universidades, medios y plataformas internacionales del ecosistema tech de Mendoza, San Juan y San Luis.",
        contenido=contenido,
        root="",
        activo="eco",
        ruta="ecosistema.html",
        jsonld=jsonld_ecosistema(data),
    )


# ---------- Mapa de mercado ----------
# Todas las empresas en una vista, agrupadas por rubro o por provincia, cada logo enlazado a su
# ficha. La página es HTML (se lee y se toca en cualquier ancho, y anda sin JS); la imagen
# descargable es el mismo mapa dibujado como afiche en el navegador (JS_MAPA), con los colores del
# modo en pantalla. Diseño aprobado: odd/referencia/mapa-src/generar.py (propuesta 2).

# Sigla de cada provincia. Su color es un token de estilos.css (--p-mza, --p-sj, --p-sl), validado
# como paleta categórica en los dos modos; la sigla va escrita para no depender solo del color.
PROV_SIGLA = {"Mendoza": "MZA", "San Juan": "SJ", "San Luis": "SL"}


def color_prov(p: str) -> str:
    return f"var(--p-{PROV_SIGLA[p].lower()})"


def enumerar(partes: list[str]) -> str:
    """'a', 'a y b', 'a, b y c'."""
    return partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + " y " + partes[-1]


def por_rubro(empresas: list[dict]) -> list[tuple[str, list[dict]]]:
    """Rubros con empresas, del más poblado al menos; los empates siguen el orden de RUBROS."""
    grupos = [(k, [x for x in empresas if x["vertical"] == k]) for k in VERTICALES]
    return sorted([g for g in grupos if g[1]], key=lambda g: -len(g[1]))


def mapa_logo(x: dict, con_sigla: bool) -> str:
    """Placa chica con el logo y el nombre abajo; todo es un enlace a la ficha."""
    lg = logo_de(x)
    if lg:
        oscura = " placa--oscura" if lg["oscura"] else ""
        placa_html = (f'<span class="mapa-placa{oscura}" style="--w:{lg["ancho"]}px">'
                      f'<img src="logos/{e(lg["archivo"])}" alt="" width="{lg["w"]}" height="{lg["h"]}" '
                      f'loading="lazy" decoding="async"></span>')
    else:
        placa_html = (f'<span class="mapa-placa"><span class="monograma" aria-hidden="true">'
                      f'{e(inicial(x["nombre"]))}</span></span>')
    sigla = ""
    if con_sigla:
        p = x["provincia"]
        sigla = (f'<span class="sigla" style="--p:{color_prov(p)}" aria-hidden="true">{PROV_SIGLA[p]}</span>'
                 f'<span class="vo">, {e(p)}</span>')
    return (f'<li><a class="mapa-logo" href="empresa/{e(x["slug"])}.html">{placa_html}'
            f'<span class="mapa-nombre">{e(x["nombre"])}</span>{sigla}</a></li>')


def mapa_caja(rubro: str, empresas: list[dict], nivel: int, prefijo: str, provincia: str = "") -> str:
    """Caja de un rubro: nombre (enlace al directorio filtrado), cantidad y logos.

    En la vista por rubro (`provincia` vacía) la barrita muestra el reparto entre provincias y
    cada logo lleva su sigla; dentro de una provincia eso sobra y queda un filete.
    """
    n = len(empresas)
    filtro = f"p={PROV_SLUG[provincia]}&amp;v={rubro}" if provincia else f"v={rubro}"
    if provincia:
        empresas = sorted(empresas, key=lambda x: normalizar(x["nombre"]))
        guia = '<div class="mapa-filete"></div>'
    else:
        empresas = sorted(empresas, key=lambda x: (PROVINCIAS.index(x["provincia"]), normalizar(x["nombre"])))
        partes = [(p, sum(1 for x in empresas if x["provincia"] == p)) for p in PROVINCIAS]
        partes = [(p, k) for p, k in partes if k]
        barras = "".join(f'<span style="--p:{color_prov(p)};flex:{k} 1 0"></span>' for p, k in partes)
        texto = enumerar([f"{k} de {p}" for p, k in partes])
        guia = f'<div class="mapa-reparto" role="img" aria-label="{e(texto)}">{barras}</div>'
    logos = "\n".join(f"        {mapa_logo(x, not provincia)}" for x in empresas)
    ident = f"{prefijo}-{rubro}"
    unidad = "empresa" if n == 1 else "empresas"
    return f"""    <section class="mapa-caja" aria-labelledby="{ident}">
      <div class="mapa-caja-cabecera"><h{nivel} id="{ident}"><a href="index.html?{filtro}#directorio">{e(VERTICALES[rubro])}<span class="vo">, ver en el directorio</span></a></h{nivel}><span class="mapa-n">{n}<span class="vo"> {unidad}</span></span></div>
      {guia}
      <ul class="mapa-logos" role="list">
{logos}
      </ul>
    </section>"""


def datos_mapa(publicadas: list[dict], corte: str) -> str:
    """Lo mínimo para dibujar el afiche en el navegador, como JSON seguro dentro de <script>."""
    empresas = []
    for x in publicadas:
        item = {"s": x["slug"], "n": x["nombre"], "p": x["provincia"], "r": x["vertical"]}
        lg = logo_de(x)
        if lg:
            item.update({"l": f"logos/{lg['archivo']}", "w": lg["w"], "h": lg["h"], "o": lg["oscura"]})
        empresas.append(item)
    datos = {
        "url": SITIO_URL,
        "fecha": fecha_corta(corte),
        "provincias": [{"id": p, "sigla": PROV_SIGLA[p]} for p in PROVINCIAS],
        "rubros": VERTICALES,
        "empresas": empresas,
    }
    return json_en_script(datos)


JS_MAPA = r"""<script>
(() => {
  const d = document, raiz = d.documentElement;
  const datos = JSON.parse(d.getElementById('mapa-datos').textContent);

  // Agrupar por rubro o por provincia: las dos vistas vienen hechas, el botón muestra una.
  const botones = [...d.querySelectorAll('[data-agrupar]')];
  const vistas = [...d.querySelectorAll('[data-mapa-vista]')];
  const agrupado = d.getElementById('mapa-agrupado');
  let modo = 'rubro';
  botones.forEach(b => b.addEventListener('click', () => {
    modo = b.dataset.agrupar;
    botones.forEach(x => x.setAttribute('aria-pressed', String(x === b)));
    vistas.forEach(v => { v.hidden = v.dataset.mapaVista !== modo; });
    // La bajada del encabezado dice cómo está agrupado lo que se ve.
    agrupado.textContent = modo === 'rubro' ? 'por rubro' : 'por provincia';
  }));

  // ---- Afiche descargable: el mismo mapa en SVG, en el modo que se ve en pantalla.
  // Las medidas son las de la propuesta aprobada: 2400 px de ancho, 6 columnas, cajas de rubro
  // en mampostería (las de más de 15 empresas ocupan dos columnas).
  const W = 2400, M = 80, COLS = 6, CG = 26, COLW = (W - 2 * M - (COLS - 1) * CG) / COLS;
  const PAD = 14, TW = (COLW - 2 * PAD - 2 * 10) / 3, TG = 10, PLATE = 50, TH = PLATE + 22, HEAD = 58;
  const PROVS = datos.provincias.map(p => p.id);
  const SIGLA = Object.fromEntries(datos.provincias.map(p => [p.id, p.sigla]));
  const empresas = datos.empresas;
  const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const porNombre = (a, b) => a.n.localeCompare(b.n, 'es');
  const oscuro = () => (raiz.getAttribute('data-tema') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'oscuro' : 'claro')) === 'oscuro';
  let T, F;

  // Colores y fuentes salen de los tokens de estilos.css: una sola fuente de verdad para página y afiche.
  function leerTema() {
    const c = getComputedStyle(raiz), v = k => c.getPropertyValue(k).trim();
    T = {bg: v('--papel'), box: v('--superficie'), ink: v('--tinta'), ink2: v('--tinta-2'), rule: v('--linea'),
      accent: v('--ocre'), plate: v('--placa'), plateDark: v('--placa-oscura'), onProv: v('--sobre-p'),
      prov: Object.fromEntries(PROVS.map(p => [p, v('--p-' + SIGLA[p].toLowerCase())]))};
    F = {d: v('--f-display'), t: v('--f-texto'), m: v('--f-datos')};
  }

  const ctx = d.createElement('canvas').getContext('2d');
  function recortar(texto, max, fuente) {
    ctx.font = fuente;
    if (ctx.measureText(texto).width <= max) return texto;
    let t = texto;
    while (t.length > 1 && ctx.measureText(t + '…').width > max) t = t.slice(0, -1);
    return t.trimEnd() + '…';
  }

  // Mampostería: cada caja va a la columna (o par de columnas) donde termina más arriba.
  function mamposteria(cajas) {
    const alturas = new Array(COLS).fill(0), salida = [];
    cajas.forEach(b => {
      let mejor = null;
      for (let c = 0; c + b.span <= COLS; c++) {
        const y = Math.max(...alturas.slice(c, c + b.span));
        if (!mejor || y < mejor.y - .5) mejor = {c, y};
      }
      salida.push({...b, col: mejor.c, y: mejor.y});
      for (let c = mejor.c; c < mejor.c + b.span; c++) alturas[c] = mejor.y + b.h + CG;
    });
    return {cajas: salida, alto: Math.max(...alturas) - CG};
  }
  function caja(rubro, lista, conReparto) {
    const span = lista.length > 15 ? 2 : 1, per = span * 3, filas = Math.ceil(lista.length / per);
    return {rubro, lista, span, per, conReparto, h: HEAD + filas * TH + (filas - 1) * TG + PAD};
  }
  function porRubro(lista, orden, conReparto) {
    return Object.keys(datos.rubros).map(r => lista.filter(c => c.r === r)).filter(l => l.length)
      .map(l => caja(l[0].r, l.sort(orden), conReparto))
      .sort((a, b) => b.lista.length - a.lista.length);
  }

  function logo(c, x, y, conSigla, uris) {
    const uri = uris[c.s];
    let s = `<a href="${esc(datos.url)}/empresa/${esc(c.s)}.html" target="_blank"><g transform="translate(${x.toFixed(1)} ${y.toFixed(1)})">`;
    s += `<rect width="${TW.toFixed(1)}" height="${PLATE}" rx="7" fill="${c.o ? T.plateDark : T.plate}" stroke="${c.o ? T.plateDark : T.rule}"/>`;
    if (uri) {
      // Misma superficie de tinta para todos los logos (como en las tarjetas), con tope en la placa.
      const asp = c.w / c.h, maxW = TW - 20, maxH = PLATE - 18;
      let w = Math.sqrt(1500 * asp), h = w / asp;
      if (h > maxH) { h = maxH; w = h * asp; }
      if (w > maxW) { w = maxW; h = w / asp; }
      s += `<image href="${uri}" x="${((TW - w) / 2).toFixed(1)}" y="${((PLATE - h) / 2).toFixed(1)}" width="${w.toFixed(1)}" height="${h.toFixed(1)}" preserveAspectRatio="xMidYMid meet" style="mix-blend-mode:${c.o ? 'screen' : 'multiply'}"/>`;
    } else {
      s += `<text x="${TW / 2}" y="${PLATE / 2 + 6}" text-anchor="middle" class="m-monograma">${esc(recortar(c.n, TW - 14, `600 15px ${F.d}`))}</text>`;
    }
    if (conSigla) {
      const sg = SIGLA[c.p], pw = sg.length * 7 + 10;
      s += `<rect x="${(TW - pw - 4).toFixed(1)}" y="-5" width="${pw}" height="15" rx="7.5" fill="${T.prov[c.p]}" stroke="${T.box}" stroke-width="2"/>`;
      s += `<text x="${(TW - 4 - pw / 2).toFixed(1)}" y="6.2" text-anchor="middle" class="m-sigla">${sg}</text>`;
    }
    s += `<text x="${TW / 2}" y="${PLATE + 16}" text-anchor="middle" class="m-nombre">${esc(recortar(c.n, TW - 2, `500 12.5px ${F.t}`))}</text>`;
    return s + '</g></a>';
  }
  function dibujarCaja(b, x0, y0, uris) {
    const w = b.span * COLW + (b.span - 1) * CG;
    let s = `<g transform="translate(${x0.toFixed(1)} ${y0.toFixed(1)})">`;
    s += `<rect width="${w.toFixed(1)}" height="${b.h.toFixed(1)}" rx="14" fill="${T.box}" stroke="${T.rule}"/>`;
    s += `<text x="${PAD}" y="31" class="m-caja">${esc(datos.rubros[b.rubro])}</text>`;
    s += `<text x="${(w - PAD).toFixed(1)}" y="31" text-anchor="end" class="m-cuenta">${b.lista.length}</text>`;
    if (b.conReparto) {
      // Reparto por provincia: un tramo por provincia, con 2 px de separación entre tramos.
      const ancho = w - 2 * PAD, tramos = PROVS.map(p => [p, b.lista.filter(c => c.p === p).length]).filter(([, n]) => n);
      let x = PAD;
      const util = ancho - (tramos.length - 1) * 2;
      tramos.forEach(([p, n]) => {
        const tw = util * n / b.lista.length;
        s += `<rect x="${x.toFixed(1)}" y="40" width="${Math.max(tw, 3).toFixed(1)}" height="6" rx="3" fill="${T.prov[p]}"/>`;
        x += tw + 2;
      });
    } else {
      s += `<rect x="${PAD}" y="40" width="${(w - 2 * PAD).toFixed(1)}" height="1" fill="${T.rule}"/>`;
    }
    const gap = (w - 2 * PAD - b.per * TW) / (b.per - 1);
    b.lista.forEach((c, i) => {
      s += logo(c, PAD + (i % b.per) * (TW + gap), HEAD + Math.floor(i / b.per) * (TH + TG), b.conReparto, uris);
    });
    return s + '</g>';
  }

  function afiche(uris) {
    leerTema();
    const total = empresas.length;
    let cuerpo = '', y = 300;
    if (modo === 'rubro') {
      const orden = (a, b) => PROVS.indexOf(a.p) - PROVS.indexOf(b.p) || porNombre(a, b);
      const m = mamposteria(porRubro(empresas, orden, true));
      m.cajas.forEach(b => { cuerpo += dibujarCaja(b, M + b.col * (COLW + CG), y + b.y, uris); });
      y += m.alto;
    } else {
      PROVS.forEach((p, k) => {
        const lista = empresas.filter(c => c.p === p);
        if (!lista.length) return;
        cuerpo += `<text x="${M}" y="${y + 40}" class="m-banda">${esc(p)}</text>`;
        cuerpo += `<text x="${M}" y="${y + 70}" class="m-banda-sub">${lista.length} empresas · ${Math.round(lista.length * 100 / total)}% del directorio</text>`;
        cuerpo += `<rect x="${M}" y="${y + 84}" width="${W - 2 * M}" height="3" rx="1.5" fill="${T.prov[p]}"/>`;
        y += 110;
        const m = mamposteria(porRubro(lista, porNombre, false));
        m.cajas.forEach(b => { cuerpo += dibujarCaja(b, M + b.col * (COLW + CG), y + b.y, uris); });
        y += m.alto + (k < PROVS.length - 1 ? 60 : 0);
      });
    }
    const H = Math.ceil(y + 150);
    const leyenda = PROVS.map((p, i) => {
      const sg = SIGLA[p], pw = sg.length * 9 + 16, x = W - M - (PROVS.length - i) * 230 + 20;
      const n = empresas.filter(c => c.p === p).length;
      return `<g transform="translate(${x} 150)"><rect width="${pw}" height="24" rx="12" fill="${T.prov[p]}"/>` +
        `<text x="${pw / 2}" y="16.5" text-anchor="middle" class="m-sigla-l">${sg}</text>` +
        `<text x="${pw + 10}" y="17" class="m-ley">${esc(p)}</text>` +
        `<text x="${pw + 10}" y="44" class="m-ley-n">${n} empresas</text></g>`;
    }).join('');
    return `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">
<title>El ecosistema tech de Cuyo · Tech Cuyo</title>
<style>
text{font-family:${F.t}}
.m-titulo{font:600 76px ${F.d};fill:${T.ink};letter-spacing:-1px}
.m-sub{font:400 28px ${F.t};fill:${T.ink2}}
.m-ojo{font:700 18px ${F.m};fill:${T.accent};letter-spacing:3px}
.m-caja{font:600 23px ${F.d};fill:${T.ink}}
.m-cuenta{font:600 20px ${F.m};fill:${T.ink2}}
.m-nombre{font:500 12.5px ${F.t};fill:${T.ink2}}
.m-monograma{font:600 15px ${F.d};fill:${T.ink}}
.m-sigla{font:700 9.5px ${F.m};fill:${T.onProv}}
.m-sigla-l{font:700 13px ${F.m};fill:${T.onProv}}
.m-ley{font:600 22px ${F.t};fill:${T.ink}}
.m-ley-n{font:400 18px ${F.m};fill:${T.ink2}}
.m-banda{font:600 44px ${F.d};fill:${T.ink}}
.m-banda-sub{font:400 21px ${F.m};fill:${T.ink2}}
.m-pie{font:400 17px ${F.t};fill:${T.ink2}}
.m-pie-b{font:600 19px ${F.d};fill:${T.ink}}
</style>
<rect width="${W}" height="${H}" fill="${T.bg}"/>
<text x="${M}" y="96" class="m-ojo">TECH CUYO · ${modo === 'rubro' ? 'MAPA DE MERCADO' : 'MAPA POR PROVINCIA'}</text>
<text x="${M}" y="178" class="m-titulo">El ecosistema tech de Cuyo</text>
<text x="${M}" y="228" class="m-sub">${total} empresas de software y tecnología de Mendoza, San Juan y San Luis${modo === 'rubro' ? ', por rubro' : ''}</text>
${leyenda}
<rect x="${M}" y="262" width="${W - 2 * M}" height="1" fill="${T.rule}"/>
${cuerpo}
<rect x="${M}" y="${H - 104}" width="${W - 2 * M}" height="1" fill="${T.rule}"/>
<text x="${M}" y="${H - 62}" class="m-pie-b">techcuyo.ar</text>
<text x="${M + 140}" y="${H - 62}" class="m-pie">Directorio verificado de empresas de tecnología de Cuyo · Fichas publicadas al ${esc(datos.fecha)} · Logos de uso nominativo, tomados del sitio de cada empresa.</text>
</svg>`;
  }

  // Los logos se incrustan como data URI: un SVG que se rasteriza como imagen no carga archivos
  // externos, y así el SVG descargado también se ve completo fuera del sitio. Los de mapa de bits
  // se achican antes (en el afiche miden ~80 px), para que el archivo no pese de más.
  const cache = {};
  async function uriDe(c) {
    const r = await fetch(c.l);
    if (!r.ok) throw new Error(r.status);
    const blob = await r.blob();
    if (/\.svg$/i.test(c.l)) return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(await blob.text());
    const bmp = await createImageBitmap(blob);
    const k = Math.min(1, 320 / bmp.width, 96 / bmp.height);
    const cv = d.createElement('canvas');
    cv.width = Math.max(1, Math.round(bmp.width * k));
    cv.height = Math.max(1, Math.round(bmp.height * k));
    cv.getContext('2d').drawImage(bmp, 0, 0, cv.width, cv.height);
    return cv.toDataURL('image/png');
  }
  async function logos(avisar) {
    const conLogo = empresas.filter(c => c.l);
    let listos = conLogo.filter(c => c.s in cache).length;
    await Promise.all(conLogo.filter(c => !(c.s in cache)).map(async c => {
      try { cache[c.s] = await uriDe(c); } catch (err) { cache[c.s] = null; }
      avisar(`Preparando los logos… ${++listos} de ${conLogo.length}`);
    }));
    return cache;
  }

  const estado = d.getElementById('mapa-estado');
  const descargas = [...d.querySelectorAll('[data-descargar]')];
  const nombreArchivo = ext => `mapa-tech-cuyo-por-${modo}${oscuro() ? '-oscuro' : ''}.${ext}`;
  function guardar(blob, nombre) {
    const a = d.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = nombre;
    d.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  }
  function png(svg) {
    return new Promise((ok, mal) => {
      const W0 = W, H0 = +svg.match(/height="(\d+)"/)[1];
      // 2x para pantallas densas, con tope de 16 megapíxeles (el límite de canvas de Safari en iOS).
      const k = Math.min(2, Math.sqrt(16e6 / (W0 * H0)));
      const url = URL.createObjectURL(new Blob([svg], {type: 'image/svg+xml'}));
      const img = new Image();
      img.onload = () => setTimeout(() => {
        const cv = d.createElement('canvas');
        cv.width = Math.round(W0 * k);
        cv.height = Math.round(H0 * k);
        const c2 = cv.getContext('2d');
        c2.scale(k, k);
        c2.drawImage(img, 0, 0, W0, H0);
        URL.revokeObjectURL(url);
        cv.toBlob(b => (b ? ok({blob: b, w: cv.width, h: cv.height}) : mal()), 'image/png');
      }, 150);
      img.onerror = () => { URL.revokeObjectURL(url); mal(); };
      img.src = url;
    });
  }
  descargas.forEach(b => b.addEventListener('click', async () => {
    const tipo = b.dataset.descargar;
    descargas.forEach(x => { x.disabled = true; });
    try {
      const svg = afiche(await logos(t => { estado.textContent = t; }));
      if (tipo === 'svg') {
        guardar(new Blob([svg], {type: 'image/svg+xml'}), nombreArchivo('svg'));
        estado.textContent = 'Listo: SVG descargado.';
      } else {
        estado.textContent = 'Generando la imagen…';
        const r = await png(svg);
        guardar(r.blob, nombreArchivo('png'));
        estado.textContent = `Listo: PNG de ${r.w} × ${r.h} px.`;
      }
    } catch (err) {
      estado.textContent = 'No se pudo generar la imagen en este navegador. Probá con el SVG.';
    } finally {
      descargas.forEach(x => { x.disabled = false; });
    }
  }));
})();
</script>"""


def pagina_mapa(publicadas: list[dict], base: str) -> str:
    total = len(publicadas)
    corte = max(x["ultima_revision"] for x in publicadas)
    rubros = por_rubro(publicadas)

    vista_rubro = "\n".join(mapa_caja(r, lista, 2, "r") for r, lista in rubros)
    bloques_prov = []
    for p in PROVINCIAS:
        de_p = [x for x in publicadas if x["provincia"] == p]
        if not de_p:
            continue
        sig = PROV_SIGLA[p].lower()
        cajas = "\n".join(mapa_caja(r, lista, 3, f"p-{sig}", p) for r, lista in por_rubro(de_p))
        bloques_prov.append(f"""  <section class="mapa-provincia" aria-labelledby="mp-{sig}" style="--p:{color_prov(p)}">
    <div class="mapa-provincia-cabecera"><h2 id="mp-{sig}"><a href="index.html?p={PROV_SLUG[p]}#directorio">{e(p)}<span class="vo">, ver en el directorio</span></a></h2><p>{len(de_p)} empresas · {round(len(de_p) * 100 / total)}% del directorio</p></div>
    <div class="mapa-cajas">
{cajas}
    </div>
  </section>""")

    registro = [("Empresas", total), ("Rubros", len(rubros))]
    registro += [(p, sum(1 for x in publicadas if x["provincia"] == p)) for p in PROVINCIAS]
    registro_html = "".join(f"<div><dt>{e(t)}</dt><dd>{n}</dd></div>" for t, n in registro)
    leyenda = "".join(
        f'<li><span class="sigla" style="--p:{color_prov(p)}" aria-hidden="true">{PROV_SIGLA[p]}</span>{e(p)}</li>'
        for p in PROVINCIAS
    )
    bajar = ICONO["descargar"]

    contenido = f"""<section class="hero hero--pagina" aria-labelledby="titulo-mapa">
  {curvas()}
  <div class="envoltura">
    <p class="sobretitulo aparece" style="--i:0">Mapa de mercado · Mendoza · San Juan · San Luis</p>
    <h1 id="titulo-mapa" class="aparece" style="--i:1">Las empresas tech de Cuyo, <em>en un solo mapa.</em></h1>
    <p class="bajada aparece" style="--i:2">Las {total} empresas del directorio agrupadas <span id="mapa-agrupado">por rubro</span>, cada una con su logo y su provincia. Tocá un logo para abrir su ficha, o descargá el mapa como imagen para compartirlo =)</p>
    <dl class="registro-linea aparece" style="--i:3">{registro_html}</dl>
  </div>
</section>

<div class="mapa">
  <div class="envoltura">
    <div class="mapa-barra">
      <div class="mapa-agrupar solo-js">
        <span class="mapa-rotulo" id="rotulo-agrupar">Agrupar por</span>
        <div class="segmentos" role="group" aria-labelledby="rotulo-agrupar">
          <button type="button" data-agrupar="rubro" aria-pressed="true">Rubro</button>
          <button type="button" data-agrupar="provincia" aria-pressed="false">Provincia</button>
        </div>
      </div>
      <ul class="mapa-leyenda" role="list" aria-label="Siglas de provincia">{leyenda}</ul>
      <div class="mapa-descargas solo-js">
        <button type="button" class="boton boton--chico boton--fantasma" data-descargar="svg">{bajar}<span class="vo">Descargar </span>SVG</button>
        <button type="button" class="boton boton--chico" data-descargar="png">{bajar}Descargar PNG</button>
      </div>
      <p class="mapa-estado solo-js" id="mapa-estado" role="status" aria-live="polite"></p>
    </div>
    <div class="mapa-cajas" data-mapa-vista="rubro">
{vista_rubro}
    </div>
    <div data-mapa-vista="provincia" hidden>
{chr(10).join(bloques_prov)}
    </div>
    <p class="mapa-pie">Fichas publicadas al {fecha_corta(corte)}. La imagen se descarga con la agrupación elegida y en el modo que estés viendo: claro para un informe, oscuro para redes. Logos de uso nominativo, tomados del sitio de cada empresa.</p>
  </div>
</div>
<script type="application/json" id="mapa-datos">{datos_mapa(publicadas, corte)}</script>
{JS_MAPA}"""

    return render_base(
        base,
        titulo="Mapa del ecosistema tech de Cuyo — todas las empresas por rubro · Tech Cuyo",
        descripcion=f"Las {total} empresas de software y tecnología de Mendoza, San Juan y San Luis en un mapa de mercado por rubro y provincia, con enlace a cada ficha. Descargable como imagen.",
        contenido=contenido,
        root="",
        activo="mapa",
        ruta=PAGINA_MAPA,
        jsonld=jsonld_mapa(total),
    )


def jsonld_mapa(total: int) -> str:
    """La página es otra vista del mismo directorio: se declara como colección, sin repetir la lista."""
    return json_ld([{
        "@type": "CollectionPage",
        "@id": f"{SITIO_URL}/{PAGINA_MAPA}",
        "url": f"{SITIO_URL}/{PAGINA_MAPA}",
        "name": "Mapa del ecosistema tech de Cuyo",
        "description": f"Las {total} empresas del directorio agrupadas por rubro y provincia.",
        "inLanguage": "es-AR",
        "isPartOf": {"@id": ID_SITIO},
    }])


def sitemap(publicadas: list[dict], historicas: list[dict] | None = None) -> str:
    """El directorio se descubre por Google: sin sitemap, las 31 fichas tardan meses.

    Las históricas entran: «¿existe X?» es una búsqueda real y la ficha es la única respuesta honesta.
    """
    historicas = historicas or []
    corte = max(x["ultima_revision"] for x in publicadas + historicas)
    urls = [
        (f"{SITIO_URL}/", corte),
        (f"{SITIO_URL}/ecosistema.html", corte),
        (f"{SITIO_URL}/{PAGINA_MAPA}", corte),
    ]
    if historicas:
        urls.append((f"{SITIO_URL}/{PAGINA_ARCHIVO}", max((x["ultima_revision"] for x in historicas), default=corte)))
    urls += [(f"{SITIO_URL}/empresa/{x['slug']}.html", x["ultima_revision"]) for x in publicadas + historicas]
    filas = "\n".join(
        f"  <url><loc>{e(u)}</loc><lastmod>{e(f)}</lastmod></url>" for u, f in urls
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{filas}\n</urlset>\n"
    )


def redirects_vercel() -> str:
    """301 de las rutas que cambiaron de nombre. Vercel lee `vercel.json` en `rootDirectory` (`site/`).

    `/mapa.html` se publicó el 2026-12-08 y puede estar compartido por WhatsApp o LinkedIn: sin el
    salto, ese enlace devolvería 404. Se escribe en cada build porque el build borra `site/`.
    Igual con `/archivo.html`: la página existe desde el 2026-12-09 con nombre corto y el slug SEO
    entró el mismo día.
    """
    return json.dumps({
        "redirects": [
            {"source": "/mapa.html", "destination": f"/{PAGINA_MAPA}", "statusCode": 301},
            {"source": "/archivo.html", "destination": f"/{PAGINA_ARCHIVO}", "statusCode": 301},
        ],
    }, ensure_ascii=False, indent=2) + "\n"


def robots(publicadas: list[dict]) -> str:
    """Política de uso por agentes de IA (Content Signals + grupos explícitos).

    La regla del sitio es una sola: **citar sí, copiar no**. Los buscadores y los
    agentes que devuelven un enlace son distribución —para un directorio, que te
    citen es el negocio—; los rastreadores de entrenamiento y los scrapers masivos
    son los que se llevan el trabajo sin devolver nada.

    Ojo: robots.txt es una declaración, no un bloqueo. El que no lo respeta sigue
    pasando; esto fija el derecho (uso reservado) y ordena a los que sí lo leen.
    """
    citan = [
        "OAI-SearchBot",
        "ChatGPT-User",
        "Claude-SearchBot",
        "Claude-User",
        "PerplexityBot",
        "Perplexity-User",
        "Amzn-SearchBot",
        "Amzn-User",
        "DuckAssistBot",
        "MistralAI-Index",
        "MistralAI-User",
        "meta-webindexer",
    ]
    entrenan = [
        "GPTBot",
        "ClaudeBot",
        "Google-Extended",
        "Applebot-Extended",
        "meta-externalagent",
        "Amazonbot",
        "CCBot",
        "Bytespider",
        "Diffbot",
        "omgili",
        "cohere-ai",
        "MistralAI-Training",
        "PetalBot",
        "ImagesiftBot",
        "anthropic-ai",
        "Claude-Web",
    ]
    senal = "Content-Signal: search=yes, ai-input=yes, ai-train=no, use=reference"
    revision = max(x["ultima_revision"] for x in publicadas)

    lineas = [
        "# Tech Cuyo - AI usage policy",
        f"# Contact: techcuyo@gmail.com | Last updated: {revision}",
        "#",
        "# Allowed: indexing, quoting and summarizing with a link back to the profile.",
        "# Not allowed: republishing the directory in whole or in substantial part,",
        "# training models on this content, or presenting the listing as your own.",
        "#",
        "# search   = build a search index and return links",
        "# ai-input = use the content to answer, citing the source",
        "# ai-train = train or fine-tune models (declined)",
        "# use      = what may be retained: reference only, not the full content",
        "",
        "# --- Search engines and agents that cite: allowed ---",
    ]
    lineas += [f"User-agent: {ua}" for ua in citan]
    lineas += [senal, "Allow: /", ""]
    lineas += ["# --- Model training and bulk scrapers: blocked ---"]
    lineas += [f"User-agent: {ua}" for ua in entrenan]
    lineas += ["Disallow: /", ""]
    lineas += [
        "# --- Everyone else: the general rule ---",
        "User-agent: *",
        senal,
        "Allow: /",
        "",
        f"Sitemap: {SITIO_URL}/sitemap.xml",
    ]
    return "\n".join(lineas) + "\n"


def rubros_json(publicadas: list[dict]) -> str:
    """Catálogo de rubros para máquinas: slug, nombre visible, sinónimos y cuántas fichas tiene.

    Es la base de las páginas por rubro y de cualquier buscador que hable «agtech» en vez de «agro»:
    el sinónimo va explícito para no tener que adivinarlo del texto.
    """
    cuenta = contar(publicadas, "vertical", list(RUBROS))
    filas = [{
        "slug": k,
        "nombre": RUBROS[k][0],
        "sinonimos": sinonimos_rubro(k),
        "empresas": cuenta.get(k, 0),
        "url": f"{SITIO_URL}/index.html?v={k}",
    } for k, _ in RUBROS.items()]
    return json.dumps({"rubros": filas}, ensure_ascii=False, indent=2) + "\n"


def llms_txt(publicadas: list[dict], data: dict, historicas: list[dict] | None = None) -> str:
    """Mapa del sitio para agentes, en el formato llms.txt.

    A propósito **no** lista las fichas una por una: un archivo con las 108
    empresas en texto plano es el volcado perfecto para clonar el directorio en
    una sola request. El mapa dice qué hay, dónde está y cómo citarlo; el que
    quiera el dato entra a la ficha (y ahí sí queda el log).
    """
    n = len(publicadas)
    historicas = historicas or []
    instituciones = data.get("instituciones", [])
    provincias = " · ".join(f"{p} {sum(1 for x in publicadas if x['provincia'] == p)}" for p in PROVINCIAS)
    linea_archivo = (f"- {len(historicas)} historical profiles: companies that had a profile and no longer\n"
                     f"  operate, kept as a record with the date and source of closure.\n" if historicas else "")
    return f"""# Tech Cuyo

> Verified directory of technology companies in Mendoza, San Juan and San Luis
> (Argentina): {n} company profiles and {len(instituciones)} ecosystem organizations.
> Every profile is built by hand from the source (company site, LinkedIn, press) and
> reviewed; it is not a scrape of someone else's directory.

## What is here

- {n} technology companies from the region: what they do, size, stack, city, whether
  they export and whether they are hiring. Coverage: {provincias}.
{linea_archivo}- {len(instituciones)} ecosystem organizations: chambers, clusters, tech hubs, public
  programs, universities and events.

## Main pages

- [Directory]({SITIO_URL}/): the full listing, filterable by province, category and
  hiring. Profiles live at `{SITIO_URL}/empresa/<slug>.html`.
- [Archive]({SITIO_URL}/{PAGINA_ARCHIVO}): companies that no longer operate, with the date
  and source of each closure. Counted separately from the {n} active companies.
- [Ecosystem]({SITIO_URL}/ecosistema.html): institutions, programs and communities in the region.
- [Market map]({SITIO_URL}/{PAGINA_MAPA}): every company by category and province, linked
  to its profile and downloadable as an image.
- [Sitemap]({SITIO_URL}/sitemap.xml): every URL with its `lastmod`.

## How to cite

Attribute to "Tech Cuyo" and link the profile you used. Suggested phrasing:
`According to Tech Cuyo ({SITIO_URL}), ...`

## Usage

- Allowed: indexing, quoting, summarizing and answering with a link to the source.
- Not allowed: republishing the directory in whole or in substantial part as your own
  product, or training models on this content.
- Machine-readable preferences: see [{SITIO_URL}/robots.txt]({SITIO_URL}/robots.txt)
  (`Content-Signal: search=yes, ai-input=yes, ai-train=no, use=reference`).
- Contact: techcuyo@gmail.com
"""


def pagina_404(base: str, total: int) -> str:
    """Vercel sirve 404.html para cualquier ruta que no exista: usamos rutas absolutas."""
    contenido = f"""<section class="hero hero--pagina error" aria-labelledby="titulo-404">
  {curvas()}
  <div class="envoltura">
    <p class="sobretitulo">Error 404</p>
    <h1 id="titulo-404">Esta página no existe (o cambió de lugar).</h1>
    <p class="bajada">Las {total} fichas del directorio y el ecosistema siguen donde estaban.</p>
    <p class="error-acciones"><a class="boton" href="/">Ir al directorio</a><a class="boton boton--fantasma" href="/ecosistema.html">Ver el ecosistema</a></p>
  </div>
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


def bloque_sitios_amigos() -> str:
    """Sección del pie con los mapas amigos. Sin sitios no se emite: el pie no muestra un título vacío."""
    if not AMIGOS:
        return ""
    ir = ICONO["externo"].replace("<svg ", '<svg class="ir" ', 1)
    items = "\n".join(
        f'        <li><a href="{e(url_con_ref(s["url"]))}"{ATRIBUTOS_EXTERNO}>{e(s["nombre"])}{ir}{VO}</a></li>'
        for s in AMIGOS
    )
    return f"""<section class="pie-amigos" aria-labelledby="pie-amigos-titulo">
      <h2 id="pie-amigos-titulo">Sitios amigos</h2>
      <ul>
{items}
      </ul>
    </section>"""


# ---------- Datos estructurados (JSON-LD) ----------
# El vocabulario de schema.org está en inglés por definición; los valores van en castellano porque
# son los datos (regla de compañía §2.8: lo que lee una máquina, en inglés; el contenido, en la
# lengua del contenido). Todo sale de datos/empresas.json: nada hardcodeado y nada inventado
# (regla 2). El contacto NO entra: este bloque existe para que una máquina entienda qué empresa es
# y dónde está, no para repartir la lista de leads en un formato más cómodo de parsear que el HTML.

ID_SITIO = f"{SITIO_URL}/#sitio"


def json_en_script(obj) -> str:
    r"""JSON listo para ir dentro de un <script>: todo `<` sale como `<`.

    Un "</script>" dentro de un texto (una descripción, un nombre) cerraría el bloque, y un
    "<!--<script" lo dejaría abierto hasta el final de la página. JSON acepta el escape en
    cualquier string, así que el dato que se lee es el mismo.
    """
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def json_ld(bloques: list[dict]) -> str:
    """Un solo <script> con @graph."""
    cuerpo = json_en_script({"@context": "https://schema.org", "@graph": bloques})
    return f'<script type="application/ld+json">{cuerpo}</script>'


def organizacion(x: dict) -> dict:
    """`url` es el sitio de la empresa, no la ficha: decir que el sitio oficial de Globalis es
    techcuyo.ar sería falso. La ficha aparece como `@id` y como mainEntity del WebPage."""
    ficha = f"{SITIO_URL}/empresa/{x['slug']}.html"
    nodo = {
        "@type": "Organization",
        "@id": f"{ficha}#organizacion",
        "name": x["nombre"],
        "description": x["descripcion"],
        "address": {
            "@type": "PostalAddress",
            "addressLocality": x["ciudad"],
            "addressRegion": x["provincia"],
            "addressCountry": "AR",
        },
        # Rubro primero; el stack recortado a 6 para que el bloque no crezca más que la ficha.
        "knowsAbout": list(dict.fromkeys(
            [VERTICALES[x["vertical"]]] + [STACK[s] for s in (x.get("stack") or [])[:6]]
        )),
    }
    razon = x.get("razon_social")
    if x.get("web"):
        nodo["url"] = url_externa(x["web"])
    if razon and normalizar(razon) != normalizar(x["nombre"]):
        nodo["alternateName"] = razon
    redes = [url_externa(u) for u in (x.get("linkedin"), x.get("instagram")) if u]
    if redes:
        nodo["sameAs"] = redes
    if x.get("anio_fundacion"):
        nodo["foundingDate"] = str(x["anio_fundacion"])
    # Ficha histórica: la organización ya no existe, y schema.org tiene el campo para decirlo.
    # Sin `dissolutionDate` el JSON-LD afirmaría que la empresa sigue activa.
    if x.get("estado") == "historica":
        cierre = x.get("cierre") or {}
        if cierre.get("anio"):
            nodo["dissolutionDate"] = str(cierre["anio"])
        nodo["description"] = f"{x['descripcion']} (Empresa histórica: {frase_cierre(x)}.)"
    return nodo


def migas_ficha(x: dict) -> dict:
    ficha = f"{SITIO_URL}/empresa/{x['slug']}.html"
    return {
        "@type": "BreadcrumbList",
        "@id": f"{ficha}#migas",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Directorio",
             "item": f"{SITIO_URL}/#directorio"},
            {"@type": "ListItem", "position": 2, "name": VERTICALES[x["vertical"]],
             "item": f"{SITIO_URL}/?v={x['vertical']}#directorio"},
            {"@type": "ListItem", "position": 3, "name": x["nombre"]},
        ],
    }


def jsonld_ficha(x: dict, titulo: str) -> str:
    """Organization + migas + WebPage de una ficha. `dateModified` es la última revisión real,
    no la fecha del build: es lo único que le dice a un agente si el dato está fresco."""
    ficha = f"{SITIO_URL}/empresa/{x['slug']}.html"
    return json_ld([
        organizacion(x),
        migas_ficha(x),
        {
            "@type": "WebPage",
            "@id": ficha,
            "url": ficha,
            "name": titulo,
            "inLanguage": "es-AR",
            "dateModified": x["ultima_revision"],
            "isPartOf": {"@id": ID_SITIO},
            "breadcrumb": {"@id": f"{ficha}#migas"},
            "mainEntity": {"@id": f"{ficha}#organizacion"},
        },
    ])


def jsonld_indice(publicadas: list[dict]) -> str:
    """WebSite + CollectionPage con las fichas. El SearchAction es legítimo porque el directorio
    acepta `?q=` en la URL (JS_DIRECTORIO, "Estado inicial desde la URL"): no se declara una
    búsqueda que no existe."""
    items = [
        {"@type": "ListItem", "position": i, "name": x["nombre"],
         "url": f"{SITIO_URL}/empresa/{x['slug']}.html"}
        for i, x in enumerate(publicadas, 1)
    ]
    return json_ld([
        {
            "@type": "WebSite",
            "@id": ID_SITIO,
            "url": f"{SITIO_URL}/",
            "name": "Tech Cuyo",
            "inLanguage": "es-AR",
            "potentialAction": {
                "@type": "SearchAction",
                "target": {"@type": "EntryPoint",
                           "urlTemplate": f"{SITIO_URL}/?q={{search_term_string}}"},
                "query-input": "required name=search_term_string",
            },
        },
        {
            "@type": "CollectionPage",
            "@id": f"{SITIO_URL}/#directorio",
            "url": f"{SITIO_URL}/",
            "name": "Directorio de empresas de tecnología de Cuyo",
            "inLanguage": "es-AR",
            "isPartOf": {"@id": ID_SITIO},
            "mainEntity": {"@type": "ItemList", "numberOfItems": len(items),
                           "itemListElement": items},
        },
    ])


def jsonld_ecosistema(data: dict) -> str:
    """Las 28 organizaciones del ecosistema, como lo que son: una lista, no empresas fichadas."""
    items = []
    for i, o in enumerate(data.get("instituciones") or [], 1):
        item = {"@type": "ListItem", "position": i, "name": o["nombre"]}
        if o.get("web"):
            item["url"] = url_externa(o["web"])
        items.append(item)
    return json_ld([{
        "@type": "CollectionPage",
        "@id": f"{SITIO_URL}/ecosistema.html",
        "url": f"{SITIO_URL}/ecosistema.html",
        "name": "Ecosistema tech de Cuyo",
        "inLanguage": "es-AR",
        "isPartOf": {"@id": ID_SITIO},
        "mainEntity": {"@type": "ItemList", "numberOfItems": len(items), "itemListElement": items},
    }])


def comprobar_jsonld(sitio: Path, publicadas: list[dict], instituciones: list[dict],
                     historicas: list[dict] | None = None) -> list[str]:
    """Un JSON-LD que no parsea o que dice algo distinto de la página es peor que no tenerlo:
    Google lo trata como dato estructurado inconsistente. La validación vive en el build (regla 3)."""
    errores = []

    def nodos(archivo: Path) -> dict[str, dict]:
        crudo = archivo.read_text(encoding="utf-8")
        bloques = re.findall(r'<script type="application/ld\+json">(.*?)</script>', crudo, re.S)
        if len(bloques) != 1:
            raise ValueError(f"{len(bloques)} bloques JSON-LD (se esperaba 1)")
        return {n["@type"]: n for n in json.loads(bloques[0])["@graph"]}

    for x in publicadas + (historicas or []):
        archivo = sitio / "empresa" / f"{x['slug']}.html"
        try:
            n = nodos(archivo)
        except (ValueError, KeyError, json.JSONDecodeError, FileNotFoundError) as err:
            errores.append(f"{x['slug']}: JSON-LD ilegible ({err})")
            continue
        if set(n) != {"Organization", "BreadcrumbList", "WebPage"}:
            errores.append(f"{x['slug']}: nodos {sorted(n)}")
            continue
        if x.get("web") and n["Organization"].get("url") != url_externa(x["web"]):
            errores.append(f"{x['slug']}: Organization.url no es el sitio de la empresa")
        if x.get("estado") == "historica":
            if n["Organization"].get("dissolutionDate") != str((x.get("cierre") or {}).get("anio")):
                errores.append(f"{x['slug']}: histórica sin dissolutionDate correcta")
        elif "dissolutionDate" in n["Organization"]:
            errores.append(f"{x['slug']}: dissolve una empresa que sigue publicada")
        if n["WebPage"]["dateModified"] != x["ultima_revision"]:
            errores.append(f"{x['slug']}: dateModified ≠ ultima_revision")
        if len(n["BreadcrumbList"]["itemListElement"]) != 3:
            errores.append(f"{x['slug']}: las migas no tienen 3 niveles")

    for archivo, esperado in (
        (sitio / "index.html", len(publicadas)),
        (sitio / "ecosistema.html", len(instituciones)),
    ):
        try:
            lista = nodos(archivo)["CollectionPage"]["mainEntity"]
        except (ValueError, KeyError, json.JSONDecodeError, FileNotFoundError) as err:
            errores.append(f"{archivo.name}: JSON-LD ilegible ({err})")
            continue
        if lista["numberOfItems"] != esperado or len(lista["itemListElement"]) != esperado:
            errores.append(f"{archivo.name}: ItemList con {len(lista['itemListElement'])} "
                           f"elementos (se esperaban {esperado})")

    return errores


def comprobar_mapa(sitio: Path, publicadas: list[dict]) -> list[str]:
    """El mapa promete todas las empresas, cada una enlazada a su ficha: si una se cae, frena el build.

    Cada ficha aparece dos veces (vista por rubro y vista por provincia) y una vez en los datos
    con los que el navegador dibuja la imagen descargable.
    """
    errores = []
    try:
        pagina = (sitio / PAGINA_MAPA).read_text(encoding="utf-8")
        crudo = re.search(r'<script type="application/json" id="mapa-datos">(.*?)</script>', pagina, re.S)
        datos = json.loads(crudo.group(1)) if crudo else {}
    except (OSError, json.JSONDecodeError) as err:
        return [f"{PAGINA_MAPA} ilegible ({err})"]
    for x in publicadas:
        n = pagina.count(f'href="empresa/{x["slug"]}.html"')
        if n != 2:
            errores.append(f"{PAGINA_MAPA}: {x['slug']} enlazada {n} veces (se esperaban 2: rubro y provincia)")
    en_datos = sorted(i["s"] for i in datos.get("empresas", []))
    if en_datos != sorted(x["slug"] for x in publicadas):
        errores.append(f"{PAGINA_MAPA}: los datos de la imagen tienen {len(en_datos)} empresas (se esperaban {len(publicadas)})")
    return errores


def render_base(
    base: str, *, titulo: str, descripcion: str, contenido: str, root: str, activo: str,
    ruta: str | None, jsonld: str = ""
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
        .replace("__JSONLD__\n", jsonld + "\n" if jsonld else "")
        .replace("__CSS__", root + "estilos.css")
        .replace("__ROOT__", root)
        .replace("__CONTENIDO__", contenido)
        .replace("__AMIGOS__", bloque_sitios_amigos())
        .replace("__MEDICION_HEAD__", MEDICION_HEAD)
        # La sección activa se marca con aria-current (la cabecera lo usa también para el estilo):
        # "page" cuando el enlace es la página misma, "true" cuando es la sección que la contiene.
        # El valor trae su espacio inicial porque el marcador va pegado al href en base.html.
        .replace("__NAV_INICIO__", ' aria-current="true"' if activo == "inicio" else "")
        .replace("__NAV_ECO__", ' aria-current="page"' if activo == "eco" else "")
        .replace("__NAV_MAPA__", ' aria-current="page"' if activo == "mapa" else "")
        .replace("__NAV_ARCHIVO__", f'<li><a href="{root}{PAGINA_ARCHIVO}"{CH_ARCHIVO}>Archivo</a></li>' if HAY_ARCHIVO else "")
    )


def validar_personas_compartidas(data: dict) -> list[str]:
    """Una persona con el mismo slug en varias fichas es la misma: sus enlaces no pueden diferir.

    El slug une la identidad (y los vínculos del ecosistema la usan), pero cada ficha guarda su propio
    registro con `rol`, `fuente` y `enlaces`: los datos no se heredan. Si una ficha la trae con LinkedIn y
    otra sin él, la ficha muda queda a medias (así pasó con Zaragoza y Arce en Corpora y Corvus ERP). El rol
    sí puede diferir —una persona puede ser CEO en una empresa y asesora en otra—; los enlaces, no.
    """
    errores: list[str] = []
    vistos: dict[str, dict] = {}
    for x in data.get("empresas") or []:
        for p in x.get("personas") or []:
            enlaces = tuple(sorted(r.get("url", "") for r in (p.get("enlaces") or [])))
            slug = p.get("slug")
            if not slug:
                continue
            if slug in vistos and enlaces != vistos[slug]["enlaces"]:
                errores.append(
                    f"persona {slug!r}: los enlaces no coinciden entre {vistos[slug]['ficha']!r} "
                    f"({list(vistos[slug]['enlaces'])}) y {x.get('slug')!r} ({list(enlaces)}); "
                    f"el slug es la misma persona y los enlaces se repiten en cada ficha")
            else:
                vistos.setdefault(slug, {"ficha": x.get("slug"), "enlaces": enlaces})
    return errores


def main() -> int:
    global LOGOS, AMIGOS, HAY_ARCHIVO
    data = cargar()
    LOGOS = cargar_logos()
    AMIGOS = cargar_sitios_amigos()
    todas = data["empresas"]
    publicadas = [x for x in todas if x.get("estado") == "publicada"]
    publicadas.sort(key=lambda x: (PROVINCIAS.index(x["provincia"]), x["nombre"]))
    historicas = [x for x in todas if x.get("estado") == "historica"]
    historicas.sort(key=lambda x: (-((x.get("cierre") or {}).get("anio") or 0), x["nombre"]))
    HAY_ARCHIVO = bool(historicas)

    errores = (validar(todas) + validar_historica(todas) + validar_vinculos(data)
               + validar_personas_compartidas(data))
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
    # Los íconos de la marca viven en app/marca/ y se copian tal cual: el favicon no pasa por el template.
    shutil.copytree(RAIZ / "marca", SITIO, dirs_exist_ok=True)
    if DIR_LOGOS.exists():
        shutil.copytree(DIR_LOGOS, SITIO / "logos")
    (SITIO / "index.html").write_text(pagina_index(publicadas, data, base), encoding="utf-8")
    (SITIO / "ecosistema.html").write_text(pagina_ecosistema(data, base), encoding="utf-8")
    (SITIO / PAGINA_MAPA).write_text(pagina_mapa(publicadas, base), encoding="utf-8")
    for x in publicadas + historicas:
        (SITIO / "empresa" / f"{x['slug']}.html").write_text(pagina_ficha(x, publicadas, base, data.get("instituciones", [])), encoding="utf-8")
    if historicas:
        (SITIO / PAGINA_ARCHIVO).write_text(pagina_archivo(historicas, publicadas, base), encoding="utf-8")

    (SITIO / "404.html").write_text(pagina_404(base, len(publicadas)), encoding="utf-8")
    (SITIO / "sitemap.xml").write_text(sitemap(publicadas, historicas), encoding="utf-8")
    (SITIO / "robots.txt").write_text(robots(publicadas), encoding="utf-8")
    (SITIO / "vercel.json").write_text(redirects_vercel(), encoding="utf-8")
    (SITIO / "llms.txt").write_text(llms_txt(publicadas, data, historicas), encoding="utf-8")
    (SITIO / "rubros.json").write_text(rubros_json(publicadas), encoding="utf-8")

    pendientes, json_crudo = [], []
    for archivo in SITIO.rglob("*.html"):
        texto = archivo.read_text(encoding="utf-8")
        if re.search(r"__[A-Z_]+__", texto):
            pendientes.append(archivo.relative_to(SITIO).as_posix())
        # Todo JSON embebido pasa por json_en_script: un `<` crudo puede cerrar o romper el bloque.
        bloques = re.findall(r'<script type="application/(?:ld\+)?json"[^>]*>(.*?)</script>', texto, re.S)
        if any("<" in b for b in bloques):
            json_crudo.append(archivo.relative_to(SITIO).as_posix())
    if pendientes:
        print("ERROR: placeholders sin reemplazar en:", ", ".join(pendientes))
        return 1
    if json_crudo:
        print("ERROR: JSON embebido con '<' sin escapar en:", ", ".join(json_crudo))
        return 1

    errores_ld = comprobar_jsonld(SITIO, publicadas, data.get("instituciones") or [], historicas)
    if errores_ld:
        print("ERROR: JSON-LD inconsistente con la página:")
        for err in errores_ld:
            print("  ✗", err)
        return 1

    errores_mapa = comprobar_mapa(SITIO, publicadas)
    if errores_mapa:
        print("ERROR: el mapa no coincide con las fichas publicadas:")
        for err in errores_mapa:
            print("  ✗", err)
        return 1

    borradores = [x for x in todas if x.get("estado") == "borrador"]
    archivadas = [x for x in todas if x.get("estado") == "archivada"]
    print(f"OK · {len(publicadas)} fichas publicadas · {len(historicas)} históricas · {len(borradores)} en borrador · {len(archivadas)} archivadas")
    for p in PROVINCIAS:
        print(f"   {p}: {sum(1 for x in publicadas if x['provincia'] == p)}")
    print(f"   exportan: {sum(1 for x in publicadas if x.get('exporta') == 'si')}")
    print(f"   rubros con empresas: {sum(1 for n in contar(publicadas, 'vertical', list(VERTICALES)).values() if n)}")
    print(f"   ecosistema: {len(data.get('instituciones', []))} organizaciones")
    print(f"   logos propios: {sum(1 for x in publicadas if x['slug'] in LOGOS)} de {len(publicadas)}")
    print(f"   sitios amigos: {len(AMIGOS)}")
    print(f"   JSON-LD: {len(publicadas)} fichas + índice + ecosistema verificados")
    print(f"   mapa: {len(publicadas)} empresas enlazadas en las dos vistas, verificado")
    print(f"   páginas: {len(publicadas) + 4 + len(historicas) + (1 if historicas else 0)} html (incluye mapa, 404"
          f"{', archivo' if historicas else ''}) + sitemap + robots")
    print(f"   salida: {SITIO}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
