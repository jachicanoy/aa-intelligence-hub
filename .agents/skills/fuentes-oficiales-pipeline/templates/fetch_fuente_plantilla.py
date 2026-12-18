#!/usr/bin/env python3
"""
Plantilla: avisos de una fuente oficial (API JSON con puntos) -> GeoJSON recortado a la región.
Determinista, sin IA. Adaptar FUENTE, URL_AVISOS, el mapeo de campos y NIVELES.
Autor: Jerson ACHICANOY (3iS), dic-2026.

Comportamiento ante fallas:
  - Servidor no alcanzable -> aviso (::warning::) y salida sin escribir (se conserva la última instantánea).
  - Respuesta con forma inesperada -> error (exit 1) y el workflow no hace commit.
"""
import json, os, sys, time, urllib.request
from datetime import datetime, timezone
from shapely.geometry import Point, shape
from shapely.ops import unary_union

FUENTE = "FUENTE_X"
URL_AVISOS = "https://ejemplo.gob/api/avisos"          # <- reemplazar
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POLIGONO = os.path.join(REPO, "region_proyecto.geojson")  # <- polígono oficial
SALIDA = os.path.join(REPO, f"{FUENTE}_Alerts")
NIVELES = {4: "ALTO", 3: "MEDIO", 2: "BAJO"}            # <- escala de la fuente -> escala común
HEADERS = {"User-Agent": "monitor-desastres/1.0", "Accept": "application/json"}


def log(m):
    print(m, file=sys.stderr)


def http_json(url, intentos=2, timeout=25):
    ultimo = None
    for i in range(1, intentos + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))  # o "latin1" según la fuente
        except Exception as e:
            ultimo = e
            log(f"intento {i}/{intentos} falló: {e}")
            time.sleep(3 * i)
    raise ConnectionError(str(ultimo))


def cargar_region(path):
    gj = json.load(open(path, encoding="utf-8"))
    geoms = [shape(f["geometry"]) for f in gj.get("features", [])] if gj.get("type") == "FeatureCollection" else [shape(gj)]
    return unary_union(geoms).buffer(0)


def a_feature(aviso, region):
    """Convierte un aviso de la fuente en Feature GeoJSON, o None si no aplica."""
    try:
        lat, lon = float(aviso["latitude"]), float(aviso["longitude"])   # <- nombres de campos de la fuente
    except (KeyError, TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    if not region.contains(Point(lon, lat)):
        return None
    nivel = aviso.get("level") or {}
    try:
        cod = int(nivel.get("code"))
    except (TypeError, ValueError):
        cod = None
    if cod not in NIVELES:
        return None
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [round(lon, 4), round(lat, 4)]},
        "properties": {
            "ID": aviso.get("id"), "TITULO": (aviso.get("title") or "").strip(),
            "NIVEL_FUENTE": nivel.get("name", ""), "NIVEL_COD": cod, "NIVEL_COMUN": NIVELES[cod],
            "INICIO": aviso.get("startDate", ""), "FIN": aviso.get("endDate", ""),
            "FUENTE": FUENTE,
        },
    }


def construir(avisos, region):
    feats = [f for f in (a_feature(a, region) for a in avisos) if f]
    return {"type": "FeatureCollection", "features": feats}


def main():
    region = cargar_region(POLIGONO)
    try:
        payload = http_json(URL_AVISOS)
    except ConnectionError as e:
        print(f"::warning title={FUENTE} no alcanzable::{e}. Se conserva la instantánea anterior.")
        return
    avisos = payload.get("data") if isinstance(payload, dict) else payload
    if not isinstance(avisos, list):
        raise SystemExit(f"Respuesta inesperada de {FUENTE}: no hay lista de avisos")
    fc = construir(avisos, region)
    os.makedirs(SALIDA, exist_ok=True)
    json.dump(fc, open(os.path.join(SALIDA, "avisos.geojson"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump({"last_run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "source": FUENTE, "counts": {"en_region": len(fc["features"]), "total": len(avisos)},
               "note": "Avisos oficiales de amenaza; no son eventos confirmados."},
              open(os.path.join(SALIDA, "meta.json"), "w", encoding="utf-8"), ensure_ascii=False)
    log(f"{len(fc['features'])} de {len(avisos)} avisos dentro de la región")


if __name__ == "__main__":
    main()
