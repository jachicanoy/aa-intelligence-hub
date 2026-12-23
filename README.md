# AA Intelligence Hub — Multi-Country Anticipatory Action & Disaster Monitor

Live portal: **[https://jachicanoy.github.io/aa-intelligence-hub/](https://jachicanoy.github.io/aa-intelligence-hub/)**

Plataforma estática multipaís (sin build, Leaflet + HTML + Python CI diario en GitHub Actions) para monitorear protocolos oficiales de **Acción Anticipatoria (AA)** y eventos verificados de **Respuesta de Emergencia** bajo estándares **WMO-No. 1150** y la arquitectura de **PRISMA Amazonía**.

## Países activos

| País | Ruta del Visor | Acción Anticipatoria (AA) Activa | Respuesta / Monitoreo Multiamenaza |
| :--- | :--- | :--- | :--- |
| **🇪🇹 Etiopía** | [`/ethiopia/`](https://jachicanoy.github.io/aa-intelligence-hub/ethiopia/) | **EDRMC National Flood AA Framework (Sep 2026)** — 8 cuencas nacionales (ECMWF 7d P90/P99 + Copernicus GloFAS RP2/RP5/RP10) | Avisos EMI CAP 1.2, boletines EDRMC & MoWE, GDACS, IFRC GO, ReliefWeb, esquema incremental 49 campos |
| **🇨🇴 Colombia** | [`/colombia/`](https://jachicanoy.github.io/aa-intelligence-hub/colombia/) | **Protocolo AA Sequía/El Niño FAO–MADR (Jul 2026)** — **ACTIVO únicamente en La Guajira** (Riohacha, Maicao, Uribia, Fonseca; armonizado con CRC `sEAP2023CO01` / IFRC `#7984`) | **Respuesta Activa (separada de AA):** Incendios **Tolima** (IDEAM ICV `bart.ideam.gov.co`, NASA FIRMS VIIRS, Copernicus GWIS FWI) y Terremoto M 7,4 **Chocó** (`EQ-2026-000146-COL`, USGS, IFRC GO `#8055`) |

## Estructura del repositorio

```text
aa-intelligence-hub/
├── index.html                           # Portada multipaís del Hub (ES/EN, KPIs en vivo)
├── ethiopia/                            # Monitor de Etiopía (v3.1, 100% autocontenido)
│   ├── index.html
│   ├── Events/ · Impacts/ · National_Alerts/ · GDACS_Candidates/ · data/geo/
│   ├── scripts/update_real_data.py
│   └── docs/entregables/
├── colombia/                            # Monitor de Colombia (v1.0, 4 pestañas especializadas)
│   ├── index.html
│   ├── Events/ · Impacts/ · IDEAM_Alerts/ · National_Alerts/ · GDACS_Candidates/
│   ├── firms_hotspots.json · events.json · meta.json
│   └── scripts/update_colombia_data.py
└── .github/workflows/update-monitor.yml # Actualización automática diaria (06:00 UTC)
```

## Principios operativos

1. **Separación AA vs. Respuesta:** En Colombia, la Acción Anticipatoria por sequía está activa exclusivamente en **La Guajira**, mientras que los incendios en **Tolima** y el terremoto en **Chocó** se registran y visualizan como **Respuesta de Emergencia**.
2. **Avisos vs. Eventos:** Las capas oficiales de alerta diaria (IDEAM `bart.ideam.gov.co`, EMI CAP, GloFAS, NASA FIRMS, USGS) no crean ni reemplazan eventos confirmados en `Events/`.
3. **100% datos reales:** Cero cifras sintéticas; personas y familias se contabilizan por separado y las metas de AA nunca se cargan como población afectada confirmada.
