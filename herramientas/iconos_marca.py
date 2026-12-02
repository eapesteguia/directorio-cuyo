"""Genera los favicons raster a partir de la geometría del ícono de la marca.

El SVG (`app/marca/favicon.svg`) es la fuente para los navegadores modernos; Safari y los clientes
viejos piden PNG o ICO, así que se dibujan acá con la misma geometría y la misma paleta clara de
`estilos.css`. Se dibuja a 8x y se reduce: es lo que evita el borde escalonado a 16 px.

Uso: python3 herramientas/iconos_marca.py
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "app" / "marca"

UNIDADES = 32          # el viewBox del símbolo #marca-icono
ESCALA = 8             # supersampling antes de reducir

FONDO = (0xF8, 0xF6, 0xF1)   # --papel (claro)
MONTE = (0x0F, 0x76, 0x6E)   # --marca
SOL = (0xA6, 0x46, 0x1D)     # --ocre
NIEVE = FONDO                # la muesca de la cumbre es el color del fondo

MONTAÑA = [(1.5, 27.5), (11.5, 9.5), (16.7, 18.1), (20.3, 13.0), (30.5, 27.5)]
CUMBRE = [(11.5, 9.5), (14.2, 14.0), (12.6, 13.2), (11.2, 14.6), (9.7, 13.3)]
SOL_CENTRO, SOL_RADIO = (23.0, 10.0), 4.5


def dibujar(lado: int) -> Image.Image:
    """El ícono cuadrado de `lado` px, con la paleta clara."""
    n = lado * ESCALA
    img = Image.new("RGB", (n, n), FONDO)
    d = ImageDraw.Draw(img)
    k = n / UNIDADES

    def px(puntos):
        return [(x * k, y * k) for x, y in puntos]

    d.polygon(px(MONTAÑA), fill=MONTE)
    (cx, cy), r = SOL_CENTRO, SOL_RADIO * k
    d.ellipse([cx * k - r, cy * k - r, cx * k + r, cy * k + r], fill=SOL)
    d.polygon(px(CUMBRE), fill=NIEVE)
    return img.resize((lado, lado), Image.LANCZOS)


def main() -> int:
    SALIDA.mkdir(parents=True, exist_ok=True)
    dibujar(180).save(SALIDA / "apple-touch-icon.png", optimize=True)
    # ICO multi-tamaño: es el que usan Safari y los clientes que piden /favicon.ico sin leer el <link>.
    dibujar(48).save(SALIDA / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    for f in ("apple-touch-icon.png", "favicon.ico"):
        print(f"OK · {f} · {(SALIDA / f).stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
