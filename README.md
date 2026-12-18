# Ethiopia Anticipatory Action & Disaster Monitor (`v3.1`)

Interactive, zero-build operational monitor for Ethiopia aligned with the confirmed active **EDRMC National Flood Anticipatory Action Framework (September 2026)** and the global **WMO-No. 1150** multi-hazard impact-based event tracking standard.

- **Live Web Viewer (GitHub Pages):** `https://jachicanoy.github.io/aa-intelligence-hub/`
- **Languages:** English (`EN`) · Español (`ES`) · Français (`FR`)
- **Automated Daily Updates:** GitHub Actions (`.github/workflows/update-monitor.yml`) runs daily at **06:00 UTC** (`09:00 EAT`) and can also be triggered manually via **Actions → Run workflow**.

---

## Active Protocol & Reversible Modular Architecture

- **Confirmed active framework:** **EDRMC National Flood Anticipatory Action Framework for Ethiopia (September 2026)** — riverine floods across **8 national river basins (Annex 1)**: *Abay, Awash, Baro-Akobo, Genale-Dawa, Omo-Gibe, Rift Valley, Tekeze, and Wabi Shebelle*.
  - **Stage I — General Readiness (1 month pre-season):** EMI seasonal tercile probabilities (`Kiremt / Belg: AN+N ≥ 75% & AN ≥ 25%`; `Bega: AN+N ≥ 85% & AN ≥ 25%`).
  - **Stage II — Activation (7-day lead time):** 7-day forecast of exceptional rainfall exceeding monthly basin-level **P90/P99** thresholds (`39.0–111.0 mm`, Annex 1), validated by the AAsTWG and cross-checked with hydrological models & MoWE river gauges.
  - **SOPs & Governance:** 4-level indicative alert flow (*Advisory → Watch → Activation → Implementation*) and **Day-4 Stopping Mechanism** for high-regret actions.
- **Reversible protocol configuration:** Additional frameworks (`fao_flood`, `edrmc_drought`, `cerf_drought`) remain built into `scripts/update_real_data.py` and `index.html` behind `ACTIVE_PROTOCOLS = ["edrmc_flood"]`. To re-enable any framework in the future, add its key to `ACTIVE_PROTOCOLS` and re-run `scripts/update_real_data.py`.

---

## Repository Structure

| Path | Purpose |
|---|---|
| `index.html` | Single-file static web viewer (Leaflet 1.9.4, EN/ES/FR, dynamic protocol tabs) |
| `scripts/update_real_data.py` | Standard-library Python live data pipeline (ECMWF 7d, Copernicus GloFAS v4, ERA5 SPI-1/SPI-3, NOAA Niño 3.4, BoM IOD, GDACS, 7 Ethiopian/humanitarian channels) |
| `National_Alerts/` | Live hydrometeorological, trigger, SPI, and 7-channel health JSON/GeoJSON snapshots |
| `Events/` & `Impacts/` | One auditable JSON per verified event/impact (validated via `validar_eventos.py`) |
| `events.json` & `meta.json` | Consolidated indexes consumed by the viewer |
| `data/geo/` | Ethiopia ADM0, ADM1, 12 river basins, and 1,127 named rivers (HDX/HOTOSM) |
| `docs/` | Active official PDF (`Ethiopia Flood AA Framework 2026.pdf`), reference archive (`docs/README.md`), and v3.1 deliverables (`docs/entregables/` in ES & EN) |
| `.github/workflows/update-monitor.yml` | Daily CI pipeline (06:00 UTC) + event schema validation |
| `.agents/skills/` | Portable Agent Skills for daily event monitoring, official data pipelines, viewer QA, and handover |

---

## Local Usage

```bash
# 1. Refresh all live scientific, climate, and multi-source feeds
python scripts/update_real_data.py

# 2. Validate verified Events/ and Impacts/ schemas
python .agents/skills/monitor-eventos-diario/scripts/validar_eventos.py --repo .

# 3. Preview locally
python -m http.server 8765
# Open http://127.0.0.1:8765/index.html
```
