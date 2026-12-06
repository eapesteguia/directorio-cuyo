#!/usr/bin/env python3
"""Verifica el logo de una ficha puntual: carga, tinta visible sobre su placa y sin desborde.

`verificar_logos.py` recorre las 118 fichas y tarda minutos; para un alta nueva alcanza con
la ficha que cambió.

Uso: python3 herramientas/verificar_logo_ficha.py mix-branding unicornios-humanos
"""
from __future__ import annotations

import io
import sys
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
    const img = caja.querySelector('img');
    const ri = img.getBoundingClientRect();
    const padre = caja.closest('.ficha, .ficha-cabecera') || caja.parentElement;
    const rp = padre.getBoundingClientRect();
    return {
      archivo: img.getAttribute('src'), cargada: img.naturalWidth > 0,
      caja: [Math.round(r.x + sx), Math.round(r.y + sy), Math.round(r.width), Math.round(r.height)],
      img: [Math.round(ri.x + sx), Math.round(ri.y + sy), Math.round(ri.width), Math.round(ri.height)],
      fondo: getComputedStyle(caja).backgroundColor,
      dentro: r.left >= rp.left - 1 && r.right <= rp.right + 1,
      scroll: [document.documentElement.scrollWidth, window.innerWidth],
    };
  });
}"""


def tinta(png: bytes, caja: list[int], fondo: str) -> float:
    im = Image.open(io.BytesIO(png)).convert("RGB")
    x, y, w, h = caja
    px = list(im.crop((x, y, x + max(1, w), y + max(1, h))).getdata())
    fr = fondo.replace("rgb(", "").replace(")", "").split(",")
    try:
        fondo_lum = 0.299 * int(fr[0]) + 0.587 * int(fr[1]) + 0.114 * int(fr[2])
    except (IndexError, ValueError):
        fondo_lum = 255.0
    distintos = sum(1 for r, g, b in px if abs((0.299 * r + 0.587 * g + 0.114 * b) - fondo_lum) > 18)
    return distintos / len(px) if px else 0.0


def main() -> int:
    slugs = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not slugs:
        print("falta el slug de la ficha", file=sys.stderr)
        return 2
    problemas = 0
    with sync_playwright() as pw:
        nav = pw.chromium.launch(executable_path=CHROMIUM, args=["--no-sandbox"])
        pagina = nav.new_page(viewport={"width": 1280, "height": 1000})
        for slug in slugs:
            pagina.goto((SITIO / "empresa" / f"{slug}.html").as_uri())
            pagina.wait_for_load_state("load")
            pagina.wait_for_timeout(300)
            cajas = pagina.evaluate(MEDIR)
            png = pagina.screenshot(full_page=True)
            for c in cajas:
                t = tinta(png, c["img"], c["fondo"])
                ok = c["cargada"] and t >= 0.02 and c["dentro"]
                problemas += 0 if ok else 1
                print(f"{'✓' if ok else '✗'} {slug:22} {c['archivo']:32} "
                      f"caja={c['caja']} img={c['img']} tinta={t:.3f} fondo={c['fondo']} dentro={c['dentro']}")
        nav.close()
    return 1 if problemas else 0


if __name__ == "__main__":
    raise SystemExit(main())
