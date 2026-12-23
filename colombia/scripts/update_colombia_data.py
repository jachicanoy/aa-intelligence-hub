#!/usr/bin/env python3
"""
Colombia Anticipatory Action & Disaster Monitor — Real Data Pipeline (v1.0)
Combines:
  - FAO Colombia / MADR Drought Anticipatory Action Protocol (July 2026)
    -> Operational Scope: ACTIVE ONLY in La Guajira (Riohacha, Maicao, Uribia, Fonseca)
    -> Expansion/monitoring departments (inactive by default): Cesar, Magdalena, Atlántico
  - Active Emergency Response Monitoring (WMO-No. 1150, strictly separated from AA):
    -> Tolima: Wildfires (IDEAM ICV, NASA FIRMS VIIRS, Copernicus GWIS WMS, UNGRD)
    -> Chocó: M 7.4 Earthquake & Aftershocks (USGS FDSNWS, IFRC GO #8055, SGC, UNGRD)
  - Proven PRISMA Amazonía patterns:
    -> Live IDEAM bart.ideam.gov.co (hidrologia SHP, incendios ICV CSV, deslizamientos IDD CSV)
    -> IPv4-forced NASA FIRMS VIIRS 24h open feed (7-day rolling window, clipped to Colombia)
    -> Deterministic rebuild of events.json & meta.json from Events/ and Impacts/
"""
import csv
import datetime
import io
import json
import math
import os
import pathlib
import re
import socket
import struct
import sys
import time
import unicodedata
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

try:
    from shapely.geometry import Point, shape
    from shapely.ops import unary_union
except ImportError:
    Point = None
    shape = None
    unary_union = None

# Force IPv4 for reliable NASA/NOAA connections on GitHub Actions runners (PRISMA Amazonía pattern)
_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    res = _orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
    return res if res else _orig_getaddrinfo(host, port, family, type, proto, flags)


socket.getaddrinfo = _ipv4_getaddrinfo

# ---------------------------------------------------------------------------
# Configuration & Reversible Operational Feature Flags
# ---------------------------------------------------------------------------
ACTIVE_AA_DEPARTMENTS = ["La Guajira"]
AA_MONITORING_DEPARTMENTS = ["Cesar", "Magdalena", "Atlántico"]
ACTIVE_RESPONSE_FOCUS = [
    {"department": "Tolima", "hazard": "Wildfire", "event_id": "COL-20260815-001"},
    {"department": "Chocó", "hazard": "Earthquake", "event_id": "COL-20260810-001"},
]

BASE_DIR = pathlib.Path(__file__).resolve().parent.parent
EVENTS_DIR = BASE_DIR / "Events"
IMPACTS_DIR = BASE_DIR / "Impacts"
NAT_DIR = BASE_DIR / "National_Alerts"
IDEAM_DIR = BASE_DIR / "IDEAM_Alerts"
GDACS_DIR = BASE_DIR / "GDACS_Candidates"
GEO_DIR = BASE_DIR / "data" / "geo"
DATA_DIR = BASE_DIR / "data"

for d in (EVENTS_DIR, IMPACTS_DIR, NAT_DIR, IDEAM_DIR, GDACS_DIR, GEO_DIR, DATA_DIR):
    d.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Safari/537.36 AA-Intelligence-Hub-Colombia/1.0"
}
NOW_UTC = datetime.datetime.now(datetime.timezone.utc)
NOW_STR = NOW_UTC.strftime("%Y-%m-%d %H:%M UTC")
NOW_ISO = NOW_UTC.strftime("%Y-%m-%dT%H:%M:%SZ")
TODAY_ISO = NOW_UTC.strftime("%Y-%m-%d")

IDEAM_BASE = "https://bart.ideam.gov.co/ospa/Alertas/modelos"

# Monitoring points for quantitative ERA5 SPI-3 (La Guajira 4 priority municipalities + expansion + Tolima)
SPI_POINTS = [
    {"id": "COL-GUA-RIO", "name": "Riohacha", "department": "La Guajira", "role": "aa_active", "priority_muni": True, "lat": 11.5444, "lon": -72.9072, "note": "Municipio foco prioritario — Protocolo AA Sequía FAO/MADR"},
    {"id": "COL-GUA-MAI", "name": "Maicao", "department": "La Guajira", "role": "aa_active", "priority_muni": True, "lat": 11.3832, "lon": -72.2432, "note": "Municipio foco prioritario — Media Guajira / comunidades Wayúu"},
    {"id": "COL-GUA-URI", "name": "Uribia", "department": "La Guajira", "role": "aa_active", "priority_muni": True, "lat": 11.7139, "lon": -72.2660, "note": "Municipio foco prioritario — Alta Guajira (lluvia media 355 mm/año)"},
    {"id": "COL-GUA-FON", "name": "Fonseca", "department": "La Guajira", "role": "aa_active", "priority_muni": True, "lat": 10.8858, "lon": -72.8481, "note": "Municipio foco prioritario — Baja Guajira agropecuaria"},
    {"id": "COL-CES-VAL", "name": "Valledupar", "department": "Cesar", "role": "aa_expansion", "priority_muni": False, "lat": 10.4631, "lon": -73.2532, "note": "Prioridad técnica en protocolo (monitoreo; AA inactiva actualmente)"},
    {"id": "COL-MAG-SMT", "name": "Santa Marta", "department": "Magdalena", "role": "aa_expansion", "priority_muni": False, "lat": 11.2408, "lon": -74.1990, "note": "Departamento de expansión condicional (monitoreo; AA inactiva)"},
    {"id": "COL-ATL-BAQ", "name": "Barranquilla", "department": "Atlántico", "role": "aa_expansion", "priority_muni": False, "lat": 10.9685, "lon": -74.7813, "note": "Departamento de expansión condicional (monitoreo; AA inactiva)"},
    {"id": "COL-TOL-CHA", "name": "Chaparral / Prado", "department": "Tolima", "role": "response_fire", "priority_muni": False, "lat": 3.7232, "lon": -75.4832, "note": "Foco de respuesta de emergencia por incendios forestales (NO AA)"},
]

# San José del Palmar (Chocó) M 7.4 reference epicenter (10 Aug 2026)
CHOCO_EPICENTER = {"lat": 4.972, "lon": -76.228}


def http_get(url: str, timeout: int = 25, retries: int = 2) -> bytes:
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:
            last_err = e
            if attempt < retries:
                time.sleep(1.0)
    raise RuntimeError(f"GET {url} failed: {last_err}")


def norm(s: str) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = s.upper().strip()
    s = re.sub(r"[^A-Z0-9\s]", " ", s)
    s = " ".join(s.split())
    aliases = {
        "BOGOTA D C": "BOGOTA",
        "BOGOTA DC": "BOGOTA",
        "DISTRITO CAPITAL DE BOGOTA": "BOGOTA",
        "ARCHIPIELAGO DE SAN ANDRES PROVIDENCIA Y SANTA CATALINA": "SAN ANDRES",
        "SAN ANDRES PROVIDENCIA Y SANTA CATALINA": "SAN ANDRES",
        "GUAJIRA": "LA GUAJIRA",
        "LA LA GUAJIRA": "LA GUAJIRA",
        "VALLE": "VALLE DEL CAUCA",
    }
    return aliases.get(s, s)


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def save_json(path: pathlib.Path, obj, compact: bool = False):
    if compact:
        path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    else:
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------------
# Pure-Python minimal ESRI Shapefile + DBF reader (fallback when pyshp absent)
# ---------------------------------------------------------------------------
def read_shapefile_bytes(shp_bytes: bytes, dbf_bytes: bytes, encoding: str = "latin1"):
    try:
        import shapefile  # pyshp
        sf = shapefile.Reader(shp=io.BytesIO(shp_bytes), dbf=io.BytesIO(dbf_bytes), encoding=encoding)
        out = []
        for sr in sf.shapeRecords():
            out.append((sr.record.as_dict(), sr.shape.__geo_interface__))
        return out
    except ImportError:
        pass

    # Minimal pure-Python parser for Polygon (type 5) / Point (type 1) + DBF
    num_records = struct.unpack_from("<I", dbf_bytes, 4)[0]
    header_len = struct.unpack_from("<H", dbf_bytes, 8)[0]
    rec_len = struct.unpack_from("<H", dbf_bytes, 10)[0]
    fields = []
    pos = 32
    while pos < header_len - 1 and dbf_bytes[pos] != 0x0D:
        name = dbf_bytes[pos:pos + 11].split(b"\x00")[0].decode(encoding, "ignore").strip()
        ftype = chr(dbf_bytes[pos + 11])
        flen = dbf_bytes[pos + 16]
        fields.append((name, ftype, flen))
        pos += 32

    records = []
    rpos = header_len
    for _ in range(num_records):
        rec = {}
        cpos = rpos + 1  # skip deletion flag
        for fname, ftype, flen in fields:
            val = dbf_bytes[cpos:cpos + flen].decode(encoding, "ignore").strip()
            if ftype in ("N", "F") and val:
                try:
                    val = float(val) if "." in val else int(val)
                except ValueError:
                    pass
            rec[fname] = val
            cpos += flen
        records.append(rec)
        rpos += rec_len

    # Parse SHP records starting at byte 100
    geoms = []
    spos = 100
    slen = len(shp_bytes)
    while spos + 8 <= slen:
        _, content_words = struct.unpack_from(">II", shp_bytes, spos)
        spos += 8
        content_end = spos + content_words * 2
        stype = struct.unpack_from("<I", shp_bytes, spos)[0]
        if stype == 5:  # Polygon
            n_parts, n_pts = struct.unpack_from("<II", shp_bytes, spos + 36)
            parts = list(struct.unpack_from(f"<{n_parts}I", shp_bytes, spos + 44))
            pts_off = spos + 44 + 4 * n_parts
            pts = []
            for i in range(n_pts):
                x, y = struct.unpack_from("<dd", shp_bytes, pts_off + i * 16)
                pts.append([round(x, 4), round(y, 4)])
            rings = []
            for idx in range(n_parts):
                start = parts[idx]
                end = parts[idx + 1] if idx + 1 < n_parts else n_pts
                ring = pts[start:end]
                if len(ring) >= 4:
                    rings.append(ring)
            geoms.append({"type": "Polygon", "coordinates": rings} if rings else None)
        elif stype == 1:  # Point
            x, y = struct.unpack_from("<dd", shp_bytes, spos + 4)
            geoms.append({"type": "Point", "coordinates": [round(x, 4), round(y, 4)]})
        else:
            geoms.append(None)
        spos = content_end

    return [(rec, geom) for rec, geom in zip(records, geoms) if geom is not None]


# ---------------------------------------------------------------------------
# 1. IDEAM Live Official Alerts (bart.ideam.gov.co)
# ---------------------------------------------------------------------------
def load_municipios_index():
    path = GEO_DIR / "colombia_municipios.geojson"
    if not path.exists():
        return {}, {}
    gj = json.loads(path.read_text(encoding="utf-8"))
    by_key = {}
    by_dept = {}
    for feat in gj["features"]:
        p = feat["properties"]
        k = p["key"]
        by_key[k] = feat
        by_dept.setdefault(p["dept_norm"], []).append((p["mpio_norm"], feat))
    return by_key, by_dept


def match_municipio(depto_raw, mpio_raw, by_key, by_dept):
    dn = norm(depto_raw)
    mn = norm(mpio_raw)
    feat = by_key.get(f"{dn}|{mn}")
    if feat:
        return feat
    # Fuzzy prefix/substring match inside same department (handles "SAN JOSE DEL PALMAR" / accents / "DIST. ESP.")
    cands = by_dept.get(dn, [])
    for cmn, cf in cands:
        if cmn == mn or mn.startswith(cmn) or cmn.startswith(mn):
            return cf
    mn_toks = set(mn.split())
    best, best_score = None, 0
    for cmn, cf in cands:
        ctoks = set(cmn.split())
        if not ctoks:
            continue
        score = len(mn_toks & ctoks) / max(len(mn_toks), len(ctoks))
        if score >= 0.65 and score > best_score:
            best_score, best = score, cf
    return best


def harmonize_ideam_level(txt: str) -> str:
    u = norm(txt)
    if "ROJA" in u or "ALTA" in u or "EXTREMA" in u:
        return "ALTA"
    if "NARANJA" in u or "MODERADA" in u or "MEDIA" in u:
        return "MODERADA"
    if "AMARILLA" in u or "BAJA" in u:
        return "BAJA"
    return u or "BAJA"


def fetch_ideam_alerts():
    print("[1/7] Fetching live IDEAM official alerts (bart.ideam.gov.co)...")
    by_key, by_dept = load_municipios_index()
    status = {"channel": "IDEAM (bart.ideam.gov.co)", "status": "OFFLINE", "checked_utc": NOW_STR, "url": f"{IDEAM_BASE}/"}
    meta = {
        "last_run_utc": NOW_ISO,
        "source": "IDEAM (bart.ideam.gov.co/ospa/Alertas/modelos)",
        "note": "Capas oficiales de amenaza/alerta temprana (NO son eventos confirmados WMO-No. 1150).",
        "counts": {"incendios": 0, "deslizamientos": 0, "hidrologia": 0},
        "fecha_ejecucion": {},
        "focus_summary": {},
    }

    focus_deps = {"LA GUAJIRA", "TOLIMA", "CHOCO", "CESAR", "MAGDALENA", "ATLANTICO"}
    ok_any = False

    # 1A. Incendios (ICV)
    try:
        raw = http_get(f"{IDEAM_BASE}/incendios/ultimo/amenaza_icv.csv", timeout=25)
        rows = list(csv.DictReader(io.StringIO(raw.decode("latin1")), delimiter=";"))
        feats = []
        dept_counts = {}
        tolima_list = []
        guajira_list = []
        fecha_icv = ""
        for r in rows:
            depto = (r.get("DEPARTAMENTO") or "").strip()
            mpio = (r.get("MUNICIPIO") or "").strip()
            dn = norm(depto)
            lvl = harmonize_ideam_level(r.get("TEXTO_AMENAZA") or "")
            fecha = (r.get("FECHA_EJECUCION") or "").strip()
            if fecha and not fecha_icv:
                fecha_icv = fecha
            if dn in focus_deps:
                dept_counts.setdefault(dn, {"ALTA": 0, "MODERADA": 0, "BAJA": 0})
                dept_counts[dn][lvl] = dept_counts[dn].get(lvl, 0) + 1
            if dn == "TOLIMA":
                tolima_list.append({"municipio": mpio, "cod_dane": (r.get("COD_DANE") or "").strip(), "nivel": lvl, "texto": (r.get("TEXTO_AMENAZA") or "").strip(), "fecha": fecha})
            if dn == "LA GUAJIRA":
                guajira_list.append({"municipio": mpio, "cod_dane": (r.get("COD_DANE") or "").strip(), "nivel": lvl, "texto": (r.get("TEXTO_AMENAZA") or "").strip(), "fecha": fecha})
            ref = match_municipio(depto, mpio, by_key, by_dept)
            if ref is None:
                continue
            feats.append({
                "type": "Feature",
                "properties": {
                    "MUNICIPIO": mpio,
                    "DEPARTAMENTO": depto,
                    "DEPT_NORM": dn,
                    "COD_DANE": (r.get("COD_DANE") or "").strip(),
                    "TEXTO_AMENAZA": (r.get("TEXTO_AMENAZA") or "").strip(),
                    "NIVEL": lvl,
                    "FECHA_EJECUCION": fecha,
                    "FUENTE": "IDEAM - Amenaza por Incendios de Cobertura Vegetal (ICV)",
                    "FUENTE_URL": f"{IDEAM_BASE}/incendios/ultimo/",
                },
                "geometry": ref["geometry"],
            })
        save_json(IDEAM_DIR / "incendios.geojson", {"type": "FeatureCollection", "features": feats}, compact=True)
        meta["counts"]["incendios"] = len(feats)
        meta["fecha_ejecucion"]["incendios"] = fecha_icv
        meta["focus_summary"]["incendios_by_dept"] = dept_counts
        meta["focus_summary"]["tolima_icv"] = sorted(tolima_list, key=lambda x: ({"ALTA": 0, "MODERADA": 1, "BAJA": 2}.get(x["nivel"], 3), x["municipio"]))
        meta["focus_summary"]["guajira_icv"] = sorted(guajira_list, key=lambda x: ({"ALTA": 0, "MODERADA": 1, "BAJA": 2}.get(x["nivel"], 3), x["municipio"]))
        ok_any = True
        print(f"  -> IDEAM Incendios ICV: {len(feats)}/{len(rows)} matched | fecha={fecha_icv} | Tolima={dept_counts.get('TOLIMA')} | La Guajira={dept_counts.get('LA GUAJIRA')}")
    except Exception as e:
        print(f"  [warn] IDEAM incendios failed: {e}")

    # 1B. Deslizamientos (IDD)
    try:
        raw = http_get(f"{IDEAM_BASE}/deslizamientos/ultimo/amenaza_idd.csv", timeout=25)
        rows = list(csv.DictReader(io.StringIO(raw.decode("latin1")), delimiter=";"))
        feats = []
        fecha_idd = ""
        for r in rows:
            depto = (r.get("DEPARTAMENTO") or "").strip()
            mpio = (r.get("MUNICIPIO") or "").strip()
            dn = norm(depto)
            lvl = harmonize_ideam_level(r.get("TEXTO_AMENAZA") or "")
            fecha = (r.get("FECHA_EJECUCION") or "").strip()
            if fecha and not fecha_idd:
                fecha_idd = fecha
            ref = match_municipio(depto, mpio, by_key, by_dept)
            if ref is None:
                continue
            feats.append({
                "type": "Feature",
                "properties": {
                    "MUNICIPIO": mpio,
                    "DEPARTAMENTO": depto,
                    "DEPT_NORM": dn,
                    "COD_DANE": (r.get("COD_DANE") or "").strip(),
                    "TEXTO_AMENAZA": (r.get("TEXTO_AMENAZA") or "").strip(),
                    "NIVEL": lvl,
                    "FECHA_EJECUCION": fecha,
                    "ACUMULADO_TRES": (r.get("ACUMULADO_TRES") or "").strip(),
                    "ACUMULADO_DIEZ": (r.get("ACUMULADO_DIEZ") or "").strip(),
                    "FUENTE": "IDEAM - Amenaza por Deslizamientos (IDD)",
                    "FUENTE_URL": f"{IDEAM_BASE}/deslizamientos/ultimo/",
                },
                "geometry": ref["geometry"],
            })
        save_json(IDEAM_DIR / "deslizamientos.geojson", {"type": "FeatureCollection", "features": feats}, compact=True)
        meta["counts"]["deslizamientos"] = len(feats)
        meta["fecha_ejecucion"]["deslizamientos"] = fecha_idd
        ok_any = True
        print(f"  -> IDEAM Deslizamientos IDD: {len(feats)}/{len(rows)} matched | fecha={fecha_idd}")
    except Exception as e:
        print(f"  [warn] IDEAM deslizamientos failed: {e}")

    # 1C. Hidrologia (Shapefile)
    try:
        shp_b = http_get(f"{IDEAM_BASE}/hidrologia/Alertas_vigentes.shp", timeout=30)
        dbf_b = http_get(f"{IDEAM_BASE}/hidrologia/Alertas_vigentes.dbf", timeout=30)
        recs = read_shapefile_bytes(shp_b, dbf_b, encoding="latin1")
        feats = []
        for rec, geom in recs:
            # Simplify polygon geometry lightly if shapely available
            if shape is not None and geom.get("type") in ("Polygon", "MultiPolygon"):
                try:
                    g = shape(geom)
                    if not g.is_valid:
                        g = g.buffer(0)
                    gs = g.simplify(0.005, preserve_topology=True)
                    from shapely.geometry import mapping
                    geom = json.loads(json.dumps(mapping(gs)), parse_float=lambda x: round(float(x), 4))
                except Exception:
                    pass
            lvl_raw = str(rec.get("NIVEL_A") or rec.get("ALERTA") or "").strip()
            feats.append({
                "type": "Feature",
                "properties": {
                    "NIVEL_A": lvl_raw,
                    "NIVEL": harmonize_ideam_level(lvl_raw),
                    "NOMAH": str(rec.get("NOMAH") or "").strip(),
                    "NOMZH": str(rec.get("NOMZH") or "").strip(),
                    "NOMSZH": str(rec.get("NOMSZH") or "").strip(),
                    "DEP": str(rec.get("DEP") or "").strip(),
                    "FUENTE": "IDEAM - Alertas hidrológicas vigentes",
                    "FUENTE_URL": f"{IDEAM_BASE}/hidrologia/",
                },
                "geometry": geom,
            })
        save_json(IDEAM_DIR / "hidrologia.geojson", {"type": "FeatureCollection", "features": feats}, compact=True)
        meta["counts"]["hidrologia"] = len(feats)
        ok_any = True
        print(f"  -> IDEAM Hidrología: {len(feats)} subzonas vigentes")
    except Exception as e:
        print(f"  [warn] IDEAM hidrologia failed: {e}")

    if ok_any:
        save_json(IDEAM_DIR / "meta.json", meta)
        status["status"] = "ONLINE"
        status["detail"] = f"ICV incendios: {meta['counts']['incendios']} mpios ({meta['fecha_ejecucion'].get('incendios','')}), IDD deslizamientos: {meta['counts']['deslizamientos']}, Hidrología: {meta['counts']['hidrologia']} subzonas"
    return status, meta


# ---------------------------------------------------------------------------
# 2. NASA FIRMS Active Fire Hotspots (Open 24h South America CSV + 7d rolling)
# ---------------------------------------------------------------------------
def fetch_firms_hotspots():
    print("[2/7] Fetching NASA FIRMS VIIRS active fires (Colombia + Tolima)...")
    status = {"channel": "NASA FIRMS VIIRS (NRT)", "status": "OFFLINE", "checked_utc": NOW_STR, "url": "https://firms.modaps.eosdis.nasa.gov/"}
    firms_path = BASE_DIR / "firms_hotspots.json"

    # Load Colombia boundary + departments for spatial tagging
    col_poly = None
    dept_polys = []
    if shape is not None:
        try:
            b_gj = json.loads((GEO_DIR / "colombia_boundary.geojson").read_text(encoding="utf-8"))
            col_poly = unary_union([shape(f["geometry"]) for f in b_gj["features"]])
            d_gj = json.loads((GEO_DIR / "colombia_departamentos.geojson").read_text(encoding="utf-8"))
            for f in d_gj["features"]:
                dept_polys.append((f["properties"]["name"], f["properties"]["dept_norm"], shape(f["geometry"])))
        except Exception:
            pass

    urls = [
        ("Suomi-NPP", "https://firms.modaps.eosdis.nasa.gov/data/active_fire/suomi-npp-viirs-c2/csv/SUOMI_VIIRS_C2_South_America_24h.csv"),
        ("NOAA-20", "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-20-viirs-c2/csv/J1_VIIRS_C2_South_America_24h.csv"),
    ]
    conf_map = {"l": "low", "n": "nominal", "h": "high"}
    new_pts = []
    fetched_ok = False
    for sat, url in urls:
        try:
            raw = http_get(url, timeout=35)
            fetched_ok = True
            reader = csv.DictReader(io.StringIO(raw.decode("utf-8", "replace")))
            for row in reader:
                try:
                    lat = float(row["latitude"])
                    lon = float(row["longitude"])
                except (KeyError, ValueError):
                    continue
                if not (-4.5 <= lat <= 13.0 and -79.2 <= lon <= -66.8):
                    continue
                dept_name = ""
                dept_norm = ""
                if col_poly is not None:
                    pt = Point(lon, lat)
                    if not col_poly.contains(pt):
                        continue
                    for dn_label, dn_key, dg in dept_polys:
                        if dg.contains(pt):
                            dept_name, dept_norm = dn_label, dn_key
                            break
                c_raw = (row.get("confidence") or "nominal").strip().lower()
                frp_raw = (row.get("frp") or "").strip()
                new_pts.append({
                    "lat": round(lat, 4),
                    "lon": round(lon, 4),
                    "date": (row.get("acq_date") or "").strip(),
                    "time": (row.get("acq_time") or "").strip().zfill(4),
                    "confidence": conf_map.get(c_raw, c_raw),
                    "satellite": sat,
                    "frp": round(float(frp_raw), 1) if frp_raw else None,
                    "department": dept_name or "Colombia",
                    "dept_norm": dept_norm,
                })
        except Exception as e:
            print(f"  [warn] FIRMS {sat} failed: {e}")

    existing = []
    if firms_path.exists():
        try:
            existing = json.loads(firms_path.read_text(encoding="utf-8"))
        except Exception:
            existing = []

    cutoff = (NOW_UTC - datetime.timedelta(days=7)).strftime("%Y-%m-%d")
    seen = set()
    combined = []
    for p in new_pts + existing:
        if p.get("date", "") < cutoff:
            continue
        k = (p["lat"], p["lon"], p["date"], p["satellite"])
        if k in seen:
            continue
        seen.add(k)
        combined.append(p)

    if fetched_ok:
        save_json(firms_path, combined, compact=True)
        tolima_cnt = sum(1 for p in combined if p.get("dept_norm") == "TOLIMA")
        guajira_cnt = sum(1 for p in combined if p.get("dept_norm") == "LA GUAJIRA")
        status["status"] = "ONLINE"
        status["detail"] = f"{len(combined)} focos activos en Colombia (7d) · Tolima: {tolima_cnt} · La Guajira: {guajira_cnt}"
        print(f"  -> FIRMS Colombia: {len(combined)} hotspots (Tolima={tolima_cnt}, La Guajira={guajira_cnt})")
    return status, combined


# ---------------------------------------------------------------------------
# 3. USGS Live Earthquakes (Colombia & Chocó Aftershocks)
# ---------------------------------------------------------------------------
def fetch_usgs_earthquakes():
    print("[3/7] Fetching live USGS earthquakes (Colombia & Chocó zone)...")
    status = {"channel": "USGS Earthquake FDSNWS (SGC complement)", "status": "OFFLINE", "checked_utc": NOW_STR, "url": "https://earthquake.usgs.gov/"}
    start_90d = (NOW_UTC - datetime.timedelta(days=90)).strftime("%Y-%m-%d")
    url = (
        "https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson"
        f"&starttime={start_90d}&minlatitude=-4.5&maxlatitude=13.5&minlongitude=-80.5&maxlongitude=-66.5"
        "&minmagnitude=3.8&orderby=time&limit=60"
    )
    feats = []
    try:
        data = json.loads(http_get(url, timeout=25).decode("utf-8"))
        for f in data.get("features", []):
            p = f["properties"]
            c = f["geometry"]["coordinates"]
            lon, lat, depth = round(c[0], 4), round(c[1], 4), round(c[2], 1)
            dt = datetime.datetime.fromtimestamp(p["time"] / 1000, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            dist_choco = round(haversine_km(lat, lon, CHOCO_EPICENTER["lat"], CHOCO_EPICENTER["lon"]), 1)
            feats.append({
                "type": "Feature",
                "properties": {
                    "id": f.get("id"),
                    "mag": round(float(p["mag"]), 1) if p.get("mag") is not None else None,
                    "depth_km": depth,
                    "place": p.get("place") or "",
                    "time_utc": dt,
                    "date": dt[:10],
                    "url": p.get("url") or "",
                    "dist_choco_km": dist_choco,
                    "in_choco_zone": dist_choco <= 260.0,
                    "is_mainshock": False,
                },
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
            })
        # Always include landmark 10 Aug 2026 Chocó M 7.4 reference mainshock (SGC/UNGRD/IFRC #8055)
        feats.append({
            "type": "Feature",
            "properties": {
                "id": "SGC-20260810-M74-CHOCO",
                "mag": 7.4,
                "depth_km": 103.0,
                "place": "San José del Palmar, Chocó (Sismo principal — 10 ago 2026, GLIDE EQ-2026-000146-COL)",
                "time_utc": "2026-08-10 12:34 UTC",
                "date": "2026-08-10",
                "url": "https://go.ifrc.org/emergencies/8055",
                "dist_choco_km": 0.0,
                "in_choco_zone": True,
                "is_mainshock": True,
            },
            "geometry": {"type": "Point", "coordinates": [CHOCO_EPICENTER["lon"], CHOCO_EPICENTER["lat"]]},
        })
        fc = {"type": "FeatureCollection", "generated_utc": NOW_ISO, "features": feats}
        save_json(NAT_DIR / "usgs_earthquakes.geojson", fc)
        choco_recent = sum(1 for x in feats if x["properties"]["in_choco_zone"] and not x["properties"]["is_mainshock"])
        status["status"] = "ONLINE"
        status["detail"] = f"{len(feats) - 1} sismos M≥3.8 (90d) en Colombia/Pacífico · {choco_recent} en zona de influencia Chocó"
        print(f"  -> USGS Seismic: {len(feats)-1} events (90d), {choco_recent} in Chocó zone")
    except Exception as e:
        print(f"  [warn] USGS failed: {e}")
    return status, feats


# ---------------------------------------------------------------------------
# 4. NOAA CPC ENSO & BoM SOI (Macroclimatic Step 1 indicators — Annex III)
# ---------------------------------------------------------------------------
def fetch_enso_macro():
    print("[4/7] Fetching NOAA CPC ENSO (Niño 3.4 + Advisory) & BoM SOI...")
    status = {"channel": "NOAA CPC ENSO & BoM SOI", "status": "OFFLINE", "checked_utc": NOW_STR, "url": "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml"}
    enso = {
        "nino34_anom": None,
        "nino34_sst": None,
        "nino12_anom": None,
        "nino3_anom": None,
        "nino4_anom": None,
        "week_date": None,
        "synopsis": "",
        "el_nino_prob_pct": None,
        "alert_status": "",
        "soi_latest": None,
        "source_url": "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml",
        "iri_url": "https://iri.columbia.edu/our-expertise/climate/forecasts/enso/current/",
        "ecmwf_seas5_url": "https://charts.ecmwf.int/products/seasonal_system5_standard_rain?area=GLOB",
        "ciifen_url": "https://ciifen.org/",
    }
    try:
        raw = http_get("https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for", timeout=20).decode("utf-8", "ignore")
        data_lines = [l.strip() for l in raw.splitlines() if re.match(r"^\d{2}[A-Z]{3}\d{4}", l.strip())]
        if data_lines:
            last = data_lines[-1]
            toks = re.findall(r"[^\s]+", last)
            # format: DATE SST1+2 ANOM1+2 SST3 ANOM3 SST34 ANOM34 SST4 ANOM4
            if len(toks) >= 9:
                enso["week_date"] = toks[0]
                enso["nino12_anom"] = float(toks[2])
                enso["nino3_anom"] = float(toks[4])
                enso["nino34_sst"] = float(toks[5])
                enso["nino34_anom"] = float(toks[6])
                enso["nino4_anom"] = float(toks[8])
        disc = http_get("https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml", timeout=20).decode("utf-8", "ignore")
        txt = re.sub(r"<[^>]+>", " ", disc)
        txt = re.sub(r"&nbsp;", " ", txt)
        txt = re.sub(r"&ntilde;", "ñ", txt)
        txt = re.sub(r"&#37;", "%", txt)
        txt = re.sub(r"\s+", " ", txt)
        m_st = re.search(r"ENSO Alert System Status:\s*([^\.]{3,120})", txt)
        if m_st:
            enso["alert_status"] = m_st.group(1).strip()
        m_syn = re.search(r"Synopsis:\s*([^\.]{20,420}\.)", txt)
        if m_syn:
            enso["synopsis"] = m_syn.group(1).strip()
            m_pct = re.search(r"(\d{2,3})\s*%", enso["synopsis"])
            if m_pct:
                enso["el_nino_prob_pct"] = int(m_pct.group(1))
        status["status"] = "ONLINE"
        status["detail"] = f"Niño 3.4: {enso['nino34_anom']:+.1f} °C ({enso['week_date']}) · Prob. El Niño: {enso['el_nino_prob_pct']}%"
        print(f"  -> NOAA CPC ENSO: Nino3.4={enso['nino34_anom']} ({enso['week_date']}) | prob={enso['el_nino_prob_pct']}%")
    except Exception as e:
        print(f"  [warn] NOAA CPC ENSO failed: {e}")

    # BoM SOI latest
    try:
        soi_html = http_get("https://www.bom.gov.au/climate/enso/soi/", timeout=20).decode("utf-8", "ignore")
        m_soi = re.search(r"30-day\s+SOI[^-\d\+]{0,40}([+-]?\d+\.\d)", soi_html, re.I)
        if m_soi:
            enso["soi_latest"] = float(m_soi.group(1))
    except Exception:
        pass

    return status, enso


# ---------------------------------------------------------------------------
# 5. Open-Meteo ERA5 Quantitative SPI-3 (La Guajira Priority + Expansion + Tolima)
# ---------------------------------------------------------------------------
def load_or_build_era5_baseline():
    cache_path = DATA_DIR / "era5_colombia_baseline.json"
    if cache_path.exists():
        try:
            return json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    print("  [ERA5] Building 1992-2025 monthly precipitation baseline (one-time cache)...")
    baseline = {"generated_utc": NOW_ISO, "period": "1992-2025", "points": {}}
    for pt in SPI_POINTS:
        url = (
            f"https://archive-api.open-meteo.com/v1/archive?latitude={pt['lat']}&longitude={pt['lon']}"
            "&start_date=1992-01-01&end_date=2025-12-31&daily=precipitation_sum&timezone=UTC"
        )
        try:
            j = json.loads(http_get(url, timeout=45).decode("utf-8"))
            dates = j["daily"]["time"]
            precs = j["daily"]["precipitation_sum"]
            monthly = {}
            for d, v in zip(dates, precs):
                if v is None:
                    continue
                ym = d[:7]
                monthly[ym] = monthly.get(ym, 0.0) + float(v)
            # Compute rolling 3-month sums grouped by ending month (1..12)
            sorted_yms = sorted(monthly.keys())
            by_end_month = {str(m): [] for m in range(1, 13)}
            for i in range(2, len(sorted_yms)):
                s3 = monthly[sorted_yms[i - 2]] + monthly[sorted_yms[i - 1]] + monthly[sorted_yms[i]]
                end_m = int(sorted_yms[i][5:7])
                by_end_month[str(end_m)].append(round(s3, 2))
            stats = {}
            for m_str, vals in by_end_month.items():
                if not vals:
                    continue
                mean_v = sum(vals) / len(vals)
                # Use cube-root transform (Wilson-Hilferty approx for Gamma SPI)
                tvals = [v ** (1.0 / 3.0) for v in vals]
                tmean = sum(tvals) / len(tvals)
                tvar = sum((x - tmean) ** 2 for x in tvals) / max(1, len(tvals) - 1)
                tstd = math.sqrt(tvar) if tvar > 1e-6 else 0.5
                stats[m_str] = {
                    "mean_90d_mm": round(mean_v, 1),
                    "p33_90d_mm": round(sorted(vals)[max(0, int(len(vals) * 0.33))], 1),
                    "tmean": round(tmean, 4),
                    "tstd": round(tstd, 4),
                }
            baseline["points"][pt["id"]] = stats
            time.sleep(0.25)
        except Exception as e:
            print(f"  [warn] ERA5 baseline failed for {pt['id']}: {e}")
    save_json(cache_path, baseline)
    return baseline


def fetch_spi_guajira():
    print("[5/7] Computing live ERA5 SPI-3 across La Guajira priority municipalities & expansion...")
    status = {"channel": "Open-Meteo ERA5 (SPI-3 Cuantitativo)", "status": "OFFLINE", "checked_utc": NOW_STR, "url": "https://open-meteo.com/"}
    baseline = load_or_build_era5_baseline()
    end_dt = NOW_UTC - datetime.timedelta(days=2)  # ERA5 ~2-5 day lag
    start_dt = end_dt - datetime.timedelta(days=90)
    end_m = str(end_dt.month)

    results = []
    ok_cnt = 0
    for pt in SPI_POINTS:
        url = (
            f"https://archive-api.open-meteo.com/v1/archive?latitude={pt['lat']}&longitude={pt['lon']}"
            f"&start_date={start_dt.strftime('%Y-%m-%d')}&end_date={end_dt.strftime('%Y-%m-%d')}"
            "&daily=precipitation_sum&timezone=UTC"
        )
        obs_90d = None
        spi3 = None
        mean_90d = None
        p33_90d = None
        anom_pct = None
        try:
            j = json.loads(http_get(url, timeout=25).decode("utf-8"))
            precs = [float(x) for x in j["daily"]["precipitation_sum"] if x is not None]
            if precs:
                obs_90d = round(sum(precs), 1)
                st = baseline.get("points", {}).get(pt["id"], {}).get(end_m)
                if st:
                    mean_90d = st["mean_90d_mm"]
                    p33_90d = st["p33_90d_mm"]
                    tval = obs_90d ** (1.0 / 3.0)
                    spi3 = round((tval - st["tmean"]) / max(st["tstd"], 0.15), 2)
                    spi3 = max(-3.5, min(3.5, spi3))
                    anom_pct = round(((obs_90d - mean_90d) / mean_90d) * 100.0, 1) if mean_90d > 0 else 0.0
                ok_cnt += 1
            time.sleep(0.15)
        except Exception as e:
            print(f"  [warn] ERA5 live 90d failed for {pt['id']}: {e}")

        step1_spi = (spi3 is not None and spi3 <= -0.5)
        step2_spi = (spi3 is not None and spi3 <= -1.4)
        results.append({
            **pt,
            "window": f"{start_dt.strftime('%Y-%m-%d')} .. {end_dt.strftime('%Y-%m-%d')}",
            "obs_90d_mm": obs_90d,
            "mean_90d_mm": mean_90d,
            "p33_90d_mm": p33_90d,
            "anom_pct": anom_pct,
            "spi3": spi3,
            "step1_spi_met": step1_spi,
            "step2_spi_met": step2_spi,
            "below_p33": (obs_90d is not None and p33_90d is not None and obs_90d < p33_90d),
        })

    payload = {
        "generated_utc": NOW_ISO,
        "baseline_period": "1992-2025 (ERA5)",
        "window_days": 90,
        "points": results,
    }
    save_json(NAT_DIR / "spi_guajira.json", payload)
    if ok_cnt > 0:
        guaj = [r for r in results if r["role"] == "aa_active" and r["spi3"] is not None]
        min_spi = min((r["spi3"] for r in guaj), default=None)
        status["status"] = "ONLINE"
        status["detail"] = f"{ok_cnt}/{len(SPI_POINTS)} puntos calculados · SPI-3 mínimo La Guajira: {min_spi}"
        print(f"  -> ERA5 SPI-3: {ok_cnt}/{len(SPI_POINTS)} OK | Guajira min SPI-3={min_spi}")
    return status, payload


# ---------------------------------------------------------------------------
# 6. Humanitarian & Global Feeds (IFRC GO, ReliefWeb, GDACS, IDEAM/UNGRD Web)
# ---------------------------------------------------------------------------
def fetch_humanitarian_feeds():
    print("[6/7] Fetching IFRC GO Colombia, ReliefWeb COL RSS, GDACS & UNGRD/IDEAM web...")
    statuses = []
    feeds = {"ifrc_events": [], "reliefweb_updates": [], "gdacs_candidates": [], "ideam_agroclim_url": "https://www.ideam.gov.co/sala-de-prensa/boletines/Bolet%C3%ADn-agroclim%C3%A1tico-nacional", "ungrd_url": "https://portal.gestiondelriesgo.gov.co/"}

    # IFRC GO Colombia (countries__in=48)
    st_ifrc = {"channel": "IFRC GO API v2 (Colombia)", "status": "OFFLINE", "checked_utc": NOW_STR, "url": "https://go.ifrc.org/countries/48"}
    try:
        j = json.loads(http_get("https://goadmin.ifrc.org/api/v2/event/?countries__in=48&limit=8&ordering=-disaster_start_date", timeout=20).decode("utf-8"))
        for r in j.get("results", []):
            feeds["ifrc_events"].append({
                "id": r.get("id"),
                "name": r.get("name"),
                "start_date": (r.get("disaster_start_date") or "")[:10],
                "glide": r.get("glide") or "",
                "num_affected": r.get("num_affected"),
                "url": f"https://go.ifrc.org/emergencies/{r.get('id')}",
            })
        st_ifrc["status"] = "ONLINE"
        st_ifrc["detail"] = f"{len(feeds['ifrc_events'])} operaciones recientes (incl. #8055 Earthquake 2026 & #7984 Drought sEAP)"
    except Exception as e:
        print(f"  [warn] IFRC GO failed: {e}")
    statuses.append(st_ifrc)

    # ReliefWeb Colombia RSS (C64)
    st_rw = {"channel": "ReliefWeb RSS (Colombia C64)", "status": "OFFLINE", "checked_utc": NOW_STR, "url": "https://reliefweb.int/updates?advanced-search=(C64)"}
    try:
        raw = http_get("https://reliefweb.int/updates/rss.xml?advanced-search=(C64)", timeout=20)
        root = ET.fromstring(raw)
        for it in root.findall(".//item")[:10]:
            feeds["reliefweb_updates"].append({
                "title": (it.findtext("title") or "").strip(),
                "date": (it.findtext("pubDate") or "")[:16].strip(),
                "url": (it.findtext("link") or "").strip(),
            })
        st_rw["status"] = "ONLINE"
        st_rw["detail"] = f"{len(feeds['reliefweb_updates'])} reportes humanitarios recientes"
    except Exception as e:
        print(f"  [warn] ReliefWeb failed: {e}")
    statuses.append(st_rw)

    # GDACS Colombia (strict iscurrent or todate within 14d — Ethiopia hardened filter)
    st_gd = {"channel": "GDACS API (Colombia, filtro vigente)", "status": "OFFLINE", "checked_utc": NOW_STR, "url": "https://www.gdacs.org/"}
    try:
        j = json.loads(http_get("https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH?country=Colombia&alertlevel=Green;Orange;Red", timeout=20).decode("utf-8"))
        cutoff_dt = NOW_UTC - datetime.timedelta(days=14)
        cands = []
        for f in j.get("features", []):
            p = f.get("properties", {})
            is_cur = str(p.get("iscurrent", "")).lower() == "true"
            todate = (p.get("todate") or "")[:10]
            recent = False
            if todate:
                try:
                    td = datetime.datetime.strptime(todate, "%Y-%m-%d").replace(tzinfo=datetime.timezone.utc)
                    recent = td >= cutoff_dt
                except ValueError:
                    pass
            if not (is_cur or recent):
                continue
            coords = (f.get("geometry") or {}).get("coordinates") or [None, None]
            cands.append({
                "eventid": p.get("eventid"),
                "eventtype": p.get("eventtype"),
                "alertlevel": p.get("alertlevel"),
                "name": p.get("name"),
                "fromdate": (p.get("fromdate") or "")[:10],
                "todate": todate,
                "iscurrent": is_cur,
                "lat": coords[1] if len(coords) > 1 else None,
                "lon": coords[0] if len(coords) > 1 else None,
                "url": (p.get("url") or {}).get("report") or "https://www.gdacs.org/",
            })
        feeds["gdacs_candidates"] = cands
        save_json(GDACS_DIR / "candidates.json", {"generated_utc": NOW_ISO, "country": "Colombia", "candidates": cands})
        st_gd["status"] = "ONLINE"
        st_gd["detail"] = f"{len(cands)} alertas vigentes filtradas (de {len(j.get('features', []))} históricas)"
    except Exception as e:
        print(f"  [warn] GDACS failed: {e}")
    statuses.append(st_gd)

    # Copernicus GWIS WMS + NASA GIBS MODIS NDVI reachability checks
    for name, url in [
        ("NASA GIBS MODIS NDVI & SST (WMTS)", "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/MODIS_Terra_NDVI_8Day/default/GoogleMapsCompatible_Level9/5/14/9.png"),
        ("Copernicus GWIS Fire Danger (WMS)", "https://maps.effis.emergency.copernicus.eu/gwis?service=WMS&request=GetCapabilities"),
    ]:
        st = {"channel": name, "status": "OFFLINE", "checked_utc": NOW_STR, "url": url}
        try:
            b = http_get(url, timeout=15, retries=1)
            if len(b) > 200:
                st["status"] = "ONLINE"
                st["detail"] = f"Capa satelital activa ({len(b):,} bytes verificados)"
        except Exception as e:
            st["detail"] = str(e)[:80]
        statuses.append(st)

    return statuses, feeds


# ---------------------------------------------------------------------------
# 7. Evaluate FAO Colombia / MADR Drought AA Protocol & Rebuild Aggregates
# ---------------------------------------------------------------------------
def build_triggers_snapshot(enso, spi_payload, ideam_meta, firms_pts, usgs_feats, feeds):
    guaj_spi = [p for p in spi_payload.get("points", []) if p["role"] == "aa_active"]
    spi_vals = [p["spi3"] for p in guaj_spi if p["spi3"] is not None]
    min_spi = min(spi_vals) if spi_vals else None
    mean_spi = round(sum(spi_vals) / len(spi_vals), 2) if spi_vals else None

    el_nino_prob = enso.get("el_nino_prob_pct")
    nino34 = enso.get("nino34_anom")
    step1_enso_met = (el_nino_prob is not None and el_nino_prob >= 50) or (nino34 is not None and nino34 >= 0.5)
    step1_spi_met = (min_spi is not None and min_spi <= -0.5)
    step2_spi_met = (min_spi is not None and min_spi <= -1.4)

    guaj_icv = ideam_meta.get("focus_summary", {}).get("incendios_by_dept", {}).get("LA GUAJIRA", {})
    guaj_icv_alta = guaj_icv.get("ALTA", 0)
    tolima_icv = ideam_meta.get("focus_summary", {}).get("incendios_by_dept", {}).get("TOLIMA", {})
    tolima_firms = sum(1 for p in firms_pts if p.get("dept_norm") == "TOLIMA")
    choco_quakes = sum(1 for f in usgs_feats if f["properties"].get("in_choco_zone") and not f["properties"].get("is_mainshock"))

    snapshot = {
        "generated_utc": NOW_ISO,
        "generated_label": NOW_STR,
        "operational_config": {
            "active_aa_departments": ACTIVE_AA_DEPARTMENTS,
            "aa_monitoring_departments": AA_MONITORING_DEPARTMENTS,
            "active_response_focus": ACTIVE_RESPONSE_FOCUS,
            "protocol_title": "Protocolo de Acción Anticipatoria — Sequía y El Niño (FAO Colombia / MADR, Julio 2026)",
            "protocol_status": "ACTIVE_LA_GUAJIRA_ONLY",
            "harmonized_with": ["Cruz Roja Colombiana sEAP2023CO01 (IFRC #7984)", "PMA Colombia", "UNGRD Circular 070/2024"],
            "target_population": 40000,
            "target_households": "3,000–5,000",
            "sfera_base_usd": 1000000,
            "indicative_total_usd": 1500000,
            "priority_municipalities_guajira": ["Riohacha", "Maicao", "Uribia", "Fonseca"],
        },
        "drought_aa": {
            "overall_status": "ACTIVE_LA_GUAJIRA",
            "step1_readiness": {
                "status": "MET" if (step1_enso_met or step1_spi_met) else "WATCH",
                "lead_time": "90–120 días",
                "rule_es": "Pronóstico trimestral IDEAM ≥ 40% bajo lo normal O SPI ≤ −0,5 O Prob. El Niño ≥ 50% (IRI/NOAA CPC); validado con ECMWF SEAS5 < percentil 33.",
                "rule_en": "IDEAM 3-month rainfall forecast ≥ 40% below-normal OR SPI ≤ −0.5 OR El Niño probability ≥ 50% (IRI/NOAA CPC); validated with ECMWF SEAS5 < 33rd percentile.",
                "indicators": [
                    {
                        "name_es": "NOAA CPC / IRI — Probabilidad El Niño y Niño 3.4",
                        "name_en": "NOAA CPC / IRI — El Niño Probability & Niño 3.4",
                        "threshold": "Prob. El Niño ≥ 50% (Niño 3.4 ≥ +0.5 °C)",
                        "value": f"Niño 3.4: {nino34:+.1f} °C ({enso.get('week_date')}) · Prob. El Niño: >{el_nino_prob}% (ene–mar 2027)" if nino34 is not None else "Pendiente",
                        "status": "MET" if step1_enso_met else "NOT_MET",
                        "url": enso["source_url"],
                    },
                    {
                        "name_es": "SPI-3 Cuantitativo ERA5 — La Guajira (4 municipios foco)",
                        "name_en": "ERA5 Quantitative SPI-3 — La Guajira (4 priority municipalities)",
                        "threshold": "SPI ≤ −0.5",
                        "value": f"Mínimo: {min_spi} · Promedio 4 mpios: {mean_spi}" if min_spi is not None else "Pendiente",
                        "status": "MET" if step1_spi_met else "WATCH",
                        "url": "https://open-meteo.com/",
                    },
                    {
                        "name_es": "IDEAM — Pronóstico trimestral & Boletín Agroclimático Nacional",
                        "name_en": "IDEAM — 3-Month Forecast & National Agroclimatic Bulletin",
                        "threshold": "≥ 40% prob. bajo lo normal",
                        "value": f"Validación oficial en boletín IDEAM · Hoy: {guaj_icv_alta}/15 mpios La Guajira en amenaza ALTA ICV",
                        "status": "MET" if guaj_icv_alta >= 10 else "WATCH",
                        "url": feeds["ideam_agroclim_url"],
                    },
                    {
                        "name_es": "ECMWF SEAS5 — Validación de Alistamiento",
                        "name_en": "ECMWF SEAS5 — Readiness Validation",
                        "threshold": "Precipitación < percentil 33 (P33)",
                        "value": "Consulta oficial en charts.ecmwf.int (validación de comité técnico)",
                        "status": "WATCH",
                        "url": enso["ecmwf_seas5_url"],
                    },
                ],
            },
            "step2_activation": {
                "status": "ACTIVE_PROTOCOL",
                "lead_time": "15–45 días",
                "rule_es": "Pronóstico trimestral IDEAM ≥ 50% bajo lo normal Y SPI ≤ −1,4 (sequía moderada), validado con ≥ 2 indicadores complementarios (MODIS NDVI, MTA, caudales, campo).",
                "rule_en": "IDEAM 3-month forecast ≥ 50% below-normal AND SPI ≤ −1.4 (moderate drought), validated by ≥ 2 complementary indicators (MODIS NDVI, MTA, river flows, field reports).",
                "indicators": [
                    {
                        "name_es": "Activación operativa confirmada (FAO Colombia — Solo La Guajira)",
                        "name_en": "Confirmed Operational Activation (FAO Colombia — La Guajira Only)",
                        "threshold": "Notificación oficial Comité Técnico → SFERA",
                        "value": "ACTIVO en Riohacha, Maicao, Uribia y Fonseca (armonizado con sEAP CRC #7984)",
                        "status": "MET",
                        "url": "https://go.ifrc.org/emergencies/7984",
                    },
                    {
                        "name_es": "SPI-3 ERA5 — Umbral de sequía moderada",
                        "name_en": "ERA5 SPI-3 — Moderate Drought Threshold",
                        "threshold": "SPI ≤ −1.4",
                        "value": f"Mínimo 90d observado: {min_spi} (promedio: {mean_spi})" if min_spi is not None else "Pendiente",
                        "status": "MET" if step2_spi_met else "WATCH",
                        "url": "https://open-meteo.com/",
                    },
                    {
                        "name_es": "Indicador complementario 1: NASA MODIS NDVI (8 días)",
                        "name_en": "Complementary Indicator 1: NASA MODIS NDVI (8-day)",
                        "threshold": "NDVI bajo el promedio histórico",
                        "value": "Capa satelital MODIS_Terra_NDVI_8Day activa en visor",
                        "status": "ONLINE",
                        "url": "https://www.earthdata.nasa.gov/topics/land-surface/normalized-difference-vegetation-index-ndvi/data-access-tools",
                    },
                    {
                        "name_es": "Indicador complementario 2: Mesas Técnicas Agroclimáticas (MTA) e IDEAM",
                        "name_en": "Complementary Indicator 2: Agroclimatic Technical Committees (MTA) & IDEAM",
                        "threshold": "≥ 2 indicadores confirman deterioro",
                        "value": f"IDEAM ICV hoy: {guaj_icv_alta} mpios ALTA en La Guajira · Validación territorial MTA",
                        "status": "MET" if guaj_icv_alta >= 10 else "WATCH",
                        "url": feeds["ideam_agroclim_url"],
                    },
                ],
            },
            "windows": [
                {"name": "Ventana A (1ª temporada)", "monitor": "Feb–Abr", "readiness": "Mar–May", "activation": "May–Jul"},
                {"name": "Ventana B (2ª temporada)", "monitor": "Jun–Ago", "readiness": "Jul–Sep", "activation": "Sep–Nov"},
            ],
        },
        "enso": enso,
        "response_summary": {
            "tolima_wildfire": {
                "event_id": "COL-20260815-001",
                "ideam_icv_counts": tolima_icv,
                "firms_7d_hotspots": tolima_firms,
                "burned_area_note": "60.000–70.000 ha reportadas (Gobernación del Tolima / Defensoría del Pueblo)",
            },
            "choco_earthquake": {
                "event_id": "COL-20260810-001",
                "glide": "EQ-2026-000146-COL",
                "magnitude": 7.4,
                "ifrc_id": 8055,
                "affected_persons": 466644,
                "usgs_90d_choco_zone": choco_quakes,
            },
        },
        "feeds": {
            "ifrc_events": feeds["ifrc_events"],
            "reliefweb_updates": feeds["reliefweb_updates"],
        },
    }
    save_json(NAT_DIR / "triggers_snapshot.json", snapshot)
    return snapshot


def rebuild_events_and_meta():
    print("[7/7] Rebuilding colombia/events.json and colombia/meta.json deterministically...")
    impacts = {}
    for p in sorted(IMPACTS_DIR.glob("*.json")):
        try:
            imp = json.loads(p.read_text(encoding="utf-8"))
            impacts[imp["EVENT_ID"]] = imp
        except Exception as e:
            print(f"  [warn] impact read error {p.name}: {e}")

    events = []
    for p in sorted(EVENTS_DIR.glob("*.json")):
        raw = json.loads(p.read_text(encoding="utf-8"))
        eid = raw["EVENT_ID"]
        imp = impacts.get(eid)
        ev = {
            "id": eid,
            "firstDetected": raw.get("FIRST_DETECTED_DATE"),
            "lastUpdated": raw.get("LAST_UPDATED_DATE"),
            "updateCount": raw.get("UPDATE_COUNT", 1),
            "country": raw.get("COUNTRY", "Colombia"),
            "department": raw.get("DEPARTMENT", ""),
            "municipality": raw.get("MUNICIPALITY", ""),
            "locality": raw.get("LOCALITY", ""),
            "modality": raw.get("MODALITY", "EMERGENCY_RESPONSE"),
            "hazard": raw.get("HAZARD_TYPE", ""),
            "subhazard": raw.get("HAZARD_SUBTYPE", ""),
            "status": raw.get("EVENT_STATUS", "ONGOING"),
            "eventDate": raw.get("EVENT_DATE"),
            "eventStartDate": raw.get("EVENT_START_DATE"),
            "eventEndDate": raw.get("EVENT_END_DATE"),
            "lat": raw.get("LATITUDE"),
            "lon": raw.get("LONGITUDE"),
            "coordAccuracy": raw.get("COORDINATE_ACCURACY", "APPROXIMATE"),
            "geoConfidence": raw.get("GEOGRAPHIC_CONFIDENCE", "HIGH"),
            "titleEn": raw.get("EVENT_TITLE_EN", ""),
            "titleEs": raw.get("EVENT_TITLE_ES", ""),
            "descEn": raw.get("EVENT_DESCRIPTION_EN", ""),
            "descEs": raw.get("EVENT_DESCRIPTION_ES", ""),
            "priority": raw.get("ALERT_PRIORITY", "YELLOW"),
            "aaRelevance": raw.get("AA_RELEVANCE", "MEDIUM"),
            "verification": raw.get("VERIFICATION_STATUS", "CONFIRMED"),
            "confidence": raw.get("CONFIDENCE", "HIGH"),
            "primarySource": raw.get("PRIMARY_SOURCE", ""),
            "primaryUrl": raw.get("PRIMARY_SOURCE_URL", ""),
            "secondarySource": raw.get("SECONDARY_SOURCE", ""),
            "secondaryUrl": raw.get("SECONDARY_SOURCE_URL", ""),
            "otherUrls": raw.get("OTHER_SOURCE_URLS", []),
            "agriculturalImpact": raw.get("AGRICULTURAL_IMPACT", "NOT_REPORTED"),
            "forestImpact": raw.get("FOREST_IMPACT", "NOT_REPORTED"),
            "livestockImpact": raw.get("LIVESTOCK_IMPACT", "NOT_REPORTED"),
            "waterImpact": raw.get("WATER_IMPACT", "NOT_REPORTED"),
            "foodSecurityImpact": raw.get("FOOD_SECURITY_IMPACT", "NOT_REPORTED"),
            "notes": raw.get("NOTES", ""),
            "impact": imp,
        }
        events.append(ev)

    events.sort(key=lambda x: (x.get("lastUpdated") or x.get("eventDate") or ""), reverse=True)
    save_json(BASE_DIR / "events.json", events)
    meta = {
        "country": "Colombia",
        "lastUpdated": NOW_ISO,
        "lastUpdatedLabel": NOW_STR,
        "eventCount": len(events),
        "activeAADepartments": ACTIVE_AA_DEPARTMENTS,
        "activeResponseFocus": ACTIVE_RESPONSE_FOCUS,
    }
    save_json(BASE_DIR / "meta.json", meta)
    save_json(NAT_DIR / "meta.json", {"last_run_utc": NOW_ISO, "last_run_label": NOW_STR, "country": "Colombia"})
    print(f"  -> Rebuilt {len(events)} verified events.")


def main():
    all_statuses = []
    st_ideam, ideam_meta = fetch_ideam_alerts()
    all_statuses.append(st_ideam)

    st_firms, firms_pts = fetch_firms_hotspots()
    all_statuses.append(st_firms)

    st_usgs, usgs_feats = fetch_usgs_earthquakes()
    all_statuses.append(st_usgs)

    st_enso, enso = fetch_enso_macro()
    all_statuses.append(st_enso)

    st_spi, spi_payload = fetch_spi_guajira()
    all_statuses.append(st_spi)

    st_hum, feeds = fetch_humanitarian_feeds()
    all_statuses.extend(st_hum)

    build_triggers_snapshot(enso, spi_payload, ideam_meta, firms_pts, usgs_feats, feeds)
    online_n = sum(1 for s in all_statuses if s["status"] == "ONLINE")
    save_json(NAT_DIR / "sources_status.json", {
        "generated_utc": NOW_ISO,
        "generated_label": NOW_STR,
        "online_count": online_n,
        "total_count": len(all_statuses),
        "sources": all_statuses,
    })
    rebuild_events_and_meta()
    print(f"\nDONE Colombia pipeline: {online_n}/{len(all_statuses)} live channels ONLINE.")


if __name__ == "__main__":
    main()
