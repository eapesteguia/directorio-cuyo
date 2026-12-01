"""Cruza cada ficha publicada contra su propio sitio: ¿el dominio responde, sigue siendo
del mismo dueño y menciona la empresa y alguna provincia de Cuyo?

No reemplaza la revisión humana: marca los casos donde algo no cierra para mirarlos a mano.
"""
import io
import json
import re
import sys
import unicodedata
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, 'herramientas')
import logos as L

PROVINCIAS = ["san luis", "mendoza", "san juan", "la punta", "villa mercedes", "godoy cruz",
              "guaymallen", "lujan de cuyo", "maipu", "san rafael", "rawson", "rivadavia",
              "chimbas", "pocito", "santa lucia", "tunuyan", "general alvear", "las heras",
              "ciudad de mendoza", "merlo", "villa de merlo", "san martin de los andes"]
SUFIJOS = ["s a s", "s r l", "sas", "srl", "s a", "sa", "ltda", "s r", "s a u"]


def norm(s):
    s = unicodedata.normalize('NFD', (s or '').lower())
    s = ''.join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r'[^a-z0-9 ]+', ' ', s)
    for suf in SUFIJOS:
        s = s.replace(' ' + suf + ' ', ' ')
    return ' '.join(s.split())


def host_of(u):
    return urllib.parse.urlparse(u if re.match(r'^https?://', u, re.I) else 'http://' + u).netloc.lower().replace('www.', '')


def revisar(x):
    r = {"slug": x["slug"], "nombre": x["nombre"], "web": x["web"], "host_pedido": host_of(x["web"])}
    try:
        b, ct, ok, final = L.bajar("https://" + host_of(x["web"]) + "/")
        if not ok or not b:
            b, ct, ok, final = L.bajar("http://" + host_of(x["web"]) + "/")
        r["final"] = final
        if not ok or not b:
            r["estado"] = "sin_respuesta"
            return r
        t = L.texto_html(b, ct)
        txt = norm(re.sub(r'<script.*?</script>|<style.*?</style>', ' ', t, flags=re.S | re.I))
        txt = norm(re.sub(r'<[^>]+>', ' ', txt))
        host_final = host_of(final)
        r["host_final"] = host_final
        r["dominio_cambio"] = host_final != r["host_pedido"]
        nombre = norm(x["nombre"])
        token = nombre.split()[0] if nombre else ""
        r["nombre_en_sitio"] = bool(token) and token in txt
        r["provincia_mencionada"] = [p for p in PROVINCIAS if p in txt]
        r["estado"] = "revisar" if (r["dominio_cambio"] or not r["nombre_en_sitio"]) else "ok"
        return r
    except Exception as e:  # noqa: BLE001
        r["estado"] = "error"
        r["error"] = str(e)[:120]
        return r


def main():
    d = json.loads(L.DATOS.read_text(encoding='utf-8'))
    emp = [e for e in d["empresas"] if e.get("estado") == "publicada" and e.get("web")]
    with ThreadPoolExecutor(max_workers=8) as ex:
        res = list(ex.map(revisar, emp))
    res.sort(key=lambda r: {"error": 0, "sin_respuesta": 1, "revisar": 2, "ok": 3}[r["estado"]])
    salida = io.StringIO()
    for r in res:
        if r["estado"] == "ok":
            continue
        salida.write(f'{r["estado"]:<14} {r["slug"]:<16} nombre_en_sitio={r.get("nombre_en_sitio")} '
                     f'dominio={r.get("host_final")} prov={r.get("provincia_mencionada")}\n')
    print(salida.getvalue() or "todas OK")
    from collections import Counter
    print(Counter(r["estado"] for r in res))
    print("sin mención de provincia en el sitio:",
          [r["slug"] for r in res if r["estado"] != "error" and not r.get("provincia_mencionada")])
    open('datos/auditoria_2026-11-30.json', 'w', encoding='utf-8').write(
        json.dumps(res, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()