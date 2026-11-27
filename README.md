# Directorio Tech Cuyo — MVP

Directorio de empresas de tecnología de Mendoza, San Juan y San Luis. Sitio estático
pre-renderizado: se descubre por Google, no depende de JS ni de un backend.

**Estado:** funcionando y verificado. No deployado.

---

## Estructura

```
datos/empresas.json      30 fichas publicadas + 7 en borrador + 13 instituciones
plantillas/base.html     layout compartido (header, nav, footer)
estilos.css              tokens --dc-*, sin dependencias externas
build.py                 generador estático (Python, stdlib)
site/                    SALIDA — 32 páginas (se commitea: es lo que se sirve)
  index.html             landing del directorio + listado con filtros
  ecosistema.html        cámaras, parques, universidades
  empresa/<slug>.html    30 fichas individuales
  estilos.css
```

## Correr

```bash
python3 build.py      # regenera site/ completo
```

Sin `node_modules`, sin build step, sin CDN. Solo stdlib de Python.

## Publicar

Al deployar, **Root Directory = `site`**, framework "Other". No requiere build en
Vercel: el HTML ya está generado y commiteado. El deploy es decisión del fundador:
el código se deja listo y verificado, no se publica.

## Reglas del proyecto

`datos/empresas.json` es la única fuente de verdad y el build falla si se rompe una regla
editorial (descripción >140 caracteres, vertical fuera de taxonomía, slug duplicado, ficha
publicada sin web). El detalle para agentes está en `AGENTS.md`; para humanos alcanza con:
nada inventado, siempre `python3 build.py` antes de commitear.

## Pendientes antes de publicar

1. Dominio y nombre (no decidido; `cuyotech.com` ya es una empresa real de San Luis).
2. ~40 fichas más por contacto directo — el trabajo real, no el código.
3. Formulario de alta/reclamo: hoy el CTA declara "canal pendiente".
4. Página de metodología (qué significa "verificado", cómo se corrige una ficha).

## Documentación

Los docs de producto (relevamiento, ficha, scoping, MVP, landing) y la estrategia de la
compañía viven en el vault `HermesObsidian/DirectorioCuyo/` y `HermesObsidian/Negocio/`.
Este repo es sólo el artefacto deployable.
