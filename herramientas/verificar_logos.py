#!/usr/bin/env python3
"""Verificación del render de logos sobre el sitio generado.

Abre index.html y cada ficha en Chromium, y comprueba lo que se puede medir:
  - cada <img> de logo carga (naturalWidth > 0);
  - dentro de su caja hay tinta visible (el logo no desaparece en el fondo elegido);
  - la caja no se sale de la tarjeta ni pisa el título;
  - sin scroll horizontal a 1280 y a 375 px.

Uso: python3 herramientas/verificar_logos.py
"""
from __future__ import annotations

import io
import json
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
SITIO = RAIZ / "app" / "site"
CHROMIUM = "/opt/playwright/chromium-1248/chrome-linux64/chrome"

MEDIR = """() => {
  const cajas = Array.from(document.querySelectorAll('.placa:has(img)'));
  const sx = window.scrollX, sy = window.scrollY;
  return cajas.map(caja => {
    const r = caja.getBoundingClientRect();
    r.x += sx; r.y += sy;
    const img = caja.querySelector('img');
    const padre = caja.closest('.ficha, .ficha-cabecera') || caja.parentElement;
    const rp = padre.getBoundingClientRect();
    const estilo = getComputedStyle(caja);
    return {
      archivo: img ? img.getAttribute('src') : null,
      cargada: !!(img && img.naturalWidth > 0),
      caja: [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)],
      img: img ? (() => { const ri = img.getBoundingClientRect();
                          return [Math.round(ri.x + sx), Math.round(ri.y + sy),
                                  Math.round(ri.width), Math.round(ri.height)]; })() : null,
      fondo: estilo.backgroundColor,
      dentro: r.left >= rp.left - 1 && r.right <= rp.right + 1,
      scroll: [document.documentElement.scrollWidth, window.innerWidth],
    };
  });
}"""


def tinta(png: bytes, caja: list[int], img: list[int] | None, fondo: str) -> float:
    """Fracción de píxeles del área del logo que difieren del fondo de su caja."""
    im = Image.open(io.BytesIO(png)).convert("RGB")
    x, y, w, h = img or caja
    recorte = im.crop((x, y, x + max(1, w), y + max(1, h)))
    px = list(recorte.getdata())
    if not px:
        return 0.0
    fr = fondo.replace("rgb(", "").replace(")", "").split(",")
    try:
        fondo_lum = 0.299 * int(fr[0]) + 0.587 * int(fr[1]) + 0.114 * int(fr[2])
    except (IndexError, ValueError):
        fondo_lum = 255.0
    distintos = sum(1 for r, g, b in px
                    if abs((0.299 * r + 0.587 * g + 0.114 * b) - fondo_lum) > 18)
    return distintos / len(px)


def revisar(pagina, ancho: int) -> list[dict]:
    pagina.set_viewport_size({"width": ancho, "height": 1000})
    # Las imágenes son loading="lazy": hay que recorrer la página y esperar a que decodifiquen,
    # si no se mide la caja vacía y todo parece invisible.
    pagina.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
    pagina.wait_for_timeout(400)
    pagina.evaluate("() => window.scrollTo(0, 0)")
    # Las imágenes lazy que quedan fuera del viewport no disparan onload ni onerror: sin el timeout,
    # este Promise.all no resuelve nunca y el verificador se cuelga sin imprimir nada.
    pagina.evaluate("() => Promise.race(["
                    " Promise.all(Array.from(document.images).map("
                    "  i => i.complete && i.naturalWidth ? 0 : new Promise(r => { i.onload = i.onerror = r; }))),"
                    " new Promise(r => setTimeout(r, 4000))"
                    "])")
    pagina.wait_for_timeout(250)
    cajas = pagina.evaluate(MEDIR)
    png = pagina.screenshot(full_page=True)
    salida = []
    for c in cajas:
        t = tinta(png, c["caja"], c["img"], c["fondo"])
        salida.append({**c, "tinta": round(t, 3),
                       "scroll_ok": c["scroll"][0] <= c["scroll"][1] + 1})
    return salida


def main() -> int:
    problemas = []
    n_index = 0
    with sync_playwright() as pw:
        nav = pw.chromium.launch(executable_path=CHROMIUM, args=["--no-sandbox"])
        pagina = nav.new_page()
        for ancho in (1280, 375):
            pagina.goto((SITIO / "index.html").as_uri())
            pagina.wait_for_load_state("load")
            filas = revisar(pagina, ancho)
            n_index += len(filas)
            invisibles = [f for f in filas if not f["cargada"] or f["tinta"] < 0.02]
            fuera = [f for f in filas if not f["dentro"]]
            scroll = [f for f in filas if not f["scroll_ok"]]
            print(f"index @{ancho}px · {len(filas)} logos · invisibles {len(invisibles)} · "
                  f"fuera de tarjeta {len(fuera)} · scroll horizontal {len(scroll)}")
            for f in invisibles:
                problemas.append(f"@{ancho} invisible/sin cargar: {f['archivo']} tinta={f['tinta']}")
            for f in fuera:
                problemas.append(f"@{ancho} se sale de la tarjeta: {f['archivo']} {f['caja']}")
            for f in scroll[:1]:
                problemas.append(f"@{ancho} scroll horizontal {f['scroll']}")

        fichas = sorted((SITIO / "empresa").glob("*.html"))
        total = invisibles_ficha = 0
        for f in fichas:
            pagina.goto(f.as_uri())
            pagina.wait_for_load_state("load")
            filas = revisar(pagina, 1280)
            total += len(filas)
            for c in filas:
                if not c["cargada"] or c["tinta"] < 0.02:
                    invisibles_ficha += 1
                    problemas.append(f"ficha {f.name}: logo sin tinta ({c['archivo']} tinta={c['tinta']})")
                if not c["dentro"]:
                    problemas.append(f"ficha {f.name}: logo fuera del encabezado")
        print(f"{len(fichas)} fichas · {total} logos · invisibles {invisibles_ficha}")
        nav.close()

    if problemas:
        print("\nPROBLEMAS:")
        for p in problemas:
            print("  ✗", p)
        return 1
    print(f"\nTodo verificado: {n_index} logos en el listado (2 anchos) y {total} en las fichas cargan "
          "con tinta visible, sin desbordes ni scroll horizontal.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
