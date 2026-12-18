#!/usr/bin/env python3
"""
Valida Events/*.json e Impacts/*.json contra el esquema oficial de Etiopía (references/).
Uso:
  python validar_eventos.py --repo <ruta_repo> [--solo-modificados]
Sale con código 1 si hay errores (para usarlo en CI o antes de un commit).
Solo biblioteca estándar.
"""
import argparse, glob, json, os, re, subprocess, sys

AQUI = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(os.path.dirname(AQUI), "references")
ID_RE = re.compile(r"^ETH-\d{8}-\d{3}$")
FECHA_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def cargar(n):
    with open(os.path.join(REF, n), encoding="utf-8") as f:
        return json.load(f)


def validar_evento(path, sch, errs):
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception as e:
        errs.append(f"{path}: JSON inválido ({e})")
        return
    orden = sch["x-key-order"]
    if list(d.keys()) != orden:
        faltan = [k for k in orden if k not in d]
        sobran = [k for k in d if k not in orden]
        errs.append(f"{path}: claves/orden incorrectos; faltan={faltan} sobran={sobran}")
    eid = d.get("EVENT_ID", "")
    if not ID_RE.match(str(eid)) or os.path.basename(path) != f"{eid}.json":
        errs.append(f"{path}: EVENT_ID '{eid}' inválido (formato ETH-YYYYMMDD-NNN) o no coincide con archivo")
    for k in ("FIRST_DETECTED_DATE", "LAST_UPDATED_DATE"):
        if not FECHA_RE.match(str(d.get(k, ""))):
            errs.append(f"{path}: {k} debe ser YYYY-MM-DD")
    if str(d.get("FIRST_DETECTED_DATE", "")).replace("-", "") != str(eid)[4:12]:
        errs.append(f"{path}: FIRST_DETECTED_DATE no coincide con la fecha del ID")
    for k, spec in sch["properties"].items():
        if "enum" in spec and d.get(k) not in spec["enum"]:
            errs.append(f"{path}: {k}='{d.get(k)}' fuera de dominio {spec['enum']}")
    # Coordenadas WGS84 dentro de Etiopía [3.0..15.5, 32.5..48.5] o null
    for k, lo, hi in (("LATITUDE", 3.0, 15.5), ("LONGITUDE", 32.5, 48.5)):
        v = d.get(k)
        if v in (None, "", "NULL"):
            continue
        try:
            ok = lo <= float(v) <= hi
        except (TypeError, ValueError):
            ok = False
        if not ok:
            errs.append(f"{path}: {k}='{v}' debe ser numérico WGS84 dentro de Etiopía [{lo},{hi}] o null")
    if not str(d.get("UPDATE_COUNT", "")).isdigit():
        errs.append(f"{path}: UPDATE_COUNT debe ser entero >= 0")
    for k in ("PRIMARY_SOURCE_URL", "SECONDARY_SOURCE_URL", "GDACS_URL", "RELIEFWEB_URL"):
        v = str(d.get(k) or "")
        if v and v not in ("UNAVAILABLE", "NOT_REPORTED") and not v.startswith("http"):
            errs.append(f"{path}: {k} debe ser URL directa (http/https) o UNAVAILABLE")


def validar_impacto(path, sch, ids, errs):
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception as e:
        errs.append(f"{path}: JSON inválido ({e})")
        return
    if list(d.keys()) != sch["x-key-order"]:
        errs.append(f"{path}: deben ser exactamente 12 claves en orden {sch['x-key-order']}")
    eid = d.get("EVENT_ID")
    if os.path.basename(path) != f"{eid}.json" or eid not in ids:
        errs.append(f"{path}: EVENT_ID no coincide con el archivo o no existe en Events/")
    for k in sch["x-key-order"][2:8]:
        v = d.get(k)
        if v is not None and (not isinstance(v, int) or isinstance(v, bool) or v < 0):
            errs.append(f"{path}: {k} debe ser entero >= 0 o null")
    if d.get("SCOPE") not in ("PARTIAL", "CONSOLIDATED"):
        errs.append(f"{path}: SCOPE debe ser PARTIAL o CONSOLIDATED")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--solo-modificados", action="store_true")
    a = ap.parse_args()
    ev_sch, im_sch = cargar("schema_evento.json"), cargar("schema_impactos.json")
    ev = sorted(glob.glob(os.path.join(a.repo, "Events", "*.json")))
    im = sorted(glob.glob(os.path.join(a.repo, "Impacts", "*.json")))
    ids = {os.path.basename(p)[:-5] for p in ev}
    if a.solo_modificados:
        out = subprocess.run(["git", "-C", a.repo, "status", "--porcelain"], capture_output=True, text=True).stdout
        mod = {os.path.join(a.repo, l[3:].strip()) for l in out.splitlines()}
        ev = [p for p in ev if p in mod]
        im = [p for p in im if p in mod]
    errs = []
    for p in ev:
        validar_evento(p, ev_sch, errs)
    for p in im:
        validar_impacto(p, im_sch, ids, errs)
    for e in errs:
        print("ERROR", e)
    print(f"Revisados: {len(ev)} eventos, {len(im)} impactos. Errores: {len(errs)}")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
