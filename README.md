# Directorio Tech Cuyo — MVP

Directorio de empresas de tecnología de Mendoza, San Juan y San Luis. Sitio estático
pre-renderizado: se descubre por Google, no depende de JS ni de un backend.

**Estado:** funcionando y verificado, listo para deployar. No deployado.

---

## Estructura

```
datos/empresas.json      31 fichas publicadas + 5 en borrador + 1 archivada + 13 instituciones
datos/logos.json         manifiesto de logos (archivo, fondo claro/oscuro, fuente)
logos/                   31 logos, servidos localmente (sin hotlink)
plantillas/base.html     layout compartido (header, nav, footer)
estilos.css              tokens --dc-*, sin dependencias externas
build.py                 generador estático (Python, stdlib)
herramientas/            pipeline de logos (necesita Pillow + Playwright, no corre en el deploy)
site/                    SALIDA — 34 páginas + sitemap + robots (se commitea: es lo que se sirve)
  index.html             landing del directorio + listado con filtros
  ecosistema.html        cámaras, parques, universidades
  empresa/<slug>.html    31 fichas individuales
  404.html               se sirve para cualquier ruta inexistente
  estilos.css  logos/  sitemap.xml  robots.txt
```

## Correr

```bash
python3 build.py      # regenera site/ completo (stdlib, sin build step)
```

Sin `node_modules`, sin CDN, sin recursos remotos: el sitio renderiza igual sin red.

Para refrescar los logos (opcional, fuera del deploy):

```bash
python3 herramientas/logos.py              # baja y puntúa el logo de cada empresa
python3 herramientas/verificar_logos.py    # mide el site/ generado
```

## Publicar

**Root Directory = `site`**, framework "Other". No hace falta build step: el HTML ya
está generado y commiteado.

⚠️ **El proyecto está conectado a `main`: todo push a `main` publica en producción.** No
hay staging. `main` sólo recibe artefactos verificados; cualquier cosa a medias va en
branch hasta que `python3 build.py` y la verificación pasen.

- El dominio previsto es `techcuyo.ar` (ADR-016) y `build.py` lo usa en `SITIO_URL`
  para el `sitemap.xml` y el `robots.txt`. Si el dominio cambia, se cambia ahí y se
  vuelve a correr el build.
- Después de tocar datos o plantillas: `python3 build.py` y commitear `site/` junto
  al cambio.
- El deploy es decisión del fundador: el código se deja listo y verificado, no se
  publica.

Checklist de salida en `HermesObsidian/DirectorioCuyo/07_deploy.md`.

## Reglas del proyecto

`datos/empresas.json` es la única fuente de verdad y el build falla si se rompe una regla
editorial (descripción >140 caracteres, vertical fuera de taxonomía, slug duplicado, ficha
publicada sin web). Los logos se usan de forma nominativa (identifican a la empresa
fichada), se guardan localmente y se retiran a pedido por mail.

El detalle para agentes está en `AGENTS.md`; para humanos alcanza con: nada inventado,
siempre `python3 build.py` antes de commitear.

## Pendientes antes de publicar

1. Comprar `techcuyo.ar` y apuntarlo al proyecto de Vercel.
2. ~40 fichas más por contacto directo — el trabajo real, no el código.
3. Formulario de alta/reclamo (hoy el canal es `techcuyo@gmail.com`).
4. Página de metodología (qué significa "verificado", cómo se corrige una ficha).

## Documentación

Los docs de producto (relevamiento, ficha, scoping, MVP, landing, logos, deploy) y la
estrategia de la compañía viven en el vault `HermesObsidian/DirectorioCuyo/` y
`HermesObsidian/Negocio/`. Este repo es sólo el artefacto deployable.
