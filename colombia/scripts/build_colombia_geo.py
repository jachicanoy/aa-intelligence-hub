"""
Build compact, simplified Colombia official boundaries (ADM0, ADM1, ADM2)
from geoBoundaries Open Data + spatial parent assignment for 100% deterministic
join with IDEAM municipal early warning CSVs (amenaza_icv.csv / amenaza_idd.csv).

Following fuentes-oficiales-pipeline skill:
  - WGS84 (EPSG:4326), [lon, lat]
  - Simplify ~500m (0.0045 deg), round coordinates to 4 decimal places
"""
import json
import pathlib
import unicodedata
import urllib.request
from shapely.geometry import shape, mapping
from shapely.ops import unary_union

HDR = {"User-Agent": "aa-intelligence-hub/1.0"}
OUT_DIR = pathlib.Path(__file__).resolve().parent.parent / "data" / "geo"
OUT_DIR.mkdir(parents=True, exist_ok=True)

AA_ACTIVE_DEPS = {"LA GUAJIRA"}
AA_EXPANSION_DEPS = {"CESAR", "MAGDALENA", "ATLANTICO"}
RESPONSE_FIRE_DEPS = {"TOLIMA"}
RESPONSE_EQ_DEPS = {"CHOCO"}
GUAJIRA_PRIORITY_MPIOS = {"RIOHACHA", "MAICAO", "URIBIA", "FONSECA"}


def norm(s: str) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = s.upper().strip()
    for a, b in [
        ("BOGOTA, D.C.", "BOGOTA"),
        ("DISTRITO CAPITAL DE BOGOTA", "BOGOTA"),
        ("ARCHIPIELAGO DE SAN ANDRES, PROVIDENCIA Y SANTA CATALINA", "SAN ANDRES"),
        ("SAN ANDRES, PROVIDENCIA Y SANTA CATALINA", "SAN ANDRES"),
        ("GUAJIRA", "LA GUAJIRA"),
        ("LA LA GUAJIRA", "LA GUAJIRA"),
        ("NORTE DE SANTANDER", "NORTE DE SANTANDER"),
        ("VALLE DEL CAUCA", "VALLE DEL CAUCA"),
    ]:
        if s == a:
            s = b
    return " ".join(s.split())


def fetch_json(url: str, timeout: int = 60):
    req = urllib.request.Request(url, headers=HDR)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def round_coords(obj, prec=4):
    if isinstance(obj, float):
        return round(obj, prec)
    if isinstance(obj, list):
        return [round_coords(x, prec) for x in obj]
    if isinstance(obj, dict):
        return {k: round_coords(v, prec) for k, v in obj.items()}
    return obj


def clean_geom(g, tol=0.0045):
    if not g.is_valid:
        g = g.buffer(0)
    gs = g.simplify(tol, preserve_topology=True)
    if gs.is_empty:
        gs = g
    return round_coords(mapping(gs), 4)


def main():
    print("Fetching geoBoundaries COL ADM1...")
    m1 = fetch_json("https://www.geoboundaries.org/api/current/gbOpen/COL/ADM1/")
    adm1_raw = fetch_json(m1["simplifiedGeometryGeoJSON"])

    adm1_feats = []
    adm1_shapes = []
    for f in adm1_raw["features"]:
        name = (f["properties"].get("shapeName") or "").strip()
        dn = norm(name)
        g = shape(f["geometry"])
        if not g.is_valid:
            g = g.buffer(0)
        adm1_shapes.append((name, dn, g))
        role = "monitoring"
        if dn in AA_ACTIVE_DEPS:
            role = "aa_active"
        elif dn in AA_EXPANSION_DEPS:
            role = "aa_expansion"
        elif dn in RESPONSE_FIRE_DEPS:
            role = "response_fire"
        elif dn in RESPONSE_EQ_DEPS:
            role = "response_eq"
        pt = g.representative_point()
        adm1_feats.append({
            "type": "Feature",
            "properties": {
                "name": name,
                "dept_norm": dn,
                "role": role,
                "lat": round(pt.y, 4),
                "lon": round(pt.x, 4),
            },
            "geometry": clean_geom(g, tol=0.005),
        })

    # ADM0 national boundary via union of ADM1
    print("Building ADM0 national boundary...")
    col_union = unary_union([g for _, _, g in adm1_shapes])
    adm0_fc = {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "properties": {"country": "Colombia", "iso3": "COL"},
            "geometry": clean_geom(col_union, tol=0.008),
        }],
    }
    (OUT_DIR / "colombia_boundary.geojson").write_text(
        json.dumps(adm0_fc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    (OUT_DIR / "colombia_departamentos.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": adm1_feats}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"  -> ADM1 saved: {len(adm1_feats)} departments")

    print("Fetching geoBoundaries COL ADM2 (1,122 municipalities)...")
    m2 = fetch_json("https://www.geoboundaries.org/api/current/gbOpen/COL/ADM2/")
    adm2_raw = fetch_json(m2["simplifiedGeometryGeoJSON"])

    adm2_feats = []
    guajira_feats = []
    for f in adm2_raw["features"]:
        mname = (f["properties"].get("shapeName") or "").strip()
        g = shape(f["geometry"])
        if not g.is_valid:
            g = g.buffer(0)
        pt = g.representative_point()
        parent_name = ""
        parent_norm = ""
        for aname, adn, ag in adm1_shapes:
            if ag.contains(pt):
                parent_name, parent_norm = aname, adn
                break
        if not parent_name:
            # Nearest ADM1 fallback for tiny islands/border slivers
            best = min(adm1_shapes, key=lambda x: x[2].distance(pt))
            parent_name, parent_norm = best[0], best[1]

        mn = norm(mname)
        props = {
            "municipio": mname,
            "mpio_norm": mn,
            "departamento": parent_name,
            "dept_norm": parent_norm,
            "key": f"{parent_norm}|{mn}",
            "lat": round(pt.y, 4),
            "lon": round(pt.x, 4),
        }
        feat = {
            "type": "Feature",
            "properties": props,
            "geometry": clean_geom(g, tol=0.0045),
        }
        adm2_feats.append(feat)
        if parent_norm == "LA GUAJIRA":
            gprops = dict(props)
            gprops["aa_priority"] = mn in GUAJIRA_PRIORITY_MPIOS
            guajira_feats.append({
                "type": "Feature",
                "properties": gprops,
                "geometry": clean_geom(g, tol=0.002),
            })

    (OUT_DIR / "colombia_municipios.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": adm2_feats}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    (OUT_DIR / "guajira_municipios.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": guajira_feats}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    for fn in ("colombia_boundary.geojson", "colombia_departamentos.geojson", "colombia_municipios.geojson", "guajira_municipios.geojson"):
        sz = (OUT_DIR / fn).stat().st_size / 1024
        print(f"  -> {fn}: {sz:.1f} KB")
    print(f"  -> ADM2 total: {len(adm2_feats)}, La Guajira: {len(guajira_feats)} (priority={sum(1 for f in guajira_feats if f['properties']['aa_priority'])})")


if __name__ == "__main__":
    main()
