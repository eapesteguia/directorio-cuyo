# AGENTS.md — Directorio Tech Cuyo

Nivel producto. Hereda las reglas de compañía de `HermesObsidian/Negocio/AGENTS.md`;
en conflicto, este archivo manda.

## Qué es esto

Directorio de empresas de tecnología del Cuyo (Mendoza, San Juan, San Luis). El producto
vendible a futuro es la **ficha comparable y chequeable**, no el listado: quien busca
"empresas de software en Mendoza" hoy no encuentra un padrón actualizado.

Sitio estático generado por `build.py`. Sin backend, sin base de datos, sin JS de render.

## Reglas que no se rompen

1. **`datos/empresas.json` es la única fuente de verdad.** La UI se edita en `plantillas/`
   y `estilos.css`, nunca a mano en `site/` — el build lo pisa.
2. **Nunca inventar un dato.** Ni descripción, ni web, ni email, ni métrica. Si no hay
   fuente, la ficha queda en borrador (`estado`) y no se publica. El campo `confianza`
   por ficha es obligatorio.
3. **La validación vive en el build, no en un checklist.** Descripción >140 caracteres,
   vertical fuera de taxonomía, slug duplicado o ficha publicada sin web **rompen el
   build**. Si agregás una regla editorial, se escribe en `build.py`.
4. **Cero recursos externos.** Nada de CDN, fuentes ni imágenes remotas: el sitio tiene
   que renderizar igual sin red. `estilos.css` viaja con el repo.
5. **URLs limpias y compartibles.** Una ficha = una página propia (`empresa/<slug>.html`),
   el estado de los filtros va en la query (`?p=mendoza&v=software`).
6. **`site/` se commitea.** Es el artefacto servido; Vercel no tiene build step. Después
   de tocar datos o plantillas: `python3 build.py` y commitear `site/` junto al cambio.
7. **No deployar.** El deploy es del fundador (regla de compañía §2.1).

## Cómo verificar un cambio

```bash
python3 build.py                       # falla si rompiste una regla editorial
python3 -m http.server -d site 8000    # revisar a ojo
```

Chequear en el HTML generado, no en el fuente: 30 cards sin campos vacíos, 0 links
internos rotos, 0 placeholders sin reemplazar, sin scroll horizontal a 1280 px.

## Contenido

30 fichas publicables de 173 registros relevados. Los 143 restantes: ~107 sin sitio ni
LinkedIn detectables (requieren contacto), 11 instituciones, 3 fuera de rubro, 2 dominios
homónimos en otro país, 1 dominio de otra división, 3 sin metadatos clasificables.

Una ficha nueva entra con fuente verificada; el número sube por trabajo de campo, no por
relajar el criterio.

## Fuera de alcance

Backend, cuentas de usuario, autodeploy. Si un cambio necesita servidor, se escala antes
de escribirlo.
