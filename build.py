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


ANCHO_MAX_LOGO = 6.0  # relación de aspecto a partir de la cual la tarjeta no lo puede mostrar


def marca(x: dict, root: str, tam: str = "sm") -> str:
    """Logo propio si lo hay; si no, el monograma de siempre.

    En la tarjeta el logo entra en 88x42: un wordmark de más de 6:1 quedaría de 6 px
    de alto, ilegible. Ahí gana el monograma; la ficha (caja de 260 px) sí lo muestra.
    """
    lg = LOGOS.get(x["slug"])
    if lg and tam != "lg" and lg["h"] and lg["w"] / lg["h"] > ANCHO_MAX_LOGO:
        lg = None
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


def texto_busqueda(x: dict) -> str:
    return normalizar(" ".join([
        x["nombre"],
        x["descripcion"],
        x["ciudad"],
        x["provincia"],
        VERTICALES[x["vertical"]],
        x.get("razon_social", ""),
    ] + list(x.get("stack") or [])))


def card(x: dict, root: str) -> str:
    exporta = '<span class="tag tag-exp">Exporta</span>' if x.get("exporta") == "si" else ""
    dominio = x.get("web") or x.get("linkedin", "")
    return f"""      <a class="emp-card" href="{root}empresa/{e(x['slug'])}.html"
         data-prov="{PROV_SLUG[x['provincia']]}" data-vert="{e(x['vertical'])}" data-buscar="{e(texto_busqueda(x))}">
        <div class="emp-top">
          {marca(x, root)}
          <div class="emp-title">
            <h3>{e(x['nombre'])}</h3>
          </div>
        </div>
        <div class="emp-lugar"><span class="emp-vert">{e(VERTICALES[x['vertical']])}</span> · {e(x['ciudad'])} · {e(x['provincia'])}</div>
        <p>{e(x['descripcion'])}</p>
        <div class="emp-foot">
          <span class="emp-dom">{e(dominio)}</span>
          <span class="emp-foot-right">
            {exporta}
            <span class="emp-more">Ver ficha →</span>
          </span>
        </div>
      </a>"""


def chips_provincia(cuenta: dict[str, int], total: int) -> str:
    out = [f'<button class="chip" type="button" aria-pressed="true" data-f="prov" data-v="todas">Todas <span class="n">{total}</span></button>']
    for p in PROVINCIAS:
        n = cuenta.get(p, 0)
        if not n:
            continue
        out.append(
            f'<button class="chip" type="button" aria-pressed="false" data-f="prov" data-v="{PROV_SLUG[p]}">'
            f'{e(p)} <span class="n">{n}</span></button>'
        )
    return "\n            ".join(out)


def chips_vertical(cuenta: dict[str, int], total: int) -> str:
    out = [f'<button class="chip" type="button" aria-pressed="true" data-f="vert" data-v="todas">Todas <span class="n">{total}</span></button>']
    for k, etiqueta in VERTICALES.items():
        n = cuenta.get(k, 0)
        if not n:
            continue
        out.append(
            f'<button class="chip" type="button" aria-pressed="false" data-f="vert" data-v="{k}">'
            f'{e(etiqueta)} <span class="n">{n}</span></button>'
        )
    return "\n            ".join(out)


JS_FILTRO = r"""
<script>
(function () {
  var estado = { prov: 'todas', vert: 'todas' };
  var q = '';
  var qTexto = '';
  var cards = Array.prototype.slice.call(document.querySelectorAll('.emp-card'));
  var chips = Array.prototype.slice.call(document.querySelectorAll('.chip'));
  var conteo = document.getElementById('conteo');
  var vacio = document.getElementById('vacio');
  var directorio = document.getElementById('directorio');
  var inputs = [
    document.getElementById('buscar')
  ].filter(Boolean);

  function normalizar(s) {
    return (s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  }

  function actualizarChips(campo) {
    chips.forEach(function (c) {
      if (c.dataset.f === campo) {
        c.setAttribute('aria-pressed', String(c.dataset.v === estado[campo]));
      }
    });
  }

  function aplicar() {
    var visibles = 0;
    cards.forEach(function (c) {
      var okFiltro = (estado.prov === 'todas' || c.dataset.prov === estado.prov)
                  && (estado.vert === 'todas' || c.dataset.vert === estado.vert);
      var okTexto = !q || c.dataset.buscar.indexOf(q) !== -1;
      var ok = okFiltro && okTexto;
      c.style.display = ok ? '' : 'none';
      if (ok) visibles++;
    });

    if (conteo) {
      conteo.innerHTML = visibles === cards.length
        ? '<b>' + visibles + '</b> empresas'
        : '<b>' + visibles + '</b> de ' + cards.length + ' empresas';
    }
    if (vacio) {
      vacio.style.display = visibles ? 'none' : 'block';
      vacio.textContent = qTexto.trim()
        ? 'Ninguna empresa coincide con «' + qTexto.trim() + '».'
        : 'No hay empresas con esa combinación de filtros.';
    }

    var params = [];
    if (estado.prov !== 'todas') params.push('p=' + estado.prov);
    if (estado.vert !== 'todas') params.push('v=' + estado.vert);
    if (qTexto.trim()) params.push('q=' + encodeURIComponent(qTexto.trim()));
    var url = (params.length ? '?' + params.join('&') : location.pathname) + location.hash;
    try {
      history.replaceState(null, '', url);
    } catch (err) {
      /* file:// y algunos previews no permiten tocar el historial. */
    }
  }

  chips.forEach(function (c) {
    c.addEventListener('click', function () {
      var f = c.dataset.f;
      var v = c.dataset.v;
      if (v !== 'todas' && estado[f] === v) v = 'todas';
      estado[f] = v;
      actualizarChips(f);
      aplicar();
    });
  });

  inputs.forEach(function (input) {
    input.addEventListener('input', function () {
      qTexto = input.value;
      q = normalizar(qTexto.trim());
      inputs.forEach(function (other) {
        if (other !== input && other.value !== input.value) other.value = input.value;
      });
      aplicar();
    });
    input.addEventListener('keydown', function (ev) {
      if (ev.key === 'Enter') {
        ev.preventDefault();
        if (directorio) directorio.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });
  });

  var p = new URLSearchParams(location.search);
  var provParam = p.get('p');
  if (provParam) {
    var chipProv = chips.filter(function (c) { return c.dataset.f === 'prov' && c.dataset.v === provParam; })[0];
    if (chipProv) { estado.prov = provParam; actualizarChips('prov'); }
  }
  var vertParam = p.get('v');
  if (vertParam) {
    var chipVert = chips.filter(function (c) { return c.dataset.f === 'vert' && c.dataset.v === vertParam; })[0];
    if (chipVert) { estado.vert = vertParam; actualizarChips('vert'); }
  }
  var qParam = p.get('q');
  if (qParam) {
    qTexto = qParam;
    q = normalizar(qParam.trim());
    inputs.forEach(function (i) { i.value = qParam; });
  }

  aplicar();

  if ((provParam || vertParam || qParam) && !location.hash && directorio) {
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
    exportan = sum(1 for x in empresas if x.get("exporta") == "si")
    provincias_cubiertas = sum(1 for p in PROVINCIAS if c_prov.get(p))
    rubros_cubiertos = sum(1 for n in c_vert.values() if n)
    instituciones = len(data.get("instituciones", []))
    tecnologias = len({
        s.strip().lower()
        for x in empresas
        for s in (x.get("stack") or [])
        if s and s.strip()
    })

    tarjetas = "\n".join(card(x, "") for x in empresas)
    contenido = f"""<section class="hero hero-centrado">
  <div class="hero-copy">
    <p class="eyebrow">Directorio verificado · Mendoza · San Juan · San Luis</p>
    <h1>La tecnología de Cuyo, empresa por empresa.</h1>
    <p class="hero-lede">Empresas de tecnología con ficha comparable: qué hacen, con qué stack trabajan, a quién le venden y cómo contactarlas.</p>
    <div class="hero-cta">
      <a class="btn-hero" href="#directorio">Explorá el directorio</a>
    </div>
  </div>
</section>

<section class="stats" aria-label="El directorio en números">
  <div class="stat"><strong>{total}</strong><span>empresas</span></div>
  <div class="stat"><strong>{exportan}</strong><span>exportadoras</span></div>
  <div class="stat"><strong>{tecnologias}</strong><span>tecnologías</span></div>
  <div class="stat"><strong>{rubros_cubiertos}</strong><span>rubros</span></div>
  <div class="stat"><strong>{instituciones}</strong><span>instituciones</span></div>
  <div class="stat"><strong>{provincias_cubiertas}</strong><span>provincias</span></div>
</section>

<section class="section">
  <div class="section-head centrado">
    <p class="eyebrow">Por qué este sitio</p>
    <h2>Un listado de socios no alcanza para ver el ecosistema.</h2>
    <p>Mendoza tiene su polo. San Juan tiene su consorcio. San Luis tiene su parque. Necesitábamos un mapa mejor para conocernos, conectar y hacer negocios.</p>
  </div>
  <div class="why-grid">
    <article class="why-card">
      <span class="why-num">01</span>
      <h3>Fichas comparables</h3>
      <p>Cada ficha responde lo mismo: rubro, tipo de oferta, stack, mercados y contacto. Se pueden comparar sin abrir veinte sitios distintos.</p>
    </article>
    <article class="why-card">
      <span class="why-num">02</span>
      <h3>Datos chequeables</h3>
      <p>Contrastamos contra el sitio de la empresa. Cada ficha dice cuándo fue la última revisión y si la descripción fue inferida.</p>
    </article>
    <article class="why-card">
      <span class="why-num">03</span>
      <h3>El filtro vive en la URL</h3>
      <p>Provincia, rubro y búsqueda por nombre, ciudad o stack. El filtro queda en la URL, así se comparte un enlace concreto.</p>
    </article>
  </div>
</section>

<section class="section directory" id="directorio">
  <div class="section-head centrado">
    <!-- <p class="eyebrow">El directorio</p> -->
    <h2>Directorio</h2>
    <p>Buscá por nombre, rubro, ciudad, stack; o podés filtrar por provincia o rubro.</p>
  </div>
  <div class="search" role="search">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="m20 20-3.5-3.5"></path></svg>
    <input id="buscar" type="search" placeholder="Buscar en las {total} fichas" aria-label="Buscar empresas en el directorio" autocomplete="off" spellcheck="false">
  </div>
  <div class="filter-groups" aria-label="Filtros del directorio">
    <div class="filter-group">
      <span class="filter-label" id="filtro-provincia">Provincia</span>
      <div class="chips" role="group" aria-labelledby="filtro-provincia">
            {chips_provincia(c_prov, total)}
      </div>
    </div>
    <div class="filter-group">
      <span class="filter-label" id="filtro-rubro">Rubro</span>
      <div class="chips" role="group" aria-labelledby="filtro-rubro">
            {chips_vertical(c_vert, total)}
      </div>
    </div>
  </div>
  <div class="results-bar">
    <p id="conteo" aria-live="polite"><b>{total}</b> empresas</p>
    <span class="results-hint">El filtro queda guardado en la URL para compartirlo =)</span>
  </div>
  <div class="emp-grid" id="grilla">
{tarjetas}
  </div>
  <p class="empty" id="vacio">No hay empresas con esa combinación de filtros.</p>
</section>

<section class="section cta" id="sumar">
  <div class="cta-box centrado">
    <p class="eyebrow">Sumá tu empresa</p>
    <h2>¿Tu empresa está en el mapa?</h2>
    <p>Si tu empresa es de Cuyo y trabaja en tecnología, tiene que estar acá. No hay alta automática y no se cobra por figurar: la revisamos a mano contra tu sitio, con fuente y fecha.</p>
    <p class="cta-mail"><a href="mailto:techcuyo@gmail.com?subject=Alta%20o%20correcci%C3%B3n%20de%20ficha">techcuyo@gmail.com</a></p>
    <p class="cta-note"><strong>Qué mandar:</strong> nombre, sitio, ciudad, rubro, tipo de oferta y una descripción de hasta 140 caracteres. La fecha de revisión queda visible en la ficha.</p>
    <p class="cta-note">Los logos son propiedad de cada empresa: se muestran para identificarla y se retiran a pedido.</p>
  </div>
</section>
{JS_FILTRO}"""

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
