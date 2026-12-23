# Ethiopia Flood AA — Phase 2 Technical Calibration Report
**Google Flood Hub Coverage Audit & Copernicus GloFAS v4 Historical Backtesting (1997–2025)**

*Prepared for: FAO / EDRMC Ethiopia Flood Anticipatory Action Trigger Design (Bega OND 2026 & Multi-Season Calibration)*
*Date: 2026-12-23 · Evidence scripts & outputs versioned in `ethiopia/scripts/backtest_glofas.py` and `ethiopia/data/backtest/`*

---

## Executive Summary — Decision-Ready Findings

1. **Google Flood Hub (`sites.research.google/floods`) CANNOT be used as an operational Phase 2 trigger inside Ethiopia.**
   * Live inspection on **2026-12-23** confirmed **0 high-confidence gauges**, **0 low-confidence gauges**, and **0 flash-flood coverage hexagons** inside Ethiopia's interior across all 6 tested basins (**Wabi Shebelle, Genale-Dawa, Baro-Akobo, Omo-Gibe, Awash, Abay/Blue Nile**).
   * Only a few `Lower-confidence` virtual `subhybas_*` gauges exist *outside or strictly on the international border* (Somalia, Kenya, South Sudan).
   * **Recommendation:** Remove `OR Google Flood Hub` from Ethiopia Phase 2 Activation logic. Anchor Phase 2 on **Copernicus GloFAS (upgrading to v5 via CEMS when available) + MoWE station levels + ECMWF/EMI rainfall**.
2. **Annual-Maxima GloFAS v4 `RP5` misses Belg and Bega (OND) floods (`0/7` Wabi Shebelle, `0/2` Genale-Dawa, `0/8` Baro-Akobo) due to seasonality bias.**
   * Switching from **Annual RP5** to **Seasonal Return Periods (`Belg / Kiremt / Bega`)** immediately restores detection across all 4 priority basins (lifting POD from `0% → 28.6%` in Wabi Shebelle, `0% → 50.0%` in Genale-Dawa, `0% → 25.0%` in Baro at Seasonal RP3, and `33.3% → 66.7%` in Lower Omo).
3. **High nominal FAR (`0.83–0.94`) against GDACS/DFO alone reflects catalog under-reporting, NOT pure model error.**
   * GDACS/DFO only records **2–8 major floods per basin across 29 years** (missing many woreda-level riverine events in Somali, Gambella and South Omo). Before locking activation funds, re-run `ethiopia/scripts/backtest_glofas.py --edrmc-csv <path>` once **EDRMC / DesInventar** woreda records and multi-year **FloodScan / Sentinel-1** extents are supplied.
4. **Lower Omo (Omorate) requires mandatory MoWE / EEP Gibe III–Koysha dam-release confirmation.**
   * GloFAS v4 simulates unregulated inflows and does not represent Gibe III (commissioned late 2015) or Koysha reservoir release schedules.

---

## Part 1 — Google Flood Hub Ethiopia Gauge Inventory (Verified Live 2026-12-23)

* **Source inspected:** Public Google Flood Hub (`https://sites.research.google/floods/l/8.5/39.5/6`) — both default high-confidence mode and `Extended coverage / Lower-confidence gauges (?layers=1)` at zoom 9–10, plus the official **Coverage map** tab.
* **API access check:** `floodforecasting.googleapis.com/v1/gauges:searchGaugesByArea` returns `HTTP 403 PERMISSION_DENIED` without a whitelisted Google Cloud Project key (`developers.google.com/flood-forecasting`, CC BY 4.0). Even with an API key, the underlying Ethiopia coverage matches Flood Hub's Coverage Map (**0 gauges inside Ethiopia**).
* **Visual evidence saved:** [`ethiopia/docs/google_flood_hub_ethiopia_evidence.png`](./google_flood_hub_ethiopia_evidence.png)

### Coverage Map Summary (Official Flood Hub Layers)
| Coverage Layer | Ethiopia Interior | Neighboring Countries (Sudan, S. Sudan, Kenya, Somalia, Eritrea) |
| :--- | :---: | :--- |
| **Riverine — High confidence (verified)** | **0 hexagons / 0 gauges** | Active coverage stopping cleanly at Ethiopia borders (e.g., Beledweyne, Ad-Damazin, Mandera) |
| **Riverine — Low confidence (`?layers=1`)** | **0 hexagons / 0 gauges** | Dense coverage outside borders |
| **Flash Flood (within 24h)** | **0 hexagons** | Active outside Ethiopia borders |

### Basin-by-Basin Inventory & Nearest Cross-Border Gauges
| Basin (Target Reach) | Interior Ethiopia Gauges (Verified / Low-Conf) | Nearest Cross-Border Gauge (Reference Only — Outside Ethiopia) | Status | Thresholds (Warn / Danger / Extreme, m³/s) | Operational Verdict |
| :--- | :---: | :--- | :--- | :---: | :--- |
| **Wabi Shebelle** *(Gode: 5.93, 43.53)* | **0 / 0** | `subhybas_1122041060` (`4.731, 44.527`, downstream in Somalia) | Lower-confidence (`HYBAS`) | `1 / 2 / 6` | **Not usable** (downstream outside Ethiopia, unverified) |
| **Genale-Dawa** *(Dolo Ado: 4.18, 42.13)* | **0 / 0** | `subhybas_1121036630` (`4.248, 40.844`, Dawa border ETH–KEN) | Lower-confidence (`HYBAS`, 42,682 km²) | `166 / 247 / 395` | **Not usable as primary** (border tributary only, unverified) |
| **Baro-Akobo** *(Gambella: 8.18, 34.63)* | **0 / 0** | `subhybas_1121997130` (`7.740, 33.481`, Akobo border ETH–SSD) | Lower-confidence (`HYBAS`, 20,200 km²) | `276 / 362 / 462` | **Not usable for Baro/Gambella** (Akobo border only, unverified) |
| **Omo-Gibe** *(Omorate: 4.88, 36.03)* | **0 / 0** | `subhybas_1121025710` (`4.656, 35.902`, Kenya/Ilemi border) | Lower-confidence (`HYBAS`, 10,026 km²) | `24 / 39 / 65` | **Not usable** (outside Lower Omo mainstem, unverified) |
| **Awash** *(Dubti)* & **Abay** *(Bahir Dar)* | **0 / 0** | Nearest gauges across border in Djibouti / Sudan | — | — | **Not usable** |

**Multi-gauge (*k of n*) rule conclusion:** Because `n = 0` inside all 4 priority Ethiopian basins, no *k-of-n* rule can be defined for Google Flood Hub in Ethiopia. Re-verify only if Google officially announces Ethiopia country onboarding on Flood Hub.

---

## Part 2 — Copernicus GloFAS v4 Historical Backtesting (1997–2025)

* **Hydrological dataset:** Daily Copernicus GloFAS v4 (`seamless_v4` via Open-Meteo Flood API, **29 complete years: 1997–2025**, 10,592 days/station; note that Open-Meteo `seamless_v4` starts in 1997, not 1991).
* **Historical flood catalog:** GDACS / Dartmouth Flood Observatory (DFO) Ethiopia archive (`1991–2025`, 51 valid basin-attributed floods after excluding 2 invalid out-of-region coords), spatially joined to `ethiopia/data/geo/ethiopia_basins.geojson`.
* **Declustering & matching rule:** Consecutive exceedance days separated by `< 30 days` are grouped into one independent **Trigger Episode**. A Hit (`TP`) occurs when a basin flood overlaps the episode within `[-21 days, +15 days]`.
* **Reproducible files:**
  * Script: `ethiopia/scripts/backtest_glofas.py`
  * Machine-readable audit: `ethiopia/data/backtest/glofas_backtest_results.json`
  * Calibration CSV table: `ethiopia/data/backtest/glofas_backtest_summary.csv`

### 2.1 Annual-Maxima Return Period Performance (`1997–2025`, Priority 4 Basins)

| Basin (Reporting Point) | Floods (`97–25`) | RP Level | Threshold (m³/s) | Triggers (`10y rate`) | TP / FP / FN | POD (Hit Rate) | FAR | CSI | Median Onset Lead / Rise-to-Peak |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Wabi Shebelle** *(Gode)* | 7 *(2 OND)* | **RP2** | 1,100.5 | 15 *(5.2/10y)* | 1 / 14 / 6 | `0.143` | `0.933` | `0.048` | +25d / 15d |
| | | **RP3** | 1,136.6 | 11 *(3.8/10y)* | 1 / 10 / 6 | `0.143` | `0.909` | `0.059` | +19d / 9d |
| | | **RP5** | **1,263.7** | 6 *(2.1/10y)* | 0 / 6 / 7 | **`0.000`** | `1.000` | `0.000` | — |
| | | **RP10** | 1,348.0 | 3 *(1.0/10y)* | 0 / 3 / 7 | `0.000` | `1.000` | `0.000` | — |
| **Genale-Dawa** *(Dolo Ado)* | 2 *(2 OND)* | **RP2** | 1,852.5 | 18 *(6.2/10y)* | 1 / 17 / 1 | `0.500` | `0.944` | `0.053` | −11d / 2d |
| | | **RP3** | 2,176.7 | 10 *(3.5/10y)* | 1 / 9 / 1 | **`0.500`** | `0.900` | `0.091` | −12d / 1d |
| | | **RP5** | **2,305.8** | 6 *(2.1/10y)* | 0 / 6 / 2 | **`0.000`** | `1.000` | `0.000` | — |
| **Baro-Akobo** *(Gambella)* | 8 *(0 OND)* | **RP2** | 1,765.0 | 16 *(5.5/10y)* | 1 / 15 / 7 | `0.125` | `0.938` | `0.043` | −2d / 0d |
| | | **RP3** | 1,922.1 | 11 *(3.8/10y)* | 0 / 11 / 8 | `0.000` | `1.000` | `0.000` | — |
| | | **RP5** | **2,022.0** | 6 *(2.1/10y)* | 0 / 6 / 8 | **`0.000`** | `1.000` | `0.000` | — |
| **Omo-Gibe** *(Omorate — regulated)* | 3 *(0 OND)* | **RP2** | 4,110.5 | 17 *(5.9/10y)* | 2 / 15 / 1 | `0.667` | `0.882` | `0.111` | −3.5d / 0.5d |
| | | **RP3** | 4,496.8 | 10 *(3.5/10y)* | 1 / 9 / 2 | `0.333` | `0.900` | `0.083` | +5d / 1d |
| | | **RP5** | **4,580.4** | 6 *(2.1/10y)* | 1 / 5 / 2 | `0.333` | `0.833` | `0.125` | +5d / 1d |
| | | **RP10** | 5,175.1 | 3 *(1.0/10y)* | 1 / 2 / 2 | `0.333` | `0.667` | `0.200` | +4d / 0d |

> **Lead time clarification:** Because Open-Meteo `seamless_v4` historical reanalysis is deterministic (no archived 15-day hindcast ensemble), the *Onset Lead* above measures hydrograph threshold-crossing vs. catalog report date. In real-time operations, Copernicus GloFAS ensemble forecasts add **+7 to +10 days** of forecast lead time ahead of the river crossing day.

---

### 2.2 Critical Hydrological Finding: Seasonal Return Periods (`Belg / Kiremt / Bega`) Outperform Annual RP5

Annual maxima are dominated by the wettest single season (e.g., Kiremt JJAS in Wabi Shebelle; Oct peak in Baro), masking severe **Belg (FMAM)** and **Bega (OND)** floods:

| Basin | Seasonal **Belg** RP5 (m³/s) | Seasonal **Kiremt** RP5 (m³/s) | Seasonal **Bega (OND)** RP5 (m³/s) | Annual RP5 POD → **Seasonal RP5 POD** | Notable Historical Floods Recovered by Seasonal Thresholds |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Wabi Shebelle (Gode)** | **640.2** | 1,263.7 | **1,110.7** | `0.0%` → **`28.6%`** *(42.9% at Seas. RP2)* | Recovers **Apr–Jun 2005 ORANGE** (`748.9 m³/s`, > Belg RP10) & **Oct 2019 Bega** (`1,240.7 m³/s`, > Bega RP10) |
| **Genale-Dawa (Dolo Ado)** | 2,176.7 | 1,654.8 | **1,944.4** | `0.0%` → **`50.0%`** | Recovers **Oct 1997 RED El Niño** (`2,242.9 m³/s`, > Bega RP5) |
| **Baro-Akobo (Gambella)** | **1,354.2** | **1,732.8** | 1,962.4 | `0.0%` → **`12.5%`** *(25.0% at Seas. RP3)* | Recovers **Aug–Nov 2022 ORANGE** (`1,765.0 m³/s`, > Kiremt RP5) & **May 2020 Belg** (`1,354.2 m³/s`, = Belg RP5) |
| **Omo-Gibe (Omorate)** | **3,340.9** | **4,139.0** | 4,517.6 | `33.3%` → **`66.7%`** | Recovers **May 2018** (`5,713.8 m³/s`) & **May 2020** (`4,167.7 m³/s`) |

### 2.3 Lower Omo Dam-Regulation Diagnostic (Gibe III & Koysha)
* **Pre-Gibe III (1997–2015):** Mean annual max = `3,940.1 m³/s` (max `5,175.1 m³/s`).
* **Post-Gibe III (2016–2025):** Mean annual max = `4,495.9 m³/s` (max `5,713.8 m³/s`).
* Because GloFAS v4 does not explicitly simulate Gibe III / Koysha gate operations, **Lower Omo triggers must require MoWE / Ethiopian Electric Power (EEP) dam release confirmation** before releasing activation funds.

### 2.4 Why Nov 2023 Somali Flood (`GDACS-1102308`) Showed `637.3 m³/s` at Gode
During OND 2023, heavy El Niño rainfall fell largely across the **middle/lower Somali sub-catchments (Kelafo, Mustahil, Fafan, Shabelle border)** below Gode's upstream drainage pixel. This highlights why combining **GloFAS mainstem discharge** with **EDRMC Stage II 7-day basin rainfall (ECMWF/EMI)** is essential to catch both upstream river waves and lower-basin convective flooding.

---

## Part 3 — Recommended Next Steps Before Attaching Activation Money

1. **Update Phase 2 table in the FAO Trigger Document:**
   * **Drop Google Flood Hub** for Ethiopia (attach [`google_flood_hub_ethiopia_evidence.png`](./google_flood_hub_ethiopia_evidence.png)).
   * Replace single **Annual RP5** with **Seasonal RP3–RP5 (`Bega OND` / `Belg` / `Kiremt`)** per basin in GloFAS (and test **GloFAS v5** reforecast ensemble hindcasts directly via Copernicus CEMS/CDS to quantify true 7–10 day probabilistic lead time).
   * Add a secondary lower-reach reporting point in Wabi Shebelle (**Kelafo / Mustahil** downstream of Gode) to capture lower-basin OND events like Nov 2023.
2. **Re-run backtest with EDRMC / DesInventar + FloodScan (`1998–2024`):**
   * Once Sworo / EDRMC provides the internal woreda flood CSV (`basin,start_date,end_date,source,name`), run:
     ```bash
     python ethiopia/scripts/backtest_glofas.py --edrmc-csv path/to/edrmc_desinventar_floods.csv
     ```
   * This will replace global GDACS/DFO catalog gaps with local ground truth and yield final operational **POD, FAR, CSI**, and **Stop Criterion** calibration.
