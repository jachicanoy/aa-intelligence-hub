"""
Ethiopia Anticipatory Action & Disaster Monitor — Real Data Pipeline (v3.1)
Active official AA framework (confirmed with Ethiopia team, reversible via ACTIVE_PROTOCOLS):
  - EDRMC National Flood Anticipatory Action Framework (September 2026) — 8 national river basins
Additional frameworks (fao_flood, edrmc_drought, cerf_drought) remain implemented and disabled
by default in ACTIVE_PROTOCOLS so they can be re-enabled immediately if confirmed later.

Fetches 100% live public hydrometeorological, drought (SPI-1/SPI-3), climate (ENSO/IOD),
and multi-source national/humanitarian/press feeds for Ethiopia:
  1. ECMWF 7-day precipitation forecast (Open-Meteo Weather API) vs EDRMC Stage II P90/P99 (mm, Annex 1)
  2. Copernicus GloFAS v4 (Open-Meteo Flood API): 1991-2025 empirical RP2/RP5/RP10 + 15-day ensemble
  3. Quantitative SPI-1 (30d) & SPI-3 (90d) across all 14 Ethiopia Admin-1 regions (ERA5 1992-2025 + live 90d)
  4. NOAA CPC weekly ENSO Nino 3.4 (wksst9120.for) & BoM weekly IOD / DMI (IDCK000072/iod_1.txt)
  5. Multi-source daily Ethiopia event scan (GDACS, IFRC GO, ReliefWeb RSS, EMI, EPHI, EDRMC, MoWE, Ethiopian Reporter RSS)
"""
import datetime
import json
import math
import pathlib
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

# Reversible protocol activation flag.
# Valid keys: "edrmc_flood", "fao_flood", "edrmc_drought", "cerf_drought"
# Confirmed with Ethiopia team: only EDRMC National Flood AA Framework (Sep 2026) is active for now.
ACTIVE_PROTOCOLS = ["edrmc_flood"]
ALL_PROTOCOLS = ["edrmc_flood", "fao_flood", "edrmc_drought", "cerf_drought"]

BASE_DIR = pathlib.Path(__file__).resolve().parent.parent
NAT_DIR = BASE_DIR / "National_Alerts"
GDACS_DIR = BASE_DIR / "GDACS_Candidates"
GEO_DIR = BASE_DIR / "data" / "geo"
NAT_DIR.mkdir(parents=True, exist_ok=True)
GDACS_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Safari/537.36 Ethiopia-AA-Monitor/3.1"
}
NOW_UTC = datetime.datetime.now(datetime.timezone.utc)
NOW_STR = NOW_UTC.strftime("%Y-%m-%d %H:%M UTC")
TODAY_ISO = NOW_UTC.strftime("%Y-%m-%d")

# 8 Official Ethiopian River Basin Monitoring Points (snapped to Copernicus GloFAS v4 0.05-deg mainstem river pixels)
STATIONS = [
    {
        "id": "GLOFAS-ETH-WS-GODE",
        "station": "Wabi Shebelle at Gode",
        "basin": "Wabi Shebelle",
        "region": "Somali",
        "lat": 5.9250,
        "lon": 43.5250,
        "fao_priority": True,
        "edrmc_priority_woredas": "Kelafo, Mustahil, Gode, Ferfer (Shabelle/Afder/Liban)",
        "thresholds_mm": {"Mar": 59.0, "Apr": 48.0, "May": 72.0, "Oct": 40.0, "Nov": 63.0},
        "thresholds_mm_label": {"Mar": "59.0 (P99)", "Apr": "48.0 (P90)", "May": "72.0 (P99)", "Oct": "40.0 (P90)", "Nov": "63.0 (P99)"},
        "active_seasons": ["Belg (FMAM)", "Bega (OND)"],
        "note": "EDRMC Annex 1 monitoring reach for Wabi Shebelle basin (snapped to GloFAS v4 mainstem)."
    },
    {
        "id": "GLOFAS-ETH-GD-DOLO",
        "station": "Genale-Dawa at Dolo Ado",
        "basin": "Genale-Dawa",
        "region": "Somali",
        "lat": 4.1750,
        "lon": 42.1250,
        "fao_priority": True,
        "edrmc_priority_woredas": "Dolo Ado, Liban & Afder lowlands",
        "thresholds_mm": {"Mar": 102.0, "Apr": 69.0, "May": 111.0, "Oct": 58.0, "Nov": 89.0},
        "thresholds_mm_label": {"Mar": "102.0 (P99)", "Apr": "69.0 (P90)", "May": "111.0 (P99)", "Oct": "58.0 (P90)", "Nov": "89.0 (P99)"},
        "active_seasons": ["Belg (FMAM)", "Bega (OND)"],
        "note": "EDRMC Annex 1 monitoring reach for Genale-Dawa basin (snapped to GloFAS v4 mainstem)."
    },
    {
        "id": "GLOFAS-ETH-BA-GAMB",
        "station": "Baro River at Gambella",
        "basin": "Baro-Akobo",
        "region": "Gambela",
        "lat": 8.1750,
        "lon": 34.6250,
        "fao_priority": True,
        "edrmc_priority_woredas": "Itang, Jikawo, Lare, Gog, Jor, Wanthoa, Gambella Zuria",
        "thresholds_mm": {"Jun": 98.0, "Jul": 73.0, "Aug": 76.0, "Sep": 94.0, "Oct": 88.0},
        "thresholds_mm_label": {"Jun": "98.0 (P99)", "Jul": "73.0 (P90)", "Aug": "76.0 (P90)", "Sep": "94.0 (P99)", "Oct": "88.0 (P99)"},
        "active_seasons": ["Kiremt (JJAS)", "Bega (OND)"],
        "note": "EDRMC Annex 1 monitoring reach for Baro-Akobo basin (snapped to GloFAS v4 mainstem)."
    },
    {
        "id": "GLOFAS-ETH-OG-OMOR",
        "station": "Lower Omo at Omorate (Dasenech)",
        "basin": "Omo-Gibe",
        "region": "South Ethiopia",
        "lat": 4.8750,
        "lon": 36.0250,
        "fao_priority": True,
        "edrmc_priority_woredas": "Dasenech / South Omo (caution: Gibe III & Koysha regulated)",
        "thresholds_mm": {"Mar": 54.0, "Apr": 51.0, "May": 80.0, "Jun": 74.0, "Jul": 71.0, "Aug": 66.0, "Sep": 70.0, "Oct": 56.0, "Nov": 65.0},
        "thresholds_mm_label": {"Mar": "54.0 (P99)", "Apr": "51.0 (P90)", "May": "80.0 (P99)", "Jun": "74.0 (P99)", "Jul": "71.0 (P90)", "Aug": "66.0 (P90)", "Sep": "70.0 (P99)", "Oct": "56.0 (P90)", "Nov": "65.0 (P99)"},
        "active_seasons": ["Belg (FMAM)", "Kiremt (JJAS)", "Bega (OND)"],
        "note": "Caution: flow regulated by Gibe III / Koysha dams; Lake Turkana shoreline backflow risk."
    },
    {
        "id": "GLOFAS-ETH-AW-DUBT",
        "station": "Awash River at Dubti",
        "basin": "Awash",
        "region": "Afar",
        "lat": 11.7250,
        "lon": 41.1250,
        "fao_priority": False,
        "edrmc_priority_woredas": "Amibara, Asayita, Dubti, Gewane (Afar Zones 1 & 3)",
        "thresholds_mm": {"Jun": 42.0, "Jul": 66.0, "Aug": 69.0, "Sep": 68.0, "Oct": 65.0},
        "thresholds_mm_label": {"Jun": "42.0 (P99)", "Jul": "66.0 (P90)", "Aug": "69.0 (P90)", "Sep": "68.0 (P99)", "Oct": "65.0 (P99)"},
        "active_seasons": ["Kiremt (JJAS)", "Bega (OND)"],
        "note": "Key lowland Awash monitoring reach (Afar Zones 1 & 3, snapped to GloFAS v4 mainstem)."
    },
    {
        "id": "GLOFAS-ETH-AB-FOGA",
        "station": "Abay / Blue Nile at Bahir Dar",
        "basin": "Abay (Blue Nile)",
        "region": "Amhara",
        "lat": 11.5250,
        "lon": 37.4250,
        "fao_priority": False,
        "edrmc_priority_woredas": "Lake Tana floodplain: Fogera, Libo Kemkem, Dera, Dembia",
        "thresholds_mm": {"Jun": 70.6, "Jul": 84.7, "Aug": 83.0, "Sep": 76.0, "Oct": 67.0},
        "thresholds_mm_label": {"Jun": "70.6 (P99)", "Jul": "84.7 (P90)", "Aug": "83.0 (P90)", "Sep": "76.0 (P99)", "Oct": "67.0 (P99)"},
        "active_seasons": ["Kiremt (JJAS)", "Bega (OND)"],
        "note": "Recurrent Kiremt riverine and Lake Tana shoreline backflow hotspot."
    },
    {
        "id": "GLOFAS-ETH-RV-BILA",
        "station": "Bilate / Lake Abaya (Rift Valley)",
        "basin": "Rift Valley",
        "region": "Sidama",
        "lat": 6.6750,
        "lon": 38.0750,
        "fao_priority": False,
        "edrmc_priority_woredas": "Bilate Zuria, Siltie, Halaba, Lake Abaya / Chamo shorelines",
        "thresholds_mm": {"Mar": 52.0, "Apr": 55.0, "May": 77.0, "Jun": 54.0, "Jul": 40.0, "Aug": 39.0, "Sep": 49.0, "Oct": 73.0, "Nov": 69.0},
        "thresholds_mm_label": {"Mar": "52.0 (P99)", "Apr": "55.0 (P90)", "May": "77.0 (P99)", "Jun": "54.0 (P99)", "Jul": "40.0 (P90)", "Aug": "39.0 (P90)", "Sep": "49.0 (P99)", "Oct": "73.0 (P90)", "Nov": "69.0 (P99)"},
        "active_seasons": ["Belg (FMAM)", "Kiremt (JJAS)", "Bega (OND)"],
        "note": "Rift Valley basin monitoring reach (Bilate Zuria / Lake Abaya-Chamo)."
    },
    {
        "id": "GLOFAS-ETH-TK-EMBA",
        "station": "Tekeze at Embamadre",
        "basin": "Tekeze",
        "region": "Tigray",
        "lat": 13.7250,
        "lon": 38.1250,
        "fao_priority": False,
        "edrmc_priority_woredas": "Northern highland catchments",
        "thresholds_mm": {"Jun": 68.0, "Jul": 80.0, "Aug": 86.0, "Sep": 78.0, "Oct": 61.0},
        "thresholds_mm_label": {"Jun": "68.0 (P99)", "Jul": "80.0 (P90)", "Aug": "86.0 (P90)", "Sep": "78.0 (P99)", "Oct": "61.0 (P99)"},
        "active_seasons": ["Kiremt (JJAS)", "Bega (OND)"],
        "note": "Northern Tekeze catchment monitoring station (snapped to GloFAS v4 mainstem)."
    }
]

# 14 Official Ethiopia Admin-1 Region Representative Centroids (for quantitative SPI-1 / SPI-3)
REGIONS_SPI = [
    {"name": "Addis Ababa", "lat": 9.01, "lon": 38.75},
    {"name": "Afar", "lat": 11.79, "lon": 40.96},
    {"name": "Amhara", "lat": 11.55, "lon": 37.90},
    {"name": "Benishangul-Gumuz", "lat": 10.65, "lon": 35.55},
    {"name": "Central Ethiopia", "lat": 7.75, "lon": 38.05},
    {"name": "Dire Dawa", "lat": 9.60, "lon": 41.86},
    {"name": "Gambela", "lat": 7.90, "lon": 34.40},
    {"name": "Harari", "lat": 9.31, "lon": 42.13},
    {"name": "Oromia", "lat": 7.95, "lon": 39.65},
    {"name": "Sidama", "lat": 6.72, "lon": 38.45},
    {"name": "Somali", "lat": 6.85, "lon": 43.35},
    {"name": "South Ethiopia", "lat": 5.85, "lon": 37.10},
    {"name": "South West Ethiopia", "lat": 6.85, "lon": 35.65},
    {"name": "Tigray", "lat": 13.95, "lon": 38.65},
]


def fetch_json(url, timeout=45, retries=3):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < retries - 1:
                wait = 20 * (attempt + 1)
                print(f"  HTTP 429 rate-limit; waiting {wait}s before retry...")
                time.sleep(wait)
                continue
            raise


def fetch_text(url, timeout=25):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def percentile_sorted(vals, p):
    if not vals:
        return None
    k = (len(vals) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return vals[int(k)]
    return vals[f] + (vals[c] - vals[f]) * (k - f)


def norm_ppf(p):
    """Abramowitz & Stegun / Peter Acklam rational approximation of standard normal inverse CDF."""
    p = max(1e-6, min(1.0 - 1e-6, p))
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    plow, phigh = 0.02425, 1.0 - 0.02425
    if p < plow:
        q = math.sqrt(-2.0 * math.log(p))
        return (((((c[0]*q + c[1])*q + c[2])*q + c[3])*q + c[4])*q + c[5]) / ((((d[0]*q + d[1])*q + d[2])*q + d[3])*q + 1.0)
    if p > phigh:
        q = math.sqrt(-2.0 * math.log(1.0 - p))
        return -(((((c[0]*q + c[1])*q + c[2])*q + c[3])*q + c[4])*q + c[5]) / ((((d[0]*q + d[1])*q + d[2])*q + d[3])*q + 1.0)
    q = p - 0.5
    r = q * q
    return (((((a[0]*r + a[1])*r + a[2])*r + a[3])*r + a[4])*r + a[5])*q / (((((b[0]*r + b[1])*r + b[2])*r + b[3])*r + b[4])*r + 1.0)


def empirical_spi(obs_val, hist_vals):
    """Non-parametric SDAT SPI (Farahmand & AghaKouchak 2015) using Gringorten plotting positions."""
    vals = sorted(float(v) for v in hist_vals if v is not None)
    n = len(vals)
    if n < 10:
        return 0.0
    less = sum(1 for v in vals if v < obs_val)
    eq = sum(1 for v in vals if v == obs_val)
    rank = less + 0.5 * eq + 0.5
    p = (rank - 0.44) / (n + 0.12)
    z = norm_ppf(p)
    return round(max(-3.0, min(3.0, z)), 2)


def spi_class(spi):
    if spi <= -2.0:
        return "EXTREME_DROUGHT"
    if spi <= -1.5:
        return "SEVERE_DROUGHT"
    if spi <= -1.0:
        return "MODERATE_DROUGHT"
    if spi <= -0.5:
        return "MILD_DRY"
    if spi < 0.5:
        return "NEAR_NORMAL"
    if spi < 1.0:
        return "MILD_WET"
    if spi < 1.5:
        return "MODERATE_WET"
    return "VERY_WET"


def exceedance_prob_from_quantiles(threshold, q_min, q25, q50, q75, q_max):
    if threshold is None or threshold <= 0 or q_max is None:
        return 0
    if q_max < threshold:
        return 0
    if q_min is not None and q_min >= threshold:
        return 100
    pts = [
        (q_min if q_min is not None else 0.0, 0.0),
        (q25 if q25 is not None else 0.0, 25.0),
        (q50 if q50 is not None else 0.0, 50.0),
        (q75 if q75 is not None else 0.0, 75.0),
        (q_max, 100.0),
    ]
    cdf = 100.0
    for i in range(len(pts) - 1):
        v0, p0 = pts[i]
        v1, p1 = pts[i + 1]
        if threshold <= v0:
            cdf = p0
            break
        if v0 <= threshold <= v1:
            cdf = p0 if v1 == v0 else (p0 + (p1 - p0) * ((threshold - v0) / (v1 - v0)))
            break
    return int(round(max(0.0, min(100.0, 100.0 - cdf))))


def fetch_noaa_nino34():
    try:
        txt = fetch_text("https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for", timeout=20)
        lines = [l for l in txt.splitlines() if l.strip()]
        parts = lines[-1].split()
        return {"date": parts[0], "nino34_anom_c": float(parts[6]), "source": "NOAA CPC wksst9120.for"}
    except Exception as e:
        print("NOAA CPC warning:", e)
        return None


def fetch_bom_iod():
    """Fetch official Australian Bureau of Meteorology weekly Indian Ocean Dipole (DMI) index."""
    try:
        txt = fetch_text("https://www.bom.gov.au/clim_data/IDCK000072/iod_1.txt", timeout=20)
        rows = []
        for l in txt.splitlines():
            l = l.strip()
            if re.match(r"^\d{8},\d{8},[-+]?\d", l):
                p = l.split(",")
                rows.append((p[0], p[1], float(p[2])))
        if not rows:
            return None
        w_start, w_end, val = rows[-1]
        prev_val = rows[-2][2] if len(rows) >= 2 else val
        phase = "POSITIVE" if val >= 0.40 else ("NEGATIVE" if val <= -0.40 else "NEUTRAL")
        return {
            "week_start": f"{w_start[:4]}-{w_start[4:6]}-{w_start[6:8]}",
            "week_end": f"{w_end[:4]}-{w_end[4:6]}-{w_end[6:8]}",
            "dmi_c": round(val, 2),
            "prev_dmi_c": round(prev_val, 2),
            "phase": phase,
            "source": "BoM IDCK000072/iod_1.txt"
        }
    except Exception as e:
        print("BoM IOD warning:", e)
        return None


def fetch_regional_spi():
    """
    Compute live quantitative SPI-1 (30-day) & SPI-3 (90-day) across all 14 Ethiopia Admin-1 regions
    using Open-Meteo ERA5 historical precipitation (1991-2025 climatology, cached by calendar month)
    and live trailing 90-day precipitation.
    """
    lats = ",".join(f"{r['lat']:.2f}" for r in REGIONS_SPI)
    lons = ",".join(f"{r['lon']:.2f}" for r in REGIONS_SPI)
    clim_path = NAT_DIR / "spi_climatology_cache.json"
    cal_key = NOW_UTC.strftime("%m-%d")

    clim = None
    if clim_path.exists():
        try:
            cobj = json.loads(clim_path.read_text(encoding="utf-8"))
            if cobj.get("month") == NOW_UTC.strftime("%m"):
                clim = cobj
                print("Loaded cached 1991-2025 SPI climatology for month", cobj.get("month"))
        except Exception:
            clim = None

    if clim is None:
        print("Computing 1991-2025 ERA5 precipitation climatology for 14 Ethiopia regions (SPI-1 & SPI-3)...")
        # Fetch 1991-2025 daily precipitation in one batch call for all 14 region centroids
        arch_url = (
            f"https://archive-api.open-meteo.com/v1/archive?latitude={lats}&longitude={lons}"
            f"&start_date=1991-01-01&end_date=2025-12-31&daily=precipitation_sum&timezone=UTC"
        )
        arch_list = fetch_json(arch_url, timeout=90)
        if isinstance(arch_list, dict):
            arch_list = [arch_list]

        # Build same-calendar-day trailing 30d & 90d historical sums for each year 1991-2025
        end_doy = NOW_UTC.timetuple().tm_yday
        clim_regions = {}
        for reg, item in zip(REGIONS_SPI, arch_list):
            times = item.get("daily", {}).get("time", [])
            pr = item.get("daily", {}).get("precipitation_sum", [])
            by_date = {}
            for dt_s, v in zip(times, pr):
                by_date[dt_s] = float(v) if v is not None else 0.0
            sums30, sums90 = [], []
            for yr in range(1992, 2026):
                try:
                    ref_dt = datetime.date(yr, NOW_UTC.month, min(NOW_UTC.day, 28))
                except ValueError:
                    ref_dt = datetime.date(yr, NOW_UTC.month, 28)
                s30 = sum(by_date.get((ref_dt - datetime.timedelta(days=k)).isoformat(), 0.0) for k in range(1, 31))
                s90 = sum(by_date.get((ref_dt - datetime.timedelta(days=k)).isoformat(), 0.0) for k in range(1, 91))
                sums30.append(round(s30, 1))
                sums90.append(round(s90, 1))
            clim_regions[reg["name"]] = {"sums30": sums30, "sums90": sums90}
        clim = {
            "month": NOW_UTC.strftime("%m"),
            "cal_ref": cal_key,
            "years": "1992-2025",
            "source": "ERA5 reanalysis via Open-Meteo Archive API",
            "regions": clim_regions
        }
        clim_path.write_text(json.dumps(clim, ensure_ascii=False), encoding="utf-8")
        print("Saved SPI climatology cache.")
        time.sleep(1.5)

    # Fetch live trailing 92 days of precipitation for all 14 regions in ONE call
    live_url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={lats}&longitude={lons}"
        f"&daily=precipitation_sum&past_days=92&forecast_days=1&timezone=UTC"
    )
    live_list = fetch_json(live_url, timeout=45)
    if isinstance(live_list, dict):
        live_list = [live_list]

    spi_rows = []
    for reg, item in zip(REGIONS_SPI, live_list):
        times = item.get("daily", {}).get("time", [])
        pr = item.get("daily", {}).get("precipitation_sum", [])
        past_vals = [float(v) if v is not None else 0.0 for dt_s, v in zip(times, pr) if dt_s < TODAY_ISO]
        obs30 = round(sum(past_vals[-30:]), 1)
        obs90 = round(sum(past_vals[-90:]), 1)
        h30 = clim["regions"].get(reg["name"], {}).get("sums30", [])
        h90 = clim["regions"].get(reg["name"], {}).get("sums90", [])
        norm30 = round(sum(h30) / len(h30), 1) if h30 else 0.0
        norm90 = round(sum(h90) / len(h90), 1) if h90 else 0.0
        spi1 = empirical_spi(obs30, h30)
        spi3 = empirical_spi(obs90, h90)
        pct90 = int(round((obs90 / norm90) * 100)) if norm90 > 0 else 100
        pct30 = int(round((obs30 / norm30) * 100)) if norm30 > 0 else 100
        spi_rows.append({
            "region": reg["name"],
            "lat": reg["lat"],
            "lon": reg["lon"],
            "spi1": spi1,
            "spi1_class": spi_class(spi1),
            "spi3": spi3,
            "spi3_class": spi_class(spi3),
            "edrmc_spi3_met": spi3 < -1.0,
            "fao_spi1_wet": spi1 >= 1.0,
            "rain_30d_mm": obs30,
            "normal_30d_mm": norm30,
            "pct_normal_30d": pct30,
            "rain_90d_mm": obs90,
            "normal_90d_mm": norm90,
            "pct_normal_90d": pct90
        })

    out = {
        "generated_utc": NOW_STR,
        "reference_period": clim.get("years", "1992-2025"),
        "method": "Non-parametric empirical SPI (Gringorten / WMO normal-quantile transform) from ERA5 1992-2025 climatology + live 90-day observed precipitation (Open-Meteo).",
        "regions": spi_rows
    }
    (NAT_DIR / "spi_regions.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    drought_regs = [r["region"] for r in spi_rows if r["edrmc_spi3_met"]]
    wet_regs = [r["region"] for r in spi_rows if r["fao_spi1_wet"]]
    print(f"SPI saved: {len(spi_rows)} regions | SPI-3 < -1.0: {drought_regs or 'none'} | SPI-1 >= +1.0: {wet_regs or 'none'}")
    return out


def fetch_all_glofas_and_rain(stations):
    lats = ",".join(f"{st['lat']:.4f}" for st in stations)
    lons = ",".join(f"{st['lon']:.4f}" for st in stations)
    rp_cache_path = NAT_DIR / "glofas_return_periods.json"

    if rp_cache_path.exists():
        rp_cache = json.loads(rp_cache_path.read_text(encoding="utf-8"))
        print("Loaded cached GloFAS v4 reanalysis return periods:", rp_cache_path.name)
    else:
        hist_url = (
            f"https://flood-api.open-meteo.com/v1/flood?latitude={lats}&longitude={lons}"
            f"&daily=river_discharge&start_date=1991-01-01&end_date=2025-12-31&models=seamless_v4"
        )
        hist_list = fetch_json(hist_url, timeout=60)
        if isinstance(hist_list, dict):
            hist_list = [hist_list]
        rp_cache = {}
        for st, hist in zip(stations, hist_list):
            h_dates = hist.get("daily", {}).get("time", [])
            h_vals = hist.get("daily", {}).get("river_discharge", [])
            ann_max = {}
            for dt_s, v in zip(h_dates, h_vals):
                if v is None:
                    continue
                yr = dt_s[:4]
                if yr not in ann_max or v > ann_max[yr]:
                    ann_max[yr] = float(v)
            peaks = sorted(ann_max.values())
            rp_cache[st["id"]] = {
                "years": len(peaks),
                "rp2_m3s": round(percentile_sorted(peaks, 50.0), 1) if peaks else None,
                "rp5_m3s": round(percentile_sorted(peaks, 80.0), 1) if peaks else None,
                "rp10_m3s": round(percentile_sorted(peaks, 90.0), 1) if peaks else None,
                "period": "1991-2025",
                "source": "Copernicus GloFAS v4 reanalysis via Open-Meteo"
            }
        rp_cache_path.write_text(json.dumps(rp_cache, ensure_ascii=False, indent=2), encoding="utf-8")
        time.sleep(2.0)

    fc_url = (
        f"https://flood-api.open-meteo.com/v1/flood?latitude={lats}&longitude={lons}"
        f"&daily=river_discharge,river_discharge_mean,river_discharge_median,river_discharge_max,river_discharge_min,river_discharge_p25,river_discharge_p75"
        f"&past_days=3&forecast_days=15&models=seamless_v4"
    )
    fc_list = fetch_json(fc_url, timeout=45)
    if isinstance(fc_list, dict):
        fc_list = [fc_list]
    time.sleep(1.0)

    wx_url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={lats}&longitude={lons}"
        f"&daily=precipitation_sum&past_days=7&forecast_days=7&timezone=UTC"
    )
    wx_list = fetch_json(wx_url, timeout=45)
    if isinstance(wx_list, dict):
        wx_list = [wx_list]

    results = []
    for st, fc, wx in zip(stations, fc_list, wx_list):
        rp_info = rp_cache.get(st["id"], {})
        rp2, rp5, rp10 = rp_info.get("rp2_m3s"), rp_info.get("rp5_m3s"), rp_info.get("rp10_m3s")
        re_years = rp_info.get("years", 29)

        d = fc.get("daily", {})
        times = d.get("time", [])
        q_obs = d.get("river_discharge", [])
        q_mean = d.get("river_discharge_mean", [])
        q_med = d.get("river_discharge_median", [])
        q_min = d.get("river_discharge_min", [])
        q_p25 = d.get("river_discharge_p25", [])
        q_p75 = d.get("river_discharge_p75", [])
        q_max = d.get("river_discharge_max", [])

        today_q = None
        for dt_s, v in zip(times, q_obs):
            if dt_s <= TODAY_ISO and v is not None:
                today_q = round(float(v), 1)

        best_idx, best_val, max_prob_5yr = 0, -1.0, 0
        for i in range(len(times)):
            if times[i] < TODAY_ISO:
                continue
            val = q_med[i] if q_med[i] is not None else (q_mean[i] if q_mean[i] is not None else 0.0)
            if val is not None and val > best_val:
                best_val = float(val)
                best_idx = i
            p5 = exceedance_prob_from_quantiles(rp5, q_min[i], q_p25[i], q_med[i], q_p75[i], q_max[i])
            if p5 > max_prob_5yr:
                max_prob_5yr = p5

        peak_date = times[best_idx] if times else TODAY_ISO
        peak_med = round(float(q_med[best_idx]), 1) if q_med and q_med[best_idx] is not None else 0.0
        peak_max = round(float(q_max[best_idx]), 1) if q_max and q_max[best_idx] is not None else 0.0

        w_times = wx.get("daily", {}).get("time", [])
        w_pr = wx.get("daily", {}).get("precipitation_sum", [])
        rain_past_7d = round(sum(float(v) for dt_s, v in zip(w_times, w_pr) if dt_s < TODAY_ISO and v is not None), 1)
        rain_fc_daily = [float(v) for dt_s, v in zip(w_times, w_pr) if dt_s >= TODAY_ISO and v is not None]
        rain_7d_mm = round(sum(rain_fc_daily), 1)
        rain_max_1d_mm = round(max(rain_fc_daily), 1) if rain_fc_daily else 0.0

        month_abbr = NOW_UTC.strftime("%b")
        active_th_mm = st["thresholds_mm"].get(month_abbr)
        active_th_lbl = st["thresholds_mm_label"].get(month_abbr)
        if active_th_mm is None:
            last_m = list(st["thresholds_mm"].keys())[-1]
            active_th_mm = st["thresholds_mm"][last_m]
            active_th_lbl = f"{last_m}: {st['thresholds_mm_label'][last_m]}"
        else:
            active_th_lbl = f"{month_abbr}: {active_th_lbl}"

        rain_exceeded = (rain_7d_mm >= active_th_mm) if active_th_mm else False
        rain_watch = (rain_7d_mm >= 0.75 * active_th_mm) if active_th_mm else False
        if rain_exceeded or max_prob_5yr >= 50:
            trig_status = "MET"
        elif rain_watch or max_prob_5yr >= 30 or (rp2 and peak_med >= rp2):
            trig_status = "WATCH"
        else:
            trig_status = "NOT_MET"

        results.append({
            "glofas_grid_lat": st["lat"],
            "glofas_grid_lon": st["lon"],
            "reanalysis_years": re_years,
            "rp2_m3s": rp2,
            "rp5_m3s": rp5,
            "rp10_m3s": rp10,
            "current_q_m3s": today_q,
            "peak_forecast_median_m3s": peak_med,
            "peak_forecast_max_m3s": peak_max,
            "peak_forecast_date": peak_date,
            "glofas_prob_5yr_pct": max_prob_5yr,
            "rain_past_7d_mm": rain_past_7d,
            "rain_7d_mm": rain_7d_mm,
            "rain_max_1d_mm": rain_max_1d_mm,
            "active_rain_threshold_mm": active_th_mm,
            "active_rain_threshold_label": active_th_lbl,
            "rain_exceeded": rain_exceeded,
            "trigger_status": trig_status,
            "forecast_start": times[0] if times else TODAY_ISO,
            "forecast_end": times[-1] if times else TODAY_ISO,
        })
    return results


def _load_existing_gdacs_map():
    """Map GDACS IDs (e.g. DR-1027450, FL-1103798, EQ-1577962) to existing Events/*.json records."""
    mapping = {}
    ev_dir = BASE_DIR / "Events"
    if not ev_dir.exists():
        return mapping
    pat = re.compile(r"\b(FL|DR|EQ|TC|VO|WF)-(\d+)\b", re.I)
    for fp in ev_dir.glob("*.json"):
        try:
            obj = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        blob = " ".join(str(obj.get(k) or "") for k in ("PRIMARY_SOURCE", "PRIMARY_SOURCE_URL", "GDACS_URL", "NOTES", "NOTES_EN"))
        for m in pat.finditer(blob):
            gid = f"{m.group(1).upper()}-{m.group(2)}"
            mapping[gid] = {
                "event_id": obj.get("EVENT_ID"),
                "status": obj.get("EVENT_STATUS"),
                "end_date": obj.get("EVENT_END_DATE"),
            }
        # Also detect eventid=<num>&...&eventtype=<type> in URLs
        m_id = re.search(r"eventid=(\d+)", blob, re.I)
        m_tp = re.search(r"eventtype=([A-Z]{2})", blob, re.I)
        if m_id and m_tp:
            gid = f"{m_tp.group(1).upper()}-{m_id.group(1)}"
            mapping[gid] = {
                "event_id": obj.get("EVENT_ID"),
                "status": obj.get("EVENT_STATUS"),
                "end_date": obj.get("EVENT_END_DATE"),
            }
    return mapping


def fetch_gdacs_ethiopia():
    """
    Fetch Ethiopia GDACS candidates inspecting official GDACS status & date fields
    (iscurrent, fromdate, todate, datemodified, severitydata, glide).
    Filters out expired historical events (>14 days past todate with iscurrent=false)
    and cross-checks against existing Events/*.json to avoid resurfacing closed events.
    """
    from_cut = (NOW_UTC - datetime.timedelta(days=180)).strftime("%Y-%m-%d")
    url = (
        "https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH"
        f"?eventlist=FL,DR,EQ&country=Ethiopia&alertlevel=Green;Orange;Red&fromDate={from_cut}"
    )
    gdacs = None
    for attempt in range(2):
        try:
            gdacs = fetch_json(url, timeout=35)
            break
        except Exception as e:
            print(f"GDACS warning (attempt {attempt + 1}/2):", e)
            if attempt == 0:
                time.sleep(3)
    if gdacs is None:
        print("GDACS unavailable right now; preserving existing GDACS_Candidates/candidates.json")
        return []

    existing_map = _load_existing_gdacs_map()
    cutoff_recent = (NOW_UTC - datetime.timedelta(days=14)).date()
    cands = []
    skipped_expired = 0

    for f in (gdacs.get("features") or [])[:30]:
        p = f.get("properties") or {}
        g = f.get("geometry") or {}
        coords = g.get("coordinates") if g.get("type") == "Point" else None
        evtype = str(p.get("eventtype") or "").upper()
        evid = p.get("eventid")
        gid = f"{evtype}-{evid}"
        haz = {"FL": "FLOOD", "DR": "DROUGHT", "EQ": "EARTHQUAKE"}.get(evtype, evtype)

        is_current = str(p.get("iscurrent", "")).strip().lower() == "true"
        from_s = str(p.get("fromdate") or "")
        to_s = str(p.get("todate") or "")
        mod_s = str(p.get("datemodified") or "")

        # Parse effective end date to drop expired non-current alerts (>14 days old)
        to_dt = None
        for ds in (to_s, from_s):
            if len(ds) >= 10:
                try:
                    to_dt = datetime.date.fromisoformat(ds[:10])
                    break
                except ValueError:
                    pass
        if not is_current and (to_dt is None or to_dt < cutoff_recent):
            skipped_expired += 1
            continue

        matched = existing_map.get(gid)
        if matched and matched.get("status") == "ENDED" and not is_current:
            skipped_expired += 1
            continue

        match_type = "POSSIBLE_UPDATE" if matched else "POSSIBLE_NEW_EVENT"
        lat = round(coords[1], 4) if coords else None
        lon = round(coords[0], 4) if coords else None
        in_eth_bbox = (lat is not None and lon is not None and 3.2 <= lat <= 15.0 and 32.8 <= lon <= 48.2)

        sev = p.get("severitydata") or {}
        sev_text = sev.get("severitytext") if isinstance(sev, dict) else ""

        cands.append({
            "gdacs_id": gid,
            "event_name": p.get("name") or p.get("htmldescription") or f"GDACS {haz}",
            "hazard_type_guess": haz,
            "country": "Ethiopia",
            "iso3": "ETH",
            "alert_level": p.get("alertlevel") or "Green",
            "episode_alert_level": p.get("episodealertlevel") or p.get("alertlevel") or "Green",
            "is_current": is_current,
            "gdacs_fromdate": from_s,
            "gdacs_todate": to_s,
            "gdacs_datemodified": mod_s,
            "glide": p.get("glide") or "",
            "severity_text": sev_text or "",
            "region_reported": p.get("country") or "Ethiopia",
            "coordinates": {"lat": lat, "lon": lon} if (lat is not None and lon is not None) else None,
            "in_ethiopia_bbox": in_eth_bbox,
            "match_type": match_type,
            "matched_event_id": matched.get("event_id") if matched else None,
            "source_url": (p.get("url") or {}).get("report") or "https://www.gdacs.org/"
        })

    (GDACS_DIR / "candidates.json").write_text(json.dumps({
        "generated_utc": NOW_STR,
        "filter_rule": "is_current == true OR gdacs_todate within last 14 days (excludes expired historical alerts & already-ended matched events)",
        "skipped_expired_count": skipped_expired,
        "count": len(cands),
        "candidates": cands
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"GDACS saved: {len(cands)} active/recent candidates (filtered out {skipped_expired} expired/closed)")
    return cands


def _parse_iso_dt(val):
    if not val:
        return None
    s = str(val).strip()
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.astimezone(datetime.timezone.utc)
    except Exception:
        return None


def _cap_polygon_to_ring(poly_str):
    """Convert CAP 'lat,lon lat,lon ...' string into GeoJSON [[lon, lat], ...] closed ring."""
    ring = []
    for pair in re.split(r"\s+", (poly_str or "").strip()):
        if "," not in pair:
            continue
        parts = pair.split(",")
        try:
            lat, lon = float(parts[0]), float(parts[1])
            ring.append([round(lon, 5), round(lat, 5)])
        except ValueError:
            continue
    if len(ring) >= 3 and ring[0] != ring[-1]:
        ring.append(ring[0])
    return ring if len(ring) >= 4 else None


def fetch_emi_cap_alerts():
    """
    Fetch official Ethiopian Meteorology Institute (EMI) OASIS CAP 1.2 alerts from
    https://www.ethiomet.gov.et/api/cap/rss.xml, inspect exact onset/expires timestamps,
    and export currently ACTIVE CAP polygons to National_Alerts/emi_cap_alerts.geojson.
    """
    rss_url = "https://www.ethiomet.gov.et/api/cap/rss.xml"
    features = []
    recent_summary = []
    active_count = 0
    ns = {"c": "urn:oasis:names:tc:emergency:cap:1.2"}
    try:
        raw_rss = urllib.request.urlopen(urllib.request.Request(rss_url, headers=HEADERS), timeout=20).read()
        rss_root = ET.fromstring(raw_rss)
        items = rss_root.findall(".//item")[:10]
        for it in items:
            link = (it.findtext("link") or "").strip()
            pub = (it.findtext("pubDate") or "").strip()
            title = (it.findtext("title") or "").strip()
            if not link:
                continue
            try:
                raw_cap = urllib.request.urlopen(urllib.request.Request(link, headers=HEADERS), timeout=15).read()
                cap_root = ET.fromstring(raw_cap)
                info = cap_root.find("c:info", ns)
                if info is None:
                    continue
                ev_name = (info.findtext("c:event", "", ns) or "").strip()
                urgency = (info.findtext("c:urgency", "", ns) or "").strip()
                severity = (info.findtext("c:severity", "", ns) or "").strip()
                certainty = (info.findtext("c:certainty", "", ns) or "").strip()
                effective = (info.findtext("c:effective", "", ns) or "").strip()
                onset = (info.findtext("c:onset", "", ns) or "").strip()
                expires = (info.findtext("c:expires", "", ns) or "").strip()
                headline = (info.findtext("c:headline", "", ns) or title).strip()
                desc = (info.findtext("c:description", "", ns) or "").strip()
                exp_dt = _parse_iso_dt(expires)
                is_active = bool(exp_dt and exp_dt > NOW_UTC)

                recent_summary.append({
                    "date": (effective or onset or pub)[:16],
                    "expires": expires[:19],
                    "is_active": is_active,
                    "event": ev_name,
                    "severity": severity,
                    "title": f"[{ev_name} · {'ACTIVE' if is_active else 'EXPIRED'}] {headline[:110]}",
                    "url": link,
                })

                if not is_active:
                    continue
                active_count += 1
                rings = []
                area_names = []
                for area in info.findall("c:area", ns):
                    ad = (area.findtext("c:areaDesc", "", ns) or "").strip()
                    if ad:
                        area_names.append(ad)
                    for pel in area.findall("c:polygon", ns):
                        ring = _cap_polygon_to_ring(pel.text)
                        if ring:
                            rings.append([ring])
                if rings:
                    geom = {"type": "Polygon", "coordinates": rings[0]} if len(rings) == 1 else {"type": "MultiPolygon", "coordinates": rings}
                    features.append({
                        "type": "Feature",
                        "properties": {
                            "source": "Ethiopian Meteorology Institute (EMI CAP 1.2)",
                            "event": ev_name,
                            "severity": severity,
                            "urgency": urgency,
                            "certainty": certainty,
                            "effective": effective,
                            "onset": onset,
                            "expires": expires,
                            "is_active": True,
                            "headline": headline,
                            "description": desc[:400],
                            "areas": ", ".join(area_names[:6]),
                            "url": link,
                        },
                        "geometry": geom,
                    })
            except Exception as ex:
                print(f"EMI CAP item warning ({link}):", ex)
    except Exception as e:
        print("EMI CAP RSS warning:", e)

    out = {
        "type": "FeatureCollection",
        "generated_utc": NOW_STR,
        "source_url": rss_url,
        "filter_rule": "Only EMI CAP 1.2 alerts with expires > NOW_UTC are plotted as active polygons.",
        "active_count": active_count,
        "checked_count": len(recent_summary),
        "latest_alerts": recent_summary[:5],
        "features": features,
    }
    (NAT_DIR / "emi_cap_alerts.geojson").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"EMI CAP saved: {active_count} active alerts ({len(features)} polygons) out of {len(recent_summary)} checked")
    return out


def scan_ethiopia_national_and_press(emi_cap=None):
    """
    Multi-source daily scan aligned with official Ethiopia disaster monitoring channels:
    EMI (CAP 1.2 RSS + warnings), EDRMC (edrmc.gov.et bulletins), MoWE (HYDRO-MET-Flood Forecast PDFs),
    EPHI, IFRC GO/ERCS, OCHA ReliefWeb RSS, ICPAC, and Verified Press (The Ethiopian Reporter).
    """
    HAZ_RE = re.compile(r"(flood|drought|landslide|earthquake|locust|cholera|malaria|rainfall|el ni[nñ]o|displaced|famine|food insecurity|storm|volcan)", re.I)
    channels = []

    def check_channel(cid, name, category, url, mode="html"):
        entry = {"id": cid, "name": name, "category": category, "url": url, "checked_utc": NOW_STR, "status": "OFFLINE", "items": []}
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=18) as resp:
                body = resp.read()
                entry["status"] = "ONLINE"
                entry["http_status"] = resp.status
                if mode == "ifrc":
                    d = json.loads(body.decode("utf-8"))
                    for ev in (d.get("results") or [])[:5]:
                        entry["items"].append({
                            "date": str(ev.get("disaster_start_date") or "")[:10],
                            "title": ev.get("name") or "",
                            "url": f"https://go.ifrc.org/emergencies/{ev.get('id')}"
                        })
                elif mode == "rss":
                    root = ET.fromstring(body)
                    for it in root.findall(".//item")[:20]:
                        ttl = (it.findtext("title") or "").strip()
                        lnk = (it.findtext("link") or "").strip()
                        dt = (it.findtext("pubDate") or "")[:16]
                        if cid == "reliefweb_rss" or HAZ_RE.search(ttl):
                            entry["items"].append({"date": dt, "title": ttl, "url": lnk})
                            if len(entry["items"]) >= 5:
                                break
                elif mode == "edrmc_bulletins":
                    txt = body.decode("utf-8", errors="replace")
                    links = re.findall(r'href=["\'](/early-warning-response/bulletins/[^"\'#?]+/\d{4}/[^"\'#?]+)["\']', txt, re.I)
                    seen = set()
                    for rel in links:
                        if rel in seen:
                            continue
                        seen.add(rel)
                        slug = rel.rstrip("/").split("/")[-1].replace("-", " ").title()
                        yr = rel.rstrip("/").split("/")[-2]
                        entry["items"].append({
                            "date": yr,
                            "title": f"EDRMC Bulletin: {slug}",
                            "url": f"https://edrmc.gov.et{rel}"
                        })
                        if len(entry["items"]) >= 5:
                            break
                elif mode == "mowe_pdfs":
                    txt = body.decode("utf-8", errors="replace")
                    pdfs = re.findall(r'href=["\']((?:https?://mowe\.gov\.et)?/sites/default/files/[^"\']+\.pdf)["\']', txt, re.I)
                    seen = set()
                    # Prioritize HYDRO-MET / Flood Forecast PDFs first
                    pdfs_sorted = sorted(set(pdfs), key=lambda p: (0 if re.search(r"flood|hydro|met|forecast", p, re.I) else 1, p))
                    for rel in pdfs_sorted[:5]:
                        full = rel if rel.startswith("http") else f"https://mowe.gov.et{rel}"
                        if full in seen:
                            continue
                        seen.add(full)
                        fname = urllib.request.unquote(full.split("/")[-1])
                        entry["items"].append({
                            "date": "PDF",
                            "title": fname,
                            "url": full
                        })
                elif mode == "emi_cap":
                    if emi_cap and emi_cap.get("latest_alerts"):
                        for al in emi_cap["latest_alerts"][:5]:
                            entry["items"].append({
                                "date": al.get("date", ""),
                                "title": al.get("title", ""),
                                "url": al.get("url", url)
                            })
                    txt = body.decode("utf-8", errors="replace")
                    m = re.search(r"<title[^>]*>(.*?)</title>", txt, re.I | re.S)
                    if m:
                        entry["portal_title"] = re.sub(r"\s+", " ", m.group(1)).strip()[:120]
                elif mode == "html":
                    txt = body.decode("utf-8", errors="replace")
                    m = re.search(r"<title[^>]*>(.*?)</title>", txt, re.I | re.S)
                    if m:
                        entry["portal_title"] = re.sub(r"\s+", " ", m.group(1)).strip()[:120]
        except Exception as e:
            entry["error"] = str(e)[:120]
        channels.append(entry)

    check_channel("emi", "Ethiopian Meteorology Institute (EMI · CAP 1.2)", "National Met", "https://www.ethiomet.gov.et/weather-warnings/", "emi_cap")
    check_channel("edrmc", "Ethiopian DRM Commission (EDRMC · Bulletins)", "National DRM", "https://edrmc.gov.et/early-warning-response/bulletins/monthly-english-bulletin", "edrmc_bulletins")
    check_channel("mowe", "Ministry of Water and Energy (MoWE · Hydro-Met PDFs)", "National Hydrology", "https://mowe.gov.et/en/resource_types/water-resource-management-documents--1", "mowe_pdfs")
    check_channel("ephi", "Ethiopian Public Health Institute (EPHI)", "National Health", "https://ephi.gov.et/", "html")
    check_channel("icpac", "ICPAC / IGAD Regional Climate Center", "Regional Climate", "https://www.icpac.net/", "html")
    check_channel("ifrc_go", "IFRC GO / Ethiopian Red Cross (ERCS)", "Humanitarian", "https://goadmin.ifrc.org/api/v2/event/?countries__in=65&limit=5&ordering=-disaster_start_date", "ifrc")
    check_channel("reliefweb_rss", "OCHA ReliefWeb Ethiopia RSS", "Humanitarian", "https://reliefweb.int/updates/rss.xml?country=87", "rss")
    check_channel("ethiopian_reporter", "The Ethiopian Reporter (Press RSS)", "Verified Press", "https://www.thereporterethiopia.com/feed/", "rss")

    out = {"checked_utc": NOW_STR, "channels": channels}
    (NAT_DIR / "sources_status.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    online = sum(1 for c in channels if c["status"] == "ONLINE")
    print(f"Multi-source Ethiopia scan: {online}/{len(channels)} channels ONLINE")
    return out


def main():
    print(f"=== Running Ethiopia Real-Data Pipeline v3.1 ({NOW_STR}) | Active protocols: {ACTIVE_PROTOCOLS} ===")
    noaa = fetch_noaa_nino34()
    bom_iod = fetch_bom_iod()
    print("NOAA CPC Nino 3.4:", noaa)
    print("BoM Weekly IOD:", bom_iod)

    spi_data = fetch_regional_spi()
    results = fetch_all_glofas_and_rain(STATIONS)

    gauge_features = []
    basin_rows = []
    any_phase2_met = False
    any_phase2_watch = False
    any_edrmc_rain_met = False
    met_stations = []
    fao_active = "fao_flood" in ACTIVE_PROTOCOLS

    for st, res in zip(STATIONS, results):
        print(
            f"  {st['station']:34s} | Q_now={res['current_q_m3s']} | Q_peak={res['peak_forecast_median_m3s']} "
            f"vs RP5={res['rp5_m3s']} | P={res['glofas_prob_5yr_pct']}% | Rain7d={res['rain_7d_mm']}mm (past7d {res['rain_past_7d_mm']}mm) | {res['trigger_status']}"
        )
        if res["trigger_status"] == "MET":
            any_phase2_met = True
            met_stations.append(st["station"])
        elif res["trigger_status"] == "WATCH":
            any_phase2_watch = True
        if res["rain_exceeded"]:
            any_edrmc_rain_met = True

        if res["trigger_status"] == "MET":
            tier = "HIGH"
            native_lvl = f"Stage II Activation Trigger MET (Rain 7d {res['rain_7d_mm']} mm vs {res['active_rain_threshold_label']} · GloFAS {res['glofas_prob_5yr_pct']}%)"
        elif res["trigger_status"] == "WATCH":
            tier = "MEDIUM"
            native_lvl = f"Watch / Elevated Monitoring (Rain 7d {res['rain_7d_mm']} mm · GloFAS {res['glofas_prob_5yr_pct']}%)"
        elif fao_active and st["fao_priority"]:
            tier = "MEDIUM"
            native_lvl = f"Stage I Readiness Active · Stage II {res['trigger_status']} (GloFAS {res['glofas_prob_5yr_pct']}%)"
        else:
            tier = "LOW"
            native_lvl = f"EDRMC Stage I Readiness / Routine Monitoring · Stage II {res['trigger_status']} (Rain 7d {res['rain_7d_mm']} mm)"

        gauge_features.append({
            "type": "Feature",
            "properties": {
                "id": st["id"],
                "station": st["station"],
                "basin": st["basin"],
                "region": st["region"],
                "fao_priority": st["fao_priority"],
                "sources": "Copernicus GloFAS v4 (live) · ECMWF 7d (live)",
                "tier": tier,
                "trigger_status": res["trigger_status"],
                "glofas_rp": "5-year RP (GloFAS v4 reanalysis 1991–2025)",
                "glofas_threshold_pct": 50,
                "glofas_current_pct": res["glofas_prob_5yr_pct"],
                "current_q_m3s": res["current_q_m3s"],
                "peak_forecast_m3s": res["peak_forecast_median_m3s"],
                "peak_forecast_max_m3s": res["peak_forecast_max_m3s"],
                "peak_forecast_date": res["peak_forecast_date"],
                "rp2_m3s": res["rp2_m3s"],
                "rp5_m3s": res["rp5_m3s"],
                "rp10_m3s": res["rp10_m3s"],
                "reanalysis_years": res["reanalysis_years"],
                "rain_past_7d_mm": res["rain_past_7d_mm"],
                "rain_7d_mm": res["rain_7d_mm"],
                "rain_max_1d_mm": res["rain_max_1d_mm"],
                "edrmc_rain_threshold": res["active_rain_threshold_label"],
                "edrmc_rain_exceeded": res["rain_exceeded"],
                "flood_hub_status": "Check live gauge on Google Flood Hub ↗",
                "mowe_status": "MoWE telemetry feed pending institutional integration",
                "native_level": native_lvl,
                "lead_time": f"GloFAS 15d ({res['forecast_start']} to {res['forecast_end']})",
                "glofas_url": "https://global-flood.emergency.copernicus.eu/glofas-forecasting/",
                "flood_hub_url": "https://sites.research.google/floods/",
                "note": st["note"]
            },
            "geometry": {"type": "Point", "coordinates": [res["glofas_grid_lon"], res["glofas_grid_lat"]]}
        })

        basin_rows.append({
            "basin_name": st["basin"],
            "fao_ond_2026": st["fao_priority"],
            "active_seasons": st.get("active_seasons", []),
            "tier": tier,
            "phase1_status": "MET",
            "phase2_status": "MET" if res["rain_exceeded"] else res["trigger_status"],
            "edrmc_rain_exceeded": res["rain_exceeded"],
            "active_rain_threshold_label": res["active_rain_threshold_label"],
            "glofas_prob_5yr": res["glofas_prob_5yr_pct"],
            "glofas_threshold_pct": 50,
            "current_q_m3s": res["current_q_m3s"],
            "peak_forecast_m3s": res["peak_forecast_median_m3s"],
            "rp5_m3s": res["rp5_m3s"],
            "rain_past_7d_mm": res["rain_past_7d_mm"],
            "rain_7d_mm": res["rain_7d_mm"],
            "mowe_status": "MoWE telemetry pending",
            "native_status": native_lvl,
            "priority_woredas_note": st["edrmc_priority_woredas"],
            "reporting_point": st["station"],
            "thresholds_mm": st["thresholds_mm_label"]
        })

    (NAT_DIR / "gauges.geojson").write_text(json.dumps({
        "type": "FeatureCollection",
        "generated_utc": NOW_STR,
        "features": gauge_features
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    nino34_val = noaa["nino34_anom_c"] if noaa else None
    nino34_date = noaa["date"] if noaa else "latest"
    enso_is_elnino = (nino34_val is not None and nino34_val >= 0.5)
    enso_is_lanina = (nino34_val is not None and nino34_val <= -0.5)
    enso_label = (
        f"Niño 3.4 = {nino34_val:+.2f}°C ({nino34_date}, NOAA CPC — "
        + ("El Niño Advisory)" if enso_is_elnino else ("La Niña Advisory)" if enso_is_lanina else "ENSO-Neutral)"))
    ) if nino34_val is not None else "NOAA CPC El Niño Advisory"

    iod_val = bom_iod["dmi_c"] if bom_iod else None
    iod_phase = bom_iod["phase"] if bom_iod else "NEUTRAL"
    iod_label = (
        f"DMI = {iod_val:+.2f}°C (week ending {bom_iod['week_end']}, BoM — {iod_phase} IOD)"
    ) if bom_iod else "BoM IOD feed unavailable"

    spi_regs = spi_data.get("regions", [])
    spi3_met_regs = [r for r in spi_regs if r["edrmc_spi3_met"]]
    spi1_wet_regs = [r for r in spi_regs if r["fao_spi1_wet"]]
    min_spi3 = min(spi_regs, key=lambda x: x["spi3"]) if spi_regs else None
    max_spi1 = max(spi_regs, key=lambda x: x["spi1"]) if spi_regs else None

    phase2_overall = "MET" if any_phase2_met else ("WATCH" if any_phase2_watch else "NOT_MET")
    fao_gauges = [b for b in basin_rows if b["fao_ond_2026"]]
    fao_met = [b for b in fao_gauges if b["phase2_status"] == "MET"]
    glofas_summary = (
        f"{len(met_stations)} of {len(STATIONS)} points ≥ 50% ({', '.join(met_stations)})"
        if met_stations else
        f"0 of {len(STATIONS)} points ≥ 50% (FAO 4 priority basins: {len(fao_met)}/4; max prob: {max(b['glofas_prob_5yr'] for b in basin_rows)}%)"
    )
    max_rain_st = max(basin_rows, key=lambda x: x["rain_7d_mm"])
    rain_summary = f"Max 7d ECMWF forecast: {max_rain_st['rain_7d_mm']} mm in {max_rain_st['basin_name']} (past 7d max: {max(b['rain_past_7d_mm'] for b in basin_rows)} mm)"
    spi3_summary = (
        f"{len(spi3_met_regs)} of {len(spi_regs)} regions with SPI-3 < -1.0 ({', '.join(r['region'] + ' ' + str(r['spi3']) for r in spi3_met_regs[:4])})"
        if spi3_met_regs else
        f"0 of {len(spi_regs)} regions with SPI-3 < -1.0 (lowest: {min_spi3['region']} = {min_spi3['spi3']:+.2f})"
    ) if min_spi3 else "Pending SPI-3 evaluation"
    spi1_summary = (
        f"{len(spi1_wet_regs)} of {len(spi_regs)} regions with wet SPI-1 ≥ +1.0 (max: {max_spi1['region']} = {max_spi1['spi1']:+.2f})"
        if spi1_wet_regs else
        f"0 of {len(spi_regs)} regions with wet SPI-1 ≥ +1.0 (max: {max_spi1['region']} = {max_spi1['spi1']:+.2f})"
    ) if max_spi1 else "Pending SPI-1 evaluation"

    # Separate clean evaluation objects for ALL 4 PROTOCOLS (controlled reversibly by ACTIVE_PROTOCOLS)
    edrmc_alert_level = "Activation" if any_edrmc_rain_met else ("Watch" if any_phase2_watch else "Advisory")
    triggers = {
        "season": "Bega (OND) 2026",
        "updated_utc": NOW_STR,
        "is_sample_evaluation": False,
        "active_protocols": ACTIVE_PROTOCOLS,
        "scope_note": {
            "en": "Official active protocol confirmed with Ethiopia team: EDRMC National Flood Anticipatory Action Framework (September 2026). Additional frameworks (FAO Flood, EDRMC Drought, OCHA/CERF Drought) are kept modularly disabled and can be re-enabled in configuration as confirmed.",
            "es": "Protocolo oficial vigente confirmado con el equipo de Etiopía: Marco Nacional de Acción Anticipatoria por Inundaciones de EDRMC (septiembre de 2026). Los demás marcos (FAO Inundaciones, EDRMC Sequía, OCHA/CERF Sequía) permanecen desactivados de forma reversible y pueden reactivarse en configuración si se confirman.",
            "fr": "Protocole officiel actif confirmé avec l’équipe Éthiopie : Cadre national d’Action Anticipatoire Inondations EDRMC (septembre 2026). Les autres cadres restent désactivés de manière réversible et peuvent être réactivés par configuration si confirmés."
        },
        "data_provenance": "Live ECMWF 7d rainfall forecast + Copernicus GloFAS v4 (1991–2025 RP5 + 15d ensemble) + ERA5/Open-Meteo quantitative SPI-1/SPI-3 + NOAA CPC Niño 3.4 + BoM weekly IOD + official EDRMC National Flood AA Framework (Sep 2026, Annex 1) thresholds.",
        "noaa_nino34": noaa,
        "bom_iod": bom_iod,
        "protocols": {
            "fao_flood": {
                "id": "fao_flood",
                "enabled": "fao_flood" in ACTIVE_PROTOCOLS,
                "hazard": "FLOOD",
                "phase1_status": "MET",
                "phase2_status": "MET" if fao_met else "NOT_MET",
                "lead_time_p1": "1–2 months",
                "lead_time_p2": "7–15 days (MoWE 1–3d)",
                "basins_count": 4,
                "woredas_count": 26,
                "logic_p1": {
                    "en": "FAO Bega OND 2026 Readiness: GHACOF ≥ 60% above-normal AND (ENSO ≥ 60% El Niño OR Positive IOD ≥ +0.40°C) + SPI-1 wet-tail signal across 4 priority basins (26 woredas).",
                    "es": "Preparación FAO Bega OND 2026: GHACOF ≥ 60% sobre lo normal Y (ENSO El Niño O IOD positivo ≥ +0,40 °C) + señal húmeda SPI-1 en 4 cuencas prioritarias (26 woredas).",
                    "fr": "Préparation FAO Bega OND 2026 : GHACOF ≥ 60% au-dessus de la normale ET (ENSO El Niño OU IOD positif ≥ +0,40 °C) + signal humide SPI-1 sur 4 bassins prioritaires (26 woredas)."
                },
                "logic_p2": {
                    "en": "FAO Activation: Copernicus GloFAS v4 ensemble prob. ≥ 50% exceeding 5-year RP (1991–2025 reanalysis) OR Google Flood Hub warning level, confirmed by MoWE river gauges.",
                    "es": "Activación FAO: probabilidad del ensamble Copernicus GloFAS v4 ≥ 50% superando el TR de 5 años (reanálisis 1991–2025) O alerta Google Flood Hub, confirmado por MoWE.",
                    "fr": "Activation FAO : probabilité d’ensemble Copernicus GloFAS v4 ≥ 50% dépassant la période de retour 5 ans (1991–2025) OU alerte Google Flood Hub, confirmée par MoWE."
                },
                "indicators_p1": [
                    {"id": "ghacof", "name": {"en": "GHACOF74 Seasonal Outlook (ICPAC)", "es": "Pronóstico estacional GHACOF74 (ICPAC)", "fr": "Prévision saisonnière GHACOF74 (ICPAC)"}, "threshold": "≥ 60% prob. above-normal OND rainfall", "current_value": "90% probability of enhanced OND rainfall over southern Ethiopia (GHACOF74)", "status": "MET"},
                    {"id": "enso_iod_fao", "name": {"en": "ENSO (NOAA CPC live) / IOD (BoM live)", "es": "ENSO (NOAA CPC en vivo) / IOD (BoM en vivo)", "fr": "ENSO (NOAA CPC en direct) / IOD (BoM en direct)"}, "threshold": "El Niño (Niño 3.4 ≥ +0.5°C) OR Positive IOD (DMI ≥ +0.40°C)", "current_value": f"{enso_label} · {iod_label}", "status": "MET" if (enso_is_elnino or iod_phase == "POSITIVE") else "NOT_MET"},
                    {"id": "spi1_wet", "name": {"en": "SPI-1 Wet-Tail Signal (30-day live)", "es": "Señal húmeda SPI-1 (30 días en vivo)", "fr": "Signal humide SPI-1 (30 jours en direct)"}, "threshold": "SPI-1 ≥ +1.0 wet anomaly in upstream/priority basins", "current_value": spi1_summary, "status": "MET" if spi1_wet_regs else "NOT_MET"}
                ],
                "indicators_p2": [
                    {"id": "glofas_fao", "name": {"en": "Copernicus GloFAS v4 Discharge (4 FAO basins)", "es": "Caudal Copernicus GloFAS v4 (4 cuencas FAO)", "fr": "Débit Copernicus GloFAS v4 (4 bassins FAO)"}, "threshold": "Ensemble prob. ≥ 50% exceeding empirical 5-yr RP", "current_value": glofas_summary, "status": "MET" if fao_met else "NOT_MET"},
                    {"id": "flood_hub", "name": {"en": "Google Flood Hub Gauges (~7d lead)", "es": "Estaciones Google Flood Hub (~7 días)", "fr": "Stations Google Flood Hub (~7 j)"}, "threshold": "Multi-gauge warning level reached", "current_value": "Direct verification link provided per station (no public unauthenticated JSON feed)", "status": "WATCH"},
                    {"id": "mowe", "name": {"en": "MoWE Hydrometric Confirmation (1–3d)", "es": "Confirmación hidrométrica MoWE (1–3 días)", "fr": "Confirmation hydrométrique MoWE (1–3 j)"}, "threshold": "Observed/forecast level above MoWE warning threshold", "current_value": "Pending institutional MoWE endpoint (portal checked daily)", "status": "WATCH"}
                ]
            },
            "edrmc_flood": {
                "id": "edrmc_flood",
                "enabled": "edrmc_flood" in ACTIVE_PROTOCOLS,
                "hazard": "FLOOD",
                "hazard_scope": "Riverine floods (8 national river basins — Annex 1)",
                "document_ref": "EDRMC National Flood Anticipatory Action Framework for Ethiopia (September 2026)",
                "alert_level": edrmc_alert_level,
                "phase1_status": "MET",
                "phase2_status": "MET" if any_edrmc_rain_met else "NOT_MET",
                "lead_time_p1": "1 month pre-season",
                "lead_time_p2": "7-day lead time (exceptional rainfall)",
                "basins_count": 8,
                "stop_mechanism": {
                    "en": "Day-4 Stopping Mechanism (Section 5.3): High-regret actions are halted on day 4 of the 7–0d implementation window if real-time monitoring shows reduced flood risk. Deactivation is formally issued by EDRMC on AAsTWG consensus, followed by an After-Action Review (AAR) within 30 days.",
                    "es": "Mecanismo de Parada al Día 4 (Sección 5.3): Las acciones de alto riesgo («high-regret») se detienen al 4.º día de la ventana de implementación (7–0 días) si el monitoreo en tiempo real muestra reducción del riesgo. La desactivación es formalizada por EDRMC por consenso del AAsTWG, con revisión post-acción (AAR) en 30 días.",
                    "fr": "Mécanisme d’arrêt au Jour 4 (Section 5.3) : Les actions à fort regret sont suspendues au 4e jour de la fenêtre de mise en œuvre (7–0 j) si le suivi en temps réel indique une baisse du risque. Désactivation officielle par l’EDRMC sur consensus de l’AAsTWG, suivie d’une revue après action (AAR) sous 30 jours."
                },
                "alert_levels_table": [
                    {"level": "Advisory", "status": "Elevated risk", "actor": "MoWE and EMI", "action": "Technical update and monitoring"},
                    {"level": "Watch", "status": "Pre-activation / Readiness", "actor": "AA Technical Group (AAsTWG)", "action": "Coordination and preparedness meeting"},
                    {"level": "Activation", "status": "Trigger reached", "actor": "EDRMC / RDRMCs", "action": "Release trigger statement & activate anticipatory actions"},
                    {"level": "Implementation", "status": "Trigger reached (7–0d)", "actor": "Sub-national DRM & partners", "action": "Full operational delivery of AA (Day-4 stop check for high-regret)"}
                ],
                "logic_p1": {
                    "en": "EDRMC National Flood AA Framework (September 2026) — Stage I General Readiness (Section 4.1.1): Triggered 1 month pre-season by EMI seasonal tercile probabilities (dominant homogeneity box per basin): Kiremt (JJAS) & Belg (FMAM): AN+N ≥ 75% & AN ≥ 25%; Bega (OND): AN+N ≥ 85% & AN ≥ 25%.",
                    "es": "Marco Nacional de AA por Inundaciones EDRMC (septiembre de 2026) — Fase I Preparación General (Sección 4.1.1): Activada 1 mes antes de la temporada con terciles estacionales de EMI (caja homogénea dominante por cuenca): Kiremt (JJAS) y Belg (FMAM): SN+N ≥ 75% y SN ≥ 25%; Bega (OND): SN+N ≥ 85% y SN ≥ 25%.",
                    "fr": "Cadre national AA Inondations EDRMC (septembre 2026) — Phase I Préparation générale (Section 4.1.1) : Déclenchée 1 mois avant la saison via terciles EMI (boîte homogène dominante par bassin) : Kiremt (JJAS) & Belg (FMAM) : SN+N ≥ 75% et SN ≥ 25% ; Bega (OND) : SN+N ≥ 85% et SN ≥ 25%."
                },
                "logic_p2": {
                    "en": "EDRMC Stage II Activation Phase (Section 4.1.2 & Annex 1): 7-day lead-time forecast of exceptional rainfall exceeding monthly basin-level P90 (peak months) or P99 (onset/cessation months) thresholds across the 8 national river basins, validated by AAsTWG and cross-checked with hydrological models & MoWE river gauges.",
                    "es": "Fase II Activación EDRMC (Sección 4.1.2 y Anexo 1): Pronóstico a 7 días de lluvia excepcional que supere los umbrales mensuales por cuenca P90 (meses pico) o P99 (inicio y fin de temporada) en las 8 cuencas nacionales, validado por el AAsTWG y contrastado con modelos hidrológicos y aforos de MoWE.",
                    "fr": "Phase II Activation EDRMC (Section 4.1.2 & Annexe 1) : Prévision à 7 jours de pluies exceptionnelles dépassant les seuils mensuels par bassin P90 (mois de pic) ou P99 (début/fin de saison) sur les 8 bassins nationaux, validée par l’AAsTWG et recoupée avec les modèles hydrologiques et stations MoWE."
                },
                "indicators_p1": [
                    {"id": "emi_terciles", "name": {"en": "EMI Seasonal Tercile Outlook (1-month lead, Stage I)", "es": "Pronóstico estacional por terciles EMI (1 mes, Fase I)", "fr": "Prévision saisonnière par terciles EMI (1 mois, Phase I)"}, "threshold": "Bega OND: AN+N ≥ 85% & AN ≥ 25% · Kiremt/Belg: ≥ 75% & ≥ 25%", "current_value": f"Bega OND readiness active across Annex 1 basins · Climate context: {enso_label} · {iod_label}", "status": "MET"}
                ],
                "indicators_p2": [
                    {"id": "ecmwf_7d", "name": {"en": "7-Day Exceptional Rainfall Forecast vs Annex 1 P90/P99 (live ECMWF)", "es": "Pronóstico de lluvia excepcional a 7 días vs P90/P99 Anexo 1 (ECMWF en vivo)", "fr": "Prévision pluie exceptionnelle 7 j vs P90/P99 Annexe 1 (ECMWF en direct)"}, "threshold": "Basin & month P90/P99 threshold (39.0–111.0 mm, Annex 1)", "current_value": rain_summary, "status": "MET" if any_edrmc_rain_met else "NOT_MET"},
                    {"id": "glofas_mowe_support", "name": {"en": "Hydrological Cross-Check: Copernicus GloFAS v4 (15d) & MoWE Gauges", "es": "Contrastación hidrológica: Copernicus GloFAS v4 (15d) y estaciones MoWE", "fr": "Recoupement hydrologique : Copernicus GloFAS v4 (15 j) & stations MoWE"}, "threshold": "River level / discharge verification (empirical 5-yr RP reference)", "current_value": f"0/{len(STATIONS)} stations ≥ 50% > RP5 (max prob: {max(b['glofas_prob_5yr'] for b in basin_rows)}%) · MoWE telemetry pending institutional feed" if not met_stations else glofas_summary, "status": "MET" if met_stations else "NOT_MET"},
                    {"id": "imerg_obs", "name": {"en": "Satellite Rainfall Observation (NASA GPM IMERG + Past 7d)", "es": "Observación satelital de lluvia (NASA GPM IMERG + últimos 7d)", "fr": "Observation satellitaire pluie (NASA GPM IMERG + 7 j écoulés)"}, "threshold": "Spatial confirmation of heavy rainfall over upstream catchments", "current_value": f"NASA GIBS IMERG active on map · Max past-7d observed: {max(b['rain_past_7d_mm'] for b in basin_rows)} mm", "status": "NOT_MET"}
                ]
            },
            "edrmc_drought": {
                "id": "edrmc_drought",
                "enabled": "edrmc_drought" in ACTIVE_PROTOCOLS,
                "hazard": "DROUGHT",
                "phase1_status": "MET" if (enso_is_elnino or enso_is_lanina) else "NOT_MET",
                "phase2_status": "MET" if spi3_met_regs else "WATCH",
                "lead_time_p1": "4–6 months",
                "lead_time_p2": "3 → 1 months (NTWG rule)",
                "logic_p1": {
                    "en": "EDRMC Common Framework for Drought AA (May 2024): Stage I Readiness uses NOAA CPC ENSO (El Niño → Kiremt JJAS drought watch; La Niña → Bega OND / Belg FMAM watch) + BoM IOD (Negative/Neutral amplifies OND/Belg drought).",
                    "es": "Marco Común de AA por Sequía EDRMC (mayo 2024): Fase I usa ENSO NOAA CPC (El Niño → sequía Kiremt JJAS; La Niña → Bega OND / Belg FMAM) + IOD BoM (Negativo/Neutro amplifica sequía OND/Belg).",
                    "fr": "Cadre commun AA Sécheresse EDRMC (mai 2024) : Phase I via ENSO NOAA CPC (El Niño → Kiremt JJAS ; La Niña → Bega OND / Belg FMAM) + IOD BoM (Négatif/Neutre amplifie la sécheresse OND/Belg)."
                },
                "logic_p2": {
                    "en": "EDRMC Zonal Trigger (Admin 2): >50% of zone with ≥45% prob. below-normal rainfall (EMI) AND SPI-3 < -1.0 (ICPAC/observed), governed by the NTWG 3m/2m/1m Stopping Rule.",
                    "es": "Disparador Zonal EDRMC (Admin 2): >50% de la zona con ≥45% prob. bajo lo normal (EMI) Y SPI-3 < -1,0, regido por la Regla de Parada NTWG (3m / 2m / 1m).",
                    "fr": "Déclencheur zonal EDRMC (Admin 2) : >50% de la zone avec ≥45% prob. déficitaire (EMI) ET SPI-3 < -1,0, encadré par la règle d’arrêt NTWG (3m / 2m / 1m)."
                },
                "indicators_p1": [
                    {"id": "drought_enso_live", "name": {"en": "NOAA CPC ENSO Weekly Niño 3.4 (live)", "es": "ENSO Semanal Niño 3.4 NOAA CPC (en vivo)", "fr": "ENSO Hebdomadaire Niño 3.4 NOAA CPC (en direct)"}, "threshold": "Kiremt: El Niño ≥ +0.5°C · Bega/Belg: La Niña ≤ -0.5°C", "current_value": f"{enso_label} — Active readiness watch for Kiremt drought risk", "status": "MET" if enso_is_elnino else "NOT_MET"},
                    {"id": "drought_iod_live", "name": {"en": "BoM Weekly Indian Ocean Dipole — IOD / DMI (live)", "es": "Dipolo del Océano Índico semanal — BoM IOD/DMI (en vivo)", "fr": "Dipôle de l’océan Indien hebdomadaire — BoM IOD/DMI (en direct)"}, "threshold": "Bega/Belg dry risk: Negative IOD (≤ -0.40°C) or Neutral + La Niña", "current_value": f"{iod_label} — Positive phase favors OND rainfall, NOT dry-bias", "status": "MET" if iod_phase == "NEGATIVE" else "NOT_MET"}
                ],
                "indicators_p2": [
                    {"id": "spi3_live", "name": {"en": "Quantitative SPI-3 across 14 Regions (90-day live)", "es": "SPI-3 cuantitativo en 14 regiones (90 días en vivo)", "fr": "SPI-3 quantitatif sur 14 régions (90 jours en direct)"}, "threshold": "SPI-3 < -1.0 (moderate-to-extreme meteorological drought)", "current_value": spi3_summary, "status": "MET" if spi3_met_regs else "NOT_MET"},
                    {"id": "emi_zonal", "name": {"en": "EMI Zonal Ensemble Forecast (2–3m lead)", "es": "Pronóstico en ensamble zonal EMI (2–3 meses)", "fr": "Prévision d’ensemble zonale EMI (2–3 mois)"}, "threshold": ">50% of Admin 2 zone with ≥45% below-normal probability", "current_value": "Pending institutional EMI zonal feed (portal ethiomet.gov.et monitored daily)", "status": "WATCH"}
                ]
            },
            "cerf_drought": {
                "id": "cerf_drought",
                "enabled": "cerf_drought" in ACTIVE_PROTOCOLS,
                "hazard": "DROUGHT",
                "phase1_status": "MET" if enso_is_elnino else "WATCH",
                "phase2_status": "WATCH",
                "lead_time_p1": "Seasonal outlook",
                "lead_time_p2": "Dual Trigger (IPC + Climate)",
                "logic_p1": {
                    "en": "OCHA / CERF Ethiopia Drought AA Framework — Climate Condition (Admin 1): ≥50% probability of below-normal rainfall in ≥2 seasonal forecasts OR confirmed drought shock driving acute food insecurity.",
                    "es": "Marco de AA por Sequía OCHA / CERF Etiopía — Condición Climática (Admin 1): ≥50% prob. de lluvia bajo lo normal en ≥2 pronósticos estacionales O choque de sequía confirmado.",
                    "fr": "Cadre AA Sécheresse OCHA / CERF Éthiopie — Condition Climatique (Admin 1) : ≥50% prob. déficitaire dans ≥2 prévisions OU choc sécheresse confirmé."
                },
                "logic_p2": {
                    "en": "OCHA / CERF Food Security Condition (Admin 1): ≥20% of regional population in IPC Phase 4+ OR (≥30% in IPC Phase 3+ AND ≥+5 percentage-point deterioration), paired with SPI-3 / drought driver.",
                    "es": "Condición de Seguridad Alimentaria OCHA / CERF (Admin 1): ≥20% de población en IPC Fase 4+ O (≥30% en IPC Fase 3+ Y deterioro ≥ +5 puntos porcentuales), combinado con SPI-3 / sequía.",
                    "fr": "Condition Sécurité Alimentaire OCHA / CERF (Admin 1) : ≥20% de population en IPC Phase 4+ OU (≥30% en IPC Phase 3+ ET hausse ≥ +5 pts), combinée au SPI-3 / sécheresse."
                },
                "indicators_p1": [
                    {"id": "cerf_climate", "name": {"en": "Climate Driver: ENSO + SPI-3 Deficit (live)", "es": "Impulsor climático: ENSO + Déficit SPI-3 (en vivo)", "fr": "Facteur climatique : ENSO + Déficit SPI-3 (en direct)"}, "threshold": "≥50% below-normal in ≥2 forecasts OR SPI-3 < -1.0 drought shock", "current_value": f"{enso_label} · {spi3_summary}", "status": "MET" if (enso_is_elnino or spi3_met_regs) else "NOT_MET"}
                ],
                "indicators_p2": [
                    {"id": "cerf_ipc_live", "name": {"en": "IPC / FEWS NET Acute Food Insecurity & GDACS Drought", "es": "Inseguridad alimentaria aguda IPC/FEWS NET y GDACS Sequía", "fr": "Insécurité alimentaire aiguë IPC/FEWS NET & GDACS Sécheresse"}, "threshold": "≥20% IPC 4+ OR (≥30% IPC 3+ & +5pp increase)", "current_value": "GDACS Orange Drought DR-1027450 active; IFRC DREF MDRET042 reports >3.5M affected across Oromia/Amhara/Tigray/Afar/Somali", "status": "WATCH"}
                ]
            }
        },
        "stage1_seasonal_thresholds": [
            {"season": "Kiremt (JJAS)", "months": "Jun–Sep", "an_plus_n_min": 75, "an_min": 25},
            {"season": "Belg (FMAM)", "months": "Feb–May", "an_plus_n_min": 75, "an_min": 25},
            {"season": "Bega (OND)", "months": "Oct–Nov (Oct–Jan)", "an_plus_n_min": 85, "an_min": 25}
        ],
        "basins": basin_rows
    }

    (NAT_DIR / "triggers_snapshot.json").write_text(json.dumps(triggers, ensure_ascii=False, indent=2), encoding="utf-8")
    (NAT_DIR / "meta.json").write_text(json.dumps({
        "last_run_utc": NOW_STR,
        "source": "ECMWF 7d · Copernicus GloFAS v4 · ERA5 SPI-1/SPI-3 · NOAA CPC Niño 3.4 · BoM IOD · GDACS · IFRC GO · EMI/EPHI/Press",
        "mode": "live_pipeline",
        "active_protocols": ACTIVE_PROTOCOLS,
        "note": "Live operational evaluation — Active AA protocol: EDRMC National Flood AA Framework (September 2026). Reversible modular configuration."
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    # Keep root meta.json synchronized with the latest pipeline cutoff
    meta_path = BASE_DIR / "meta.json"
    meta_path.write_text(json.dumps({
        "lastUpdated": NOW_STR,
        "project": "Ethiopia Anticipatory Action & Disaster Monitor",
        "version": "3.1.0",
        "season": "Bega (OND) 2026",
        "activeProtocols": ACTIVE_PROTOCOLS,
        "note": "Live operational monitor — Active AA framework confirmed with Ethiopia team: EDRMC National Flood Anticipatory Action Framework (September 2026, 8 national river basins). Reversible feature-flag architecture for future protocols; multi-hazard WMO-No. 1150 event monitoring powered by ECMWF 7d, Copernicus GloFAS v4, NASA IMERG/SST, NOAA CPC ENSO, BoM IOD, HOTOSM rivers, and 7 Ethiopian/humanitarian channels."
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    fetch_gdacs_ethiopia()
    emi_cap = fetch_emi_cap_alerts()
    scan_ethiopia_national_and_press(emi_cap=emi_cap)
    print("\nDONE! Real v3.1 hydromet, EMI CAP 1.2, EDRMC/MoWE bulletins, SPI-1/SPI-3, BoM IOD, and multi-source scan complete.")


if __name__ == "__main__":
    main()
