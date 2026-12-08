# Tech Cuyo

Directorio de empresas de tecnología de **Mendoza, San Juan y San Luis**.

Sitio en producción: **https://techcuyo.ar**

## Qué hace

Quien busca "empresas de software en Mendoza" hoy sólo encuentra listas viejas o notas de
prensa. Tech Cuyo es un padrón: **153 empresas** con ficha propia, buscador y filtros por
provincia, rubro (22), tipo de oferta y perfil exportador.

Cada ficha es una página compartible (`empresa/<slug>.html`) con qué hace la empresa, stack,
contacto, empresas similares y **fuentes**: cada dato declara si está verificado, declarado
por la empresa o inferido de su sitio, y **un dato sin fuente no se publica**.

Incluye además un **ecosistema** con las **30 organizaciones** que sostienen el sector
—universidades, cámaras, parques, eventos, plataformas internacionales y **10 medios
regionales**— para que la foto no sea sólo de empresas.

El **mapa de mercado** (`mapa.html`) muestra todas las empresas en una vista, por rubro o por
provincia, cada logo enlazado a su ficha. Se descarga como imagen (PNG en alta o SVG), en el
modo claro u oscuro que se esté viendo, con la fecha de corte impresa: se regenera con cada build.

Es un **sitio estático pre-renderizado**: sin backend, sin base de datos y sin JS de render.
Se descubre por Google, se comparte por link y renderiza igual sin red. La única dependencia
remota es la etiqueta de Google Analytics (gtag.js), que sólo agrega medición.

## Cómo está dividido

| Carpeta / archivo | Qué es |
|---|---|
| `datos/empresas.json` | **Fuente de verdad única.** Empresas e instituciones, con estado (`publicada`, `borrador`, `archivada`) y confianza por dato |
| `datos/logos.json` | Manifiesto de logos: archivo, fondo medido (claro/oscuro) y origen |
| `datos/sitios-amigos.json` | Mapas amigos del pie: directorios regionales hermanos, curados a mano |
| `plantillas/` | Layout compartido y plantillas de página |
| `estilos.css` | Sistema visual: tokens (`--dc-*`), claro y oscuro por `prefers-color-scheme` |
| `build.py` | Generador estático (Python, stdlib). Valida los datos y escribe `site/` |
| `logos/` | Logos servidos localmente, sin hotlink |
| `herramientas/` | Pipeline de logos. Fuera del deploy: necesita Pillow y un Chromium |
| `site/` | **Salida publicada.** Se commitea: es exactamente lo que se sirve |

La UI no se edita a mano en `site/` — el build lo pisa. Los cambios van en `datos/`,
`plantillas/` o `estilos.css`, y después se regenera.

## Correr

```bash
python3 build.py                    # regenera site/ completo; falla si rompés una regla editorial
python3 -m http.server -d site 8000 # revisar en el navegador
```

Sin dependencias, sin `node_modules`, sin build step en el hosting: `site/` ya está generado
y commiteado.

## Publicar

El proyecto de Vercel apunta a la carpeta `site` y está conectado a `main`: **todo push a
`main` publica en producción**, sin staging ni build. Por eso `main` sólo recibe artefactos
verificados; lo que está a medias va en una branch.

## Contribuir

Se aceptan correcciones de datos, empresas nuevas y mejoras de UI. Dos condiciones: **fuente
citable** para cualquier dato y `build.py` corriendo sin errores antes del PR. Si sos una de
las empresas del directorio y querés corregir o retirar tu ficha, escribí a
`techcuyo@gmail.com`.

## Alcance

MVP en producción. Quedan afuera, a propósito: backend, cuentas de usuario, formulario de
alta y autodeploy desde otras herramientas.
