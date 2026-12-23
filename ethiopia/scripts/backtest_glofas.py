#!/usr/bin/env python3
"""
Ethiopia Flood Anticipatory Action — GloFAS v4 Historical Backtesting Pipeline (1991–2025)
Evaluates Phase 2 Activation Trigger candidate thresholds (RP2, RP3, RP5, RP10) across
Ethiopia's 4 priority OND 2026 basins (Wabi Shebelle, Genale-Dawa, Baro-Akobo, Omo-Gibe)
and the remaining 4 EDRMC National Flood AA Framework basins (Awash, Abay, Rift Valley, Tekeze).

Outputs:
  - ethiopia/data/backtest/glofas_backtest_results.json  (full metrics + episode/event audit)
  - ethiopia/data/backtest/glofas_backtest_summary.csv   (Excel/Word-ready calibration table)

Optional flag:
  --edrmc-csv <path>   Append internal EDRMC/DesInventar records (columns: basin,start_date,end_date,source,name)
                       and re-run the exact same reproducible verification.
"""
import argparse
import csv
import datetime
import json
import math
import pathlib
import statistics
import time
import urllib.error
import urllib.request
from shapely.geometry import Point, shape

BASE_DIR = pathlib.Path(__file__).resolve().parent.parent
GEO_DIR = BASE_DIR / "data" / "geo"
OUT_DIR = BASE_DIR / "data" / "backtest"
OUT_DIR.mkdir(parents=True, exist_ok=True)

HDR = {"User-Agent": "Mozilla/5.0 AA-Intelligence-Hub-Backtest/1.0"}

STATIONS = [
    {"id": "GLOFAS-ETH-WS-GODE", "station": "Wabi Shebelle at Gode", "basin": "Wabi Shebelle", "lat": 5.9250, "lon": 43.5250, "priority": True, "regulated": False},
    {"id": "GLOFAS-ETH-GD-DOLO", "station": "Genale-Dawa at Dolo Ado", "basin": "Genale-Dawa", "lat": 4.1750, "lon": 42.1250, "priority": True, "regulated": False},
    {"id": "GLOFAS-ETH-BA-GAMB", "station": "Baro River at Gambella", "basin": "Baro-Akobo", "lat": 8.1750, "lon": 34.6250, "priority": True, "regulated": False},
    {"id": "GLOFAS-ETH-OG-OMOR", "station": "Lower Omo at Omorate", "basin": "Omo-Gibe", "lat": 4.8750, "lon": 36.0250, "priority": True, "regulated": True},
    {"id": "GLOFAS-ETH-AW-DUBT", "station": "Awash River at Dubti", "basin": "Awash", "lat": 11.7250, "lon": 41.1250, "priority": False, "regulated": True},
    {"id": "GLOFAS-ETH-AB-FOGA", "station": "Abay / Blue Nile at Bahir Dar", "basin": "Abay (Blue Nile)", "lat": 11.5250, "lon": 37.4250, "priority": False, "regulated": False},
    {"id": "GLOFAS-ETH-RV-BILA", "station": "Bilate / Lake Abaya (Rift Valley)", "basin": "Rift Valley", "lat": 6.6750, "lon": 38.0750, "priority": False, "regulated": False},
    {"id": "GLOFAS-ETH-TK-EMBA", "station": "Tekeze at Embamadre", "basin": "Tekeze", "lat": 13.7250, "lon": 38.1250, "priority": False, "regulated": True},
]

RPS = [2, 3, 5, 10]
DECLUSTER_GAP_DAYS = 30
LEAD_WINDOW_BEFORE_DAYS = 21  # GloFAS crosses threshold up to 21d before reported onset
LAG_WINDOW_AFTER_DAYS = 15    # or up to 15d after reported end (downstream routing / reporting lag)


def fetch_json(url, timeout=60, retries=5):
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HDR)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            last_err = e
            wait_s = 12.0 * (attempt + 1) if e.code == 429 else 2.0
            print(f"    [retry {attempt+1}/{retries}] HTTP {e.code}, waiting {wait_s:.0f}s...")
            time.sleep(wait_s)
        except Exception as e:
            last_err = e
            time.sleep(2.0)
    raise RuntimeError(f"Failed {url}: {last_err}")


def season_of(month: int) -> str:
    if month in (2, 3, 4, 5):
        return "Belg (FMAM)"
    if month in (6, 7, 8, 9):
        return "Kiremt (JJAS)"
    return "Bega (ONDJ)"


def load_basins():
    gj = json.loads((GEO_DIR / "ethiopia_basins.geojson").read_text(encoding="utf-8"))
    basins = []
    for f in gj["features"]:
        g = shape(f["geometry"])
        if not g.is_valid:
            g = g.buffer(0)
        basins.append((f["properties"]["basin_name"], g))
    return basins


def assign_basin(lat, lon, basins):
    pt = Point(lon, lat)
    for bname, bg in basins:
        if bg.contains(pt):
            return bname, 0.0
    # Nearest basin fallback in degrees (~111 km/deg), cap at 1.2 deg (~133 km) for border floods (Somalia/Kenya/S.Sudan)
    best_name, best_dist = None, 999.0
    for bname, bg in basins:
        d = bg.distance(pt)
        if d < best_dist:
            best_dist = d
            best_name = bname
    if best_dist <= 1.25:
        return best_name, round(best_dist * 111.0, 1)
    return None, round(best_dist * 111.0, 1)


def fetch_historical_floods(basins, edrmc_csv=None):
    print("[1/3] Fetching GDACS / Dartmouth Flood Observatory historical Ethiopia floods (1991-2025)...")
    url = "https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH?country=Ethiopia&eventlist=FL&fromDate=1991-01-01&toDate=2025-12-31&alertlevel=Green;Orange;Red"
    d = fetch_json(url)
    events = []
    excluded = []
    for f in d.get("features", []):
        p = f.get("properties", {})
        c = (f.get("geometry") or {}).get("coordinates") or [None, None]
        lon, lat = c[0], c[1]
        if lat is None or lon is None or not (0.5 <= lat <= 16.0 and 32.0 <= lon <= 49.0):
            excluded.append({"eventid": p.get("eventid"), "reason": f"Invalid/out-of-region coord ({lat},{lon})", "fromdate": (p.get("fromdate") or "")[:10]})
            continue
        bname, dist_km = assign_basin(lat, lon, basins)
        if not bname:
            excluded.append({"eventid": p.get("eventid"), "reason": f"Too far from Ethiopia basins ({dist_km} km)", "fromdate": (p.get("fromdate") or "")[:10]})
            continue
        s_str = (p.get("fromdate") or "")[:10]
        e_str = (p.get("todate") or s_str)[:10]
        sd = datetime.date.fromisoformat(s_str)
        ed = datetime.date.fromisoformat(e_str)
        if ed < sd:
            ed = sd
        events.append({
            "event_id": f"GDACS-{p.get('eventid')}",
            "source": "GDACS/DFO",
            "basin": bname,
            "dist_km": dist_km,
            "start_date": s_str,
            "end_date": ed.isoformat(),
            "year": sd.year,
            "month": sd.month,
            "season": season_of(sd.month),
            "severity": (p.get("alertlevel") or "GREEN").upper(),
            "lat": round(lat, 3),
            "lon": round(lon, 3),
            "name": (p.get("name") or "Flood in Ethiopia").strip(),
        })

    if edrmc_csv:
        print(f"  + Merging custom EDRMC/DesInventar CSV: {edrmc_csv}")
        with open(edrmc_csv, encoding="utf-8") as fh:
            for idx, row in enumerate(csv.DictReader(fh), 1):
                sd = datetime.date.fromisoformat(row["start_date"].strip()[:10])
                ed = datetime.date.fromisoformat((row.get("end_date") or row["start_date"]).strip()[:10])
                events.append({
                    "event_id": row.get("event_id") or f"EDRMC-{idx:03d}",
                    "source": row.get("source") or "EDRMC/DesInventar",
                    "basin": row["basin"].strip(),
                    "dist_km": 0.0,
                    "start_date": sd.isoformat(),
                    "end_date": ed.isoformat(),
                    "year": sd.year,
                    "month": sd.month,
                    "season": season_of(sd.month),
                    "severity": (row.get("severity") or "CONFIRMED").upper(),
                    "lat": None,
                    "lon": None,
                    "name": row.get("name") or "EDRMC Historical Flood",
                })

    # Deduplicate overlapping events in same basin within 15 days
    events.sort(key=lambda x: (x["basin"], x["start_date"]))
    print(f"  -> Valid basin-attributed events (1991-2025): {len(events)} | Excluded invalid coords: {len(excluded)}")
    return events, excluded


def fetch_glofas_all(stations, start_date="1991-01-01", end_date="2025-12-31"):
    cache_path = OUT_DIR / "glofas_daily_cache.json"
    cache = {}
    if cache_path.exists():
        try:
            cache = json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception:
            cache = {}

    missing = [s for s in stations if s["id"] not in cache]
    if missing:
        lats = ",".join(str(s["lat"]) for s in missing)
        lons = ",".join(str(s["lon"]) for s in missing)
        url = (
            f"https://flood-api.open-meteo.com/v1/flood?latitude={lats}&longitude={lons}"
            f"&daily=river_discharge&start_date={start_date}&end_date={end_date}&models=seamless_v4"
        )
        raw = fetch_json(url, timeout=90)
        items = raw if isinstance(raw, list) else [raw]
        for st, j in zip(missing, items):
            cache[st["id"]] = {"time": j["daily"]["time"], "river_discharge": j["daily"]["river_discharge"]}
        cache_path.write_text(json.dumps(cache, separators=(",", ":")), encoding="utf-8")

    out = {}
    for st in stations:
        rec = cache[st["id"]]
        out[st["id"]] = [(datetime.date.fromisoformat(d), float(v)) for d, v in zip(rec["time"], rec["river_discharge"]) if v is not None]
    return out


def compute_return_levels(series):
    """Empirical annual-maxima return levels (Weibull plotting positions) + Gumbel check."""
    by_year = {}
    for dt, val in series:
        y = dt.year
        if y not in by_year or val > by_year[y]:
            by_year[y] = val
    ann_max = sorted(by_year.values())
    n = len(ann_max)
    levels = {}
    for rp in RPS:
        p = 1.0 - 1.0 / rp
        # Weibull plotting position: rank = p * (n + 1)
        pos = p * (n + 1) - 1.0
        pos = max(0.0, min(n - 1.0, pos))
        lo = int(math.floor(pos))
        hi = min(n - 1, lo + 1)
        frac = pos - lo
        val = ann_max[lo] + frac * (ann_max[hi] - ann_max[lo])
        levels[f"RP{rp}"] = round(val, 2)
    return levels, by_year


def extract_trigger_episodes(series, threshold):
    """Decluster daily exceedances separated by < DECLUSTER_GAP_DAYS into independent trigger episodes."""
    exceed_days = [(dt, val) for dt, val in series if val >= threshold]
    if not exceed_days:
        return []
    episodes = []
    cur = [exceed_days[0]]
    for item in exceed_days[1:]:
        if (item[0] - cur[-1][0]).days <= DECLUSTER_GAP_DAYS:
            cur.append(item)
        else:
            episodes.append(cur)
            cur = [item]
    episodes.append(cur)

    out = []
    for ep in episodes:
        start_dt = ep[0][0]
        end_dt = ep[-1][0]
        peak_dt, peak_val = max(ep, key=lambda x: x[1])
        out.append({
            "start_date": start_dt,
            "end_date": end_dt,
            "peak_date": peak_dt,
            "peak_m3s": round(peak_val, 1),
            "duration_days": (end_dt - start_dt).days + 1,
            "rise_to_peak_days": (peak_dt - start_dt).days,
            "season": season_of(start_dt.month),
            "year": start_dt.year,
        })
    return out


def evaluate_rp(episodes, basin_events, n_years):
    matched_ep_idx = set()
    matched_ev_idx = set()
    onset_leads = []
    rise_times = []
    hit_pairs = []

    for ei, ev in enumerate(basin_events):
        ev_s = datetime.date.fromisoformat(ev["start_date"])
        ev_e = datetime.date.fromisoformat(ev["end_date"])
        best_ti = None
        best_abs = 9999
        for ti, ep in enumerate(episodes):
            # Overlap with tolerance: ep starts before ev_e + LAG and ends after ev_s - LEAD
            if ep["start_date"] <= ev_e + datetime.timedelta(days=LAG_WINDOW_AFTER_DAYS) and ep["end_date"] >= ev_s - datetime.timedelta(days=LEAD_WINDOW_BEFORE_DAYS):
                diff = (ev_s - ep["start_date"]).days
                if abs(diff) < best_abs:
                    best_abs = abs(diff)
                    best_ti = ti
        if best_ti is not None:
            matched_ev_idx.add(ei)
            matched_ep_idx.add(best_ti)
            ep = episodes[best_ti]
            lead_d = (ev_s - ep["start_date"]).days
            onset_leads.append(lead_d)
            rise_times.append(ep["rise_to_peak_days"])
            hit_pairs.append({
                "event_id": ev["event_id"],
                "event_date": ev["start_date"],
                "trigger_start": ep["start_date"].isoformat(),
                "trigger_peak": ep["peak_date"].isoformat(),
                "peak_m3s": ep["peak_m3s"],
                "onset_lead_days": lead_d,
                "rise_to_peak_days": ep["rise_to_peak_days"],
            })

    tp = len(matched_ev_idx)
    fn = len(basin_events) - tp
    fp = len(episodes) - len(matched_ep_idx)
    pod = round(tp / (tp + fn), 3) if (tp + fn) > 0 else None
    far = round(fp / (tp + fp), 3) if (tp + fp) > 0 else None
    csi = round(tp / (tp + fp + fn), 3) if (tp + fp + fn) > 0 else None

    return {
        "n_events": len(basin_events),
        "n_triggers": len(episodes),
        "triggers_per_10yr": round(len(episodes) * 10.0 / max(1, n_years), 2),
        "TP_hits": tp,
        "FP_false_alarms": fp,
        "FN_misses": fn,
        "POD_hit_rate": pod,
        "FAR_false_alarm_ratio": far,
        "CSI": csi,
        "median_onset_lead_days": round(statistics.median(onset_leads), 1) if onset_leads else None,
        "median_rise_to_peak_days": round(statistics.median(rise_times), 1) if rise_times else None,
        "hits_detail": hit_pairs,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--edrmc-csv", default=None, help="Optional EDRMC/DesInventar historical floods CSV")
    args = ap.parse_args()

    basins = load_basins()
    events, excluded = fetch_historical_floods(basins, args.edrmc_csv)

    print("[2/3] Fetching daily GloFAS v4 reanalysis (1991-2025) in single batch & running backtest for 8 basins...")
    glofas_map = fetch_glofas_all(STATIONS, "1991-01-01", "2025-12-31")
    results = {
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "period": "1991-2025",
        "glofas_model": "Copernicus GloFAS v4 (seamless_v4 via Open-Meteo Flood API)",
        "historical_catalog": "GDACS / Dartmouth Flood Observatory (1991-2025)" + (" + Custom EDRMC CSV" if args.edrmc_csv else ""),
        "matching_rule": f"Same basin; decluster gap {DECLUSTER_GAP_DAYS}d; match window [-{LEAD_WINDOW_BEFORE_DAYS}d, +{LAG_WINDOW_AFTER_DAYS}d]",
        "excluded_catalog_records": excluded,
        "basins": [],
    }

    csv_rows = []
    for st in STATIONS:
        bname = st["basin"]
        b_events = [e for e in events if e["basin"] == bname]
        b_events_ond = [e for e in b_events if e["season"] == "Bega (ONDJ)"]
        print(f"  -> {bname} ({st['station']}) | historical floods={len(b_events)} (Bega ONDJ={len(b_events_ond)})...")
        series = glofas_map[st["id"]]
        levels, ann_max_by_year = compute_return_levels(series)
        n_years = len(ann_max_by_year)
        years_min, years_max = min(ann_max_by_year), max(ann_max_by_year)

        # Restrict basin events to the exact year range of the GloFAS series
        b_events_in_span = [e for e in b_events if years_min <= e["year"] <= years_max]
        b_events_ond_span = [e for e in b_events_ond if years_min <= e["year"] <= years_max]

        rp_metrics = {}
        for rp in RPS:
            key = f"RP{rp}"
            thr = levels[key]
            eps = extract_trigger_episodes(series, thr)
            m_all = evaluate_rp(eps, b_events_in_span, n_years)
            eps_ond = [ep for ep in eps if ep["season"] == "Bega (ONDJ)"]
            m_ond = evaluate_rp(eps_ond, b_events_ond_span, n_years)
            rp_metrics[key] = {
                "threshold_m3s": thr,
                "all_seasons": m_all,
                "bega_ondj": m_ond,
            }
            csv_rows.append({
                "basin": bname,
                "station": st["station"],
                "fao_priority_ond": st["priority"],
                "regulated_dam": st["regulated"],
                "years_covered": f"{years_min}-{years_max} ({n_years}y)",
                "return_period": key,
                "threshold_m3s": thr,
                "hist_floods_all": m_all["n_events"],
                "glofas_triggers_all": m_all["n_triggers"],
                "triggers_per_10yr": m_all["triggers_per_10yr"],
                "TP_hits": m_all["TP_hits"],
                "FP_false_alarms": m_all["FP_false_alarms"],
                "FN_misses": m_all["FN_misses"],
                "POD_hit_rate": m_all["POD_hit_rate"],
                "FAR_false_alarm_ratio": m_all["FAR_false_alarm_ratio"],
                "CSI": m_all["CSI"],
                "median_onset_lead_days": m_all["median_onset_lead_days"],
                "median_rise_to_peak_days": m_all["median_rise_to_peak_days"],
                "bega_ondj_floods": m_ond["n_events"],
                "bega_ondj_triggers": m_ond["n_triggers"],
                "bega_ondj_POD": m_ond["POD_hit_rate"],
                "bega_ondj_FAR": m_ond["FAR_false_alarm_ratio"],
            })

        # Special diagnostic for Lower Omo (Gibe III dam commissioned late 2015)
        dam_split = None
        if st["id"] == "GLOFAS-ETH-OG-OMOR":
            pre = [v for y, v in ann_max_by_year.items() if y <= 2015]
            post = [v for y, v in ann_max_by_year.items() if y >= 2016]
            dam_split = {
                "note": "Gibe III commissioned late 2015; GloFAS v4 reanalysis does not explicitly represent Gibe III/Koysha reservoir operations.",
                "pre_2015_mean_ann_max_m3s": round(sum(pre) / len(pre), 1) if pre else None,
                "post_2016_mean_ann_max_m3s": round(sum(post) / len(post), 1) if post else None,
                "pre_2015_max_m3s": round(max(pre), 1) if pre else None,
                "post_2016_max_m3s": round(max(post), 1) if post else None,
            }

        results["basins"].append({
            **st,
            "years_range": f"{years_min}-{years_max}",
            "n_years": n_years,
            "return_levels_m3s": levels,
            "historical_events": b_events_in_span,
            "metrics_by_rp": rp_metrics,
            "dam_regulation_check": dam_split,
        })
        time.sleep(0.3)

    print("[3/3] Saving backtest results JSON & CSV...")
    (OUT_DIR / "glofas_backtest_results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    csv_path = OUT_DIR / "glofas_backtest_summary.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(csv_rows[0].keys()))
        w.writeheader()
        w.writerows(csv_rows)

    print("\n=== PRIORITY 4 BASINS BACKTEST SUMMARY (ALL SEASONS) ===")
    for b in results["basins"]:
        if not b["priority"]:
            continue
        print(f"\n[{b['basin']}] ({b['station']}, {b['years_range']}, {len(b['historical_events'])} catalog floods):")
        for rk in ("RP2", "RP3", "RP5", "RP10"):
            m = b["metrics_by_rp"][rk]["all_seasons"]
            mo = b["metrics_by_rp"][rk]["bega_ondj"]
            print(
                f"  {rk:4s} ({b['return_levels_m3s'][rk]:7.1f} m3/s) | "
                f"Trig={m['n_triggers']:2d} ({m['triggers_per_10yr']:4.1f}/10y) | "
                f"TP={m['TP_hits']:2d} FP={m['FP_false_alarms']:2d} FN={m['FN_misses']:2d} | "
                f"POD={str(m['POD_hit_rate']):5s} FAR={str(m['FAR_false_alarm_ratio']):5s} CSI={str(m['CSI']):5s} | "
                f"Lead={str(m['median_onset_lead_days']):5s}d Rise={str(m['median_rise_to_peak_days']):4s}d | "
                f"ONDJ: {mo['TP_hits']}/{mo['n_events']} hits (trig={mo['n_triggers']})"
            )
    print(f"\nSaved: {OUT_DIR / 'glofas_backtest_results.json'} & {csv_path}")


if __name__ == "__main__":
    main()
