# Documento Técnico de Arquitectura, Protocolo Vigente y Verificación — Versión 3.1

**Proyecto:** Monitor de Acción Anticipatoria y Desastres — Etiopía (`Ethiopia_Monitor`)  
**Versión:** 3.1 (100% datos reales en vivo · Protocolo oficial vigente EDRMC Inundaciones Sep 2026 · Arquitectura modular reversible)  
**Corte operativo verificado:** `2026-12-17 23:57 UTC`  
**Alcance geográfico:** República Democrática Federal de Etiopía (14 regiones Admin-1 · 12 cuencas hidrográficas · 1,127 ríos nombrados · 8 cuencas/estaciones del Anexo 1 EDRMC)  
**Marco oficial vigente confirmado con el equipo de Etiopía:**
1. **EDRMC National Flood Anticipatory Action Framework for Ethiopia (September 2026)** — Único protocolo de Acción Anticipatoria activo actualmente en el monitor (inundaciones fluviales en **8 cuencas nacionales**, Anexo 1).
2. **Estándar multiamenaza WMO-No. 1150** para registro, deduplicación y priorización basada en impacto de eventos verificados en todo el país.

> **Arquitectura modular reversible:** Los marcos adicionales previamente implementados (**FAO Flood AA**, **EDRMC Drought 2024** y **OCHA / CERF Drought**) se conservan en el código base y están desactivados de forma reversible mediante la bandera `ACTIVE_PROTOCOLS = ["edrmc_flood"]` en `scripts/update_real_data.py`. Si el equipo de Etiopía confirma la activación de otros marcos en el futuro, basta con añadir su identificador a esa lista y ejecutar el pipeline.

---

## 1. Resumen ejecutivo técnico (cambios clave en v3.1)

La versión **3.1** alinea completamente el monitor con la confirmación oficial del equipo de Etiopía: **el Marco Nacional de Acción Anticipatoria por Inundaciones de EDRMC (septiembre de 2026) es el único protocolo AA vigente por el momento**, manteniendo una arquitectura limpia y reversible ante futuras actualizaciones.

| Capacidad | Versión 3.0 | Versión 3.1 (Actual) |
|---|---|---|
| **Protocolos AA visibles** | 4 protocolos simultáneos (FAO Flood, EDRMC Flood, EDRMC Drought, OCHA/CERF) | **1 protocolo oficial activo:** **EDRMC National Flood AA Framework (Sep 2026)** en **4 pestañas limpias** (Monitor General, EDRMC Inundaciones 2026, Pronóstico, Metodología) |
| **Reversibilidad** | Pestañas fijas en HTML | **Configuración reversible por bandera** (`ACTIVE_PROTOCOLS` en `update_real_data.py` → `triggers_snapshot.json` → visibilidad dinámica en `index.html`) |
| **Fidelidad al marco EDRMC Sep 2026** | Referencia mixta con Kiremt 2025 y prioridades FAO | **Alineación exacta al PDF oficial (Sep 2026):** alcance de **inundaciones fluviales**, **8 cuencas del Anexo 1**, **Fase I** terciles EMI, **Fase II** lluvia excepcional 7d P90/P99, **4 niveles indicativos de alerta** (*Advisory → Watch → Activation → Implementation*) y **Mecanismo de Parada al Día 4** (*high-regret*) |
| **Contrastación hidrológica** | Separada en pestaña FAO | **Integrada directamente en la pestaña EDRMC** como verificación hidrológica de apoyo (**Copernicus GloFAS v4** TR5 1991–2025 + ensamble 15d y enlaces directos a MoWE / Google Flood Hub) |
| **Resiliencia del pipeline** | Timeout de GDACS detenía la corrida completa | Reintento y manejo tolerante a fallos en GDACS para garantizar que la corrida diaria y el escaneo de 7 canales siempre finalicen con código `0` |
| **Contexto climático y multiamenaza** | ENSO, IOD, SPI-3/1 y 7 canales activos | Se mantienen **100% en vivo** (NOAA Niño 3.4 `+3.60 °C`, BoM IOD `+0.41 °C`, SPI-3/1 opcionales en mapa, eventos WMO-No. 1150 y 7 canales nacionales/humanitarios) |

> **Verificación crítica de autenticidad:** El sistema **no contiene datos simulados ni valores inventados**. Toda serie de precipitación, caudal, índice climático, capa satelital, evento verificado y chequeo de disponibilidad proviene de APIs oficiales y archivos JSON/GeoJSON auditables generados el `2026-12-17 23:57 UTC`.

---

## 2. Arquitectura del sistema y flujo de datos

El monitor utiliza una arquitectura **estática sin compilación (*zero-build*)**: un único cliente web (`index.html` + Leaflet 1.9.4) consume archivos JSON/GeoJSON locales generados por `scripts/update_real_data.py` (Python biblioteca estándar), junto con capas WMS/WMTS en vivo recortadas a Etiopía.

```text
Fuentes Oficiales en Vivo (APIs & Feeds)
 ├── Open-Meteo ECMWF (lluvia observada 7d + pronóstico 7d vs P90/P99 Anexo 1 EDRMC)
 ├── Copernicus GloFAS v4 (Open-Meteo Flood API: 1991–2025 RP5 + ensamble 15d)
 ├── ERA5 1992–2025 + Open-Meteo (SPI-3 / SPI-1 contextual en 14 regiones)
 ├── NOAA CPC Weekly SST (wksst9120.for -> Niño 3.4) & BoM Weekly IOD (DMI)
 ├── GDACS GeoJSON API (candidatos Etiopía, con manejo resiliente de timeout)
 └── 7 Canales Nacionales / Humanitarios / Prensa (EMI, EDRMC, MoWE, EPHI, IFRC GO, ReliefWeb RSS, Reporter)
            │
            ▼  scripts/update_real_data.py (ACTIVE_PROTOCOLS = ["edrmc_flood"])
 Repositorio Git (datos auditables en JSON / GeoJSON)
 ├── data/geo/           -> boundary, admin1 (15), basins (12), rivers (1,127)
 ├── National_Alerts/    -> triggers_snapshot (con active_protocols), gauges,
 │                          glofas_return_periods, spi_regions, sources_status
 ├── GDACS_Candidates/   -> candidates.json (10 candidatos reales)
 ├── Events/ & Impacts/  -> 1 JSON por evento/impacto (validado por validar_eventos.py)
 └── events.json / meta.json -> índice consolidado (v3.1.0)
            │
            ▼  fetch() en navegador + Capas WMS/WMTS en vivo
 Visor Estático (index.html · EN / ES / FR · 4 Pestañas Activas)
 ├── Esri Light Gray Canvas (mapa base) + OSM / Satélite
 ├── Copernicus GloFAS WMS (AccRainEGE + FloodSummary1_30)
 ├── NASA GIBS WMTS (GPM IMERG Precipitation + MUR SST Anomaly)
 └── Copernicus GWIS WMS (FWI incendios)
```

---

## 3. Estructura de pestañas activas (v3.1)

| # | Pestaña visible | Función | Ámbito geográfico | Capas sincronizadas por defecto |
|---|---|---|---|---|
| 1 | **Monitor General** | Tarjeta ejecutiva del marco vigente EDRMC Flood (Sep 2026) + mapa multiamenaza + eventos WMO-1150 + estado de 7 canales | Todo el país (14 regiones · 8 cuencas) | Límite nacional, 8 cuencas EDRMC, red de ríos, estaciones, eventos verificados |
| 2 | **EDRMC Inundaciones (2026)** | Evaluación completa Fase I + Fase II del Marco Nacional EDRMC (Sep 2026), tabla de 8 cuencas del Anexo 1, tabla Fase I EMI y SOPs (4 niveles + Parada al Día 4) | 8 cuencas nacionales (Anexo 1) | 8 cuencas EDRMC, 302 ríos principales, 8 estaciones con lluvia 7d y contraste GloFAS, **GloFAS AccRainEGE** y **NASA GPM IMERG** |
| 3 | **Pronóstico (Windy)** | Mapa meteorológico interactivo ECMWF centrado en Etiopía | Nacional | Lluvia y tormentas, lluvia acumulada, temperatura y viento |
| 4 | **Metodología y Fuentes** | Documentación del marco vigente EDRMC (Sep 2026), configuración reversible, escala WMO-No. 1150 y trazabilidad de fuentes | Nacional | Auditoría transparente de endpoints y gobernanza |

---

## 4. Evaluación en vivo del marco vigente (`2026-12-17 23:57 UTC`)

### 4.1 Estado general del EDRMC National Flood AA Framework (Sep 2026)

| Etapa / Componente | Estado en vivo | Nivel indicativo | Evidencia cuantitativa verificada (`2026-12-17 23:57 UTC`) |
|---|:---:|:---:|---|
| **Fase I — Preparación General (1 mes antes)** | **SE CUMPLE** (`MET`) | *Advisory* | Preparación estacional Bega (OND) activa conforme a terciles EMI (umbral Bega: `SN+N ≥ 85%` y `SN ≥ 25%`; Kiremt/Belg: `≥ 75%` y `≥ 25%`). Contexto climático: NOAA Niño 3.4 **`+3.60 °C`** (`09DEC2026`) y BoM IOD **`+0.41 °C`** (sem. `2026-12-07` a `2026-12-13`, fase `POSITIVE`). |
| **Fase II — Activación (lluvia excepcional 7d)** | **NO SE CUMPLE** (`NOT_MET`) | *Advisory* | **0 de 8 cuencas** superan los umbrales mensuales P90/P99 del Anexo 1 (máximo pronosticado ECMWF 7d: **`12.4 mm`** en Omo-Gibe frente a `65.0 mm` Nov P99). |
| **Contrastación hidrológica (GloFAS v4 / MoWE)** | **NO SE CUMPLE** (`NOT_MET`) | Apoyo | **0 de 8 estaciones** alcanzan probabilidad ≥ 50% de superar el periodo de retorno de 5 años (`RP5`, máx. `0%`). Telemetría MoWE enlazada para verificación directa. |

### 4.2 Umbrales oficiales del Anexo 1 y evaluación en vivo de las 8 cuencas

Todos los umbrales P90 (meses pico) y P99 (meses de inicio y fin de temporada) provienen directamente del **Anexo 1 (págs. 37–39)** del *EDRMC National Flood Anticipatory Action Framework for Ethiopia (September 2026)*:

| Cuenca (Punto de monitoreo) | Lluvia pas. 7d (`mm`) | Pron. ECMWF 7d (`mm`) | Umbral activo ref. (`mm`) | Caudal actual / Pico 15d (`m³/s`) | RP5 GloFAS (`m³/s`) | Prob. > RP5 | Estado Fase II |
|---|---:|---:|---|---:|---:|---:|:---:|
| **Wabi Shebelle** (Gode) | 0.3 | 0.0 | Nov: 63.0 (P99) | 64.6 / 64.6 | 1,249.9 | 0% | `NOT_MET` |
| **Genale-Dawa** (Dolo Ado) | 9.8 | 0.6 | Nov: 89.0 (P99) | 76.3 / 76.3 | 2,299.4 | 0% | `NOT_MET` |
| **Baro-Akobo** (Gambella) | 0.1 | 0.4 | Oct: 88.0 (P99) | 46.5 / 46.5 | 2,002.6 | 0% | `NOT_MET` |
| **Omo-Gibe** (Omorate) | 0.8 | 12.4 | Nov: 65.0 (P99) | 521.4 / 521.4 | 4,555.2 | 0% | `NOT_MET` |
| **Awash** (Dubti) | 1.1 | 1.0 | Oct: 65.0 (P99) | 6.3 / 11.6 | 1,283.7 | 0% | `NOT_MET` |
| **Abay / Blue Nile** (Bahir Dar) | 0.0 | 1.5 | Oct: 67.0 (P99) | 107.9 / 107.9 | 1,260.8 | 0% | `NOT_MET` |
| **Rift Valley** (Bilate / Lake Abaya) | 1.3 | 3.1 | Nov: 69.0 (P99) | 0.4 / 0.4 | 5.5 | 0% | `NOT_MET` |
| **Tekeze** (Embamadre) | 0.0 | 0.2 | Oct: 61.0 (P99) | 186.5 / 186.5 | 3,267.9 | 0% | `NOT_MET` |

### 4.3 Gobernanza, niveles de alerta y Mecanismo de Parada al Día 4 (SOPs EDRMC Sep 2026)

- **Marco Indicativo de Alerta y Activación (Sección 8.2, p. 32):**
  1. **Advisory** (*Riesgo elevado* — MoWE y EMI): actualización técnica y monitoreo.
  2. **Watch** (*Pre-activación / Preparación* — AAsTWG): reunión de coordinación y preparación.
  3. **Activation** (*Umbral alcanzado* — EDRMC / RDRMCs): emisión oficial del *trigger statement* y activación de acciones anticipatorias.
  4. **Implementation** (*Ventana 7–0 días* — Nivel subnacional y socios): despliegue operativo completo de acciones anticipatorias.
- **Mecanismo de Parada al Día 4 (Sección 5.3–5.4, pp. 22–24):** Las acciones de alto compromiso (*high-regret*) se evalúan y detienen en el **cuarto día** de la ventana de implementación (7–0 días) si el monitoreo en tiempo real muestra reducción del riesgo. La desactivación formal corresponde a EDRMC por consenso del AAsTWG, seguida de una Revisión Post-Acción (**AAR**) en los 30 días posteriores.

---

## 5. Monitoreo multicanal en Etiopía y eventos verificados (WMO-No. 1150)

### 5.1 Estado en vivo de los 7 canales monitoreados (`2026-12-17 23:57 UTC`)

| Canal | Categoría | Estado en vivo | Detalle verificado |
|---|---|:---:|---|
| **Ethiopian Meteorology Institute (EMI)** | Meteorología Nacional | `ONLINE` | HTTP 200 (`ethiomet.gov.et`) |
| **IFRC GO / Ethiopian Red Cross (ERCS)** | Humanitario Oficial | `ONLINE` | HTTP 200 · 5 emergencias activas/recientes |
| **OCHA ReliefWeb Ethiopia RSS** | Humanitario ONU | `ONLINE` | HTTP 200 · 5 actualizaciones del `17 Dec 2026` |
| **The Ethiopian Reporter RSS** | Prensa Verificada | `ONLINE` | HTTP 200 (`thereporterethiopia.com/feed/`) |
| **Ethiopian DRM Commission (EDRMC)** | Gestión de Riesgo | `OFFLINE` | Error de resolución DNS (`drmfss.gov.et`) |
| **Ministry of Water and Energy (MoWE)** | Hidrología Nacional | `OFFLINE` | Error de resolución DNS (`mowe.gov.et`) |
| **Ethiopian Public Health Institute (EPHI)** | Salud Pública | `OFFLINE` | HTTP 403 Forbidden (`ephi.gov.et`) |

### 5.2 Eventos verificados en repositorio (`Events/` e `Impacts/`)

| ID Evento | Amenaza | Región / Cuenca | Prioridad WMO-1150 | Estado | Impacto verificado | Fuentes auditadas |
|---|---|---|:---:|:---:|---|---|
| `ETH-20261208-001` | Sequía (El Niño) | Oromia, Amhara, Tigray, Afar, Somali | **RED** | `ONGOING` | **3,500,000** personas afectadas | GDACS `DR-1027450` + IFRC DREF `MDRET042` |
| `ETH-20261208-003` | Inundaciones y deslizamientos (Mar 2026) | South Ethiopia (Zona Gamo) | **RED** *(histórico)* | `ENDED` *(cierre 2026-07-31)* | **96** fallecidos · **11,000** desplazados | GDACS `FL-1103798` + IFRC GO `#7841` (`MDRET041`) |
| `ETH-20261208-002` | Sismo M4.6 | Oromia (Metahara / Awash-Fentale) | **GREEN** | `ENDED` | Sin víctimas fatales reportadas | GDACS `EQ-1577962` + USGS |

---

## 6. Control de calidad (QA) End-to-End verificado (v3.1)

- **Validación estructural de eventos:** `validar_eventos.py --repo .` → **`Revisados: 3 eventos, 2 impactos. Errores: 0`**.
- **Ejecución completa del pipeline:** `scripts/update_real_data.py` → **código de salida `0`** (`2026-12-17 23:57 UTC`), generando todos los JSON/GeoJSON y actualizando `meta.json` (`v3.1.0`).
- **Verificación en navegador real (`1440×900`):**
  - `consoleErrors`: **`0`** errores JS.
  - **Barra de 4 pestañas activas:** Verificada visualmente (`General Monitor`, `EDRMC Floods (2026)`, `Weather Forecast`, `Methodology & Sources`), sin solapamiento y con las 3 pestañas inactivas ocultas limpiamente vía `[hidden]`.
  - **Pestaña EDRMC Floods (2026):** Verificada en **EN** y **ES** con las 8 cuencas del Anexo 1, tabla Fase I EMI, marco de 4 niveles de alerta y Mecanismo de Parada al Día 4 sin desbordamiento.

---

## 7. Cómo reactivar protocolos adicionales si cambia el alcance

Cuando el equipo de Etiopía confirme formalmente la reactivación o incorporación de otro marco (por ejemplo, sequía o un protocolo interagencial de inundaciones):

1. Abrir `scripts/update_real_data.py` y editar la constante `ACTIVE_PROTOCOLS` (valores válidos: `"edrmc_flood"`, `"fao_flood"`, `"edrmc_drought"`, `"cerf_drought"`).
2. Ejecutar `python scripts/update_real_data.py` para regenerar `National_Alerts/triggers_snapshot.json` y `meta.json`.
3. `index.html` detectará automáticamente la nueva lista `active_protocols` y mostrará las pestañas, tarjetas ejecutivas, leyendas y KPIs correspondientes sin modificar código del visor.
