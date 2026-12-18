# Executive & User Guide — Ethiopia Anticipatory Action Monitor (Version 3.1)

**Audience:** Country leadership, Anticipatory Action coordinators (EDRMC, FAO, and AAsTWG partners), humanitarian focal points, and non-technical decision-makers  
**Version:** 3.1 (Live Real Data · Confirmed Active EDRMC Flood AA Framework Sep 2026 · Reversible Modular Design)  
**Last Verified Update:** `17 December 2026 · 23:57 UTC`  
**Viewer Languages:** English (`EN`) · Spanish (`ES`) · French (`FR`)

---

## 1. What Is This Monitor and What Changed in Version 3.1?

The **Ethiopia Anticipatory Action & Disaster Monitor** is an interactive web dashboard built to answer two key operational questions every morning in under two minutes:

1. **Is any official trigger threshold of Ethiopia’s active Flood Anticipatory Action Framework being met today?**
2. **Which verified real-world disasters are currently unfolding across Ethiopia** (floods, drought, earthquakes, or other hazards), and how urgent are they based on confirmed human impact (WMO-No. 1150)?

### Key Update Confirmed with the Ethiopia Team (v3.1)
Following confirmation with the Ethiopia team, the **EDRMC National Flood Anticipatory Action Framework (September 2026)** is currently the **sole active Anticipatory Action protocol**. Version **3.1** therefore:

- **Streamlines the viewer to 4 focused tabs:** **General Monitor**, **EDRMC Floods (2026)**, **Weather Forecast**, and **Methodology & Sources**.
- **Aligns 100% with the official September 2026 EDRMC Framework:** Monitors all **8 national river basins (Annex 1)** (*Abay, Awash, Baro-Akobo, Genale-Dawa, Omo-Gibe, Rift Valley, Tekeze, and Wabi Shebelle*), integrating **Stage I** (EMI seasonal terciles), **Stage II** (7-day exceptional rainfall vs monthly P90/P99 thresholds), **GloFAS v4 / MoWE hydrological cross-checks**, the **4-level Alert Framework**, and the **Day-4 Stopping Mechanism**.
- **Stays 100% reversible if plans change:** Other frameworks (FAO Flood, EDRMC Drought, OCHA/CERF Drought) remain safely built into the codebase behind a reversible toggle so they can be switched back on immediately if confirmed later.

> **Real-Data Guarantee:** Zero values are simulated or manually invented. Every rainfall forecast, river discharge metric, ocean index (ENSO / IOD), satellite overlay, and verified event comes directly from live official sources.

---

## 2. Live Operational Snapshot (`17 December 2026 · 23:57 UTC`)

### Active Protocol Status — EDRMC National Flood AA Framework (Sep 2026)

| Stage | Status Today | Indicative Level | What It Means for Teams Today |
|---|:---:|:---:|---|
| **Stage I — General Readiness (1 month pre-season)** | **TRIGGER MET** | *Advisory* | Bega (OND) seasonal readiness remains active (climate context: El Niño `+3.60 °C` & Positive IOD `+0.41 °C`). |
| **Stage II — Activation (7-day exceptional rainfall)** | **NOT MET** | *Advisory* | **0 of 8 basins** exceed Annex 1 monthly P90/P99 rainfall thresholds (highest 7d ECMWF forecast: **`12.4 mm`** in Omo-Gibe vs `65.0 mm` threshold). Hydrological cross-check also shows `0/8` GloFAS stations exceeding 5-year flood risk (`0%` max). **Maintain routine monitoring; do not trigger activation.** |

### Active & Recent Verified Events (WMO-No. 1150 Multi-Hazard Scale)

While EDRMC Flood is the sole active AA protocol today, the monitor continues tracking confirmed disasters across all hazards for complete situational awareness:

- **RED Alert — El Niño-Driven Drought (`ONGOING`):** Affecting Oromia, Amhara, Tigray, Afar, and Somali with **3,500,000 people affected** reported (GDACS `DR-1027450` & IFRC `MDRET042`, active).
- **Closed historical record — Gamo Zone Floods & Landslides (`ENDED · 31 Jul 2026`):** Occurred in March 2026 in South Ethiopia (**96 fatalities**, **11,000 displaced**; GDACS `FL-1103798` & IFRC GO `#7841` / DREF `MDRET041`, concluded 31 July 2026). Excluded from the active 30d/90d windows; retained only in full history (`All`).
- **GREEN Alert — M4.6 Earthquake near Metahara (`ENDED`):** Awash-Fentale corridor (17 Nov 2026), no fatalities reported (GDACS / USGS).

---

## 3. How the EDRMC National Flood AA Framework (Sep 2026) Works in Plain Language

The framework specifically targets **riverine floods** across Ethiopia’s 8 major basins using a two-stage trigger:

1. **Stage I — General Readiness (1 month before the season):** Triggered when the Ethiopian Meteorological Institute (**EMI**) seasonal outlook reaches the historical risk benchmark (`≥ 75%` Normal + Above-Normal and `≥ 25%` Above-Normal for **Kiremt** & **Belg**; `≥ 85%` and `≥ 25%` for **Bega**). This initiates AAsTWG coordination, supplier checks, and prepositioning.
2. **Stage II — Activation (7 days before impact):** Triggered when a 7-day forecast predicts **exceptional rainfall** exceeding the basin’s monthly threshold (**P90** during peak rainy months or **P99** during season onset/end, ranging from `39.0` to `111.0 mm` in Annex 1), validated by the AAsTWG and cross-checked with river levels (MoWE / GloFAS v4).
3. **Alert Levels & Day-4 Stopping Mechanism:** Operations follow 4 clear levels (*Advisory → Watch → Activation → Implementation*). Within the 7–0 day implementation window, high-regret actions are reviewed on **day 4** and stopped if real-time observations confirm flood risk has subsided.

---

## 4. Two-Minute Walkthrough of the Dashboard

1. **Start on `General Monitor`:** Review the active EDRMC Flood framework card, key live indicators (basins above P90/P99, GloFAS stations, ENSO, and IOD), and active RED alerts.
2. **Switch language (`EN / ES / FR`)** at the top right.
3. **Adjust the time window (`7d | 30d | 90d | All`)** — defaults to **30 days** with optional custom dates.
4. **Open `EDRMC Floods (2026)`:** Inspect the **8-basin Annex 1 table** (past 7d rain, 7d ECMWF forecast, monthly P90/P99 thresholds, and GloFAS v4 cross-check), the Stage I EMI table, and the SOP / Day-4 Stop Mechanism panel. Click any row to zoom directly to that river station on the map.
5. **Toggle contextual layers with one click:** Major rivers, GloFAS rain forecast, NASA GPM IMERG satellite rainfall, optional SPI overlays, or unverified GDACS candidates.
6. **Use `Legend guide` and `Download`** to review color meanings or export filtered events to CSV.

---

## 5. Transparency on National Channels (`17 December 2026`)

The monitor tests 7 Ethiopian and humanitarian channels every day and displays their live health transparently:
- **Online today (4/7):** Ethiopian Meteorology Institute (**EMI**), **IFRC GO / Ethiopian Red Cross**, **OCHA ReliefWeb**, and ***The Ethiopian Reporter***.
- **Temporarily unreachable today (3/7):** **EDRMC**, **MoWE**, and **EPHI**. Outages are flagged openly while keeping direct **Google Flood Hub** and **Copernicus GloFAS** links active so monitoring never stops.
