# Guía Ejecutiva y de Usuario — Monitor de Acción Anticipatoria de Etiopía (Versión 3.1)

**Para:** Equipos directivos, coordinadores de Acción Anticipatoria (EDRMC, FAO y socios del AAsTWG), puntos focales humanitarios y tomadores de decisiones  
**Versión:** 3.1 (Datos reales en vivo · Protocolo oficial vigente EDRMC Inundaciones Sep 2026 · Arquitectura modular reversible)  
**Última actualización verificada:** `17 de diciembre de 2026 · 23:57 UTC`  
**Idiomas disponibles en el visor:** Inglés (`EN`) · Español (`ES`) · Francés (`FR`)

---

## 1. ¿Qué es este monitor y qué cambió en la Versión 3.1?

El **Monitor de Acción Anticipatoria y Desastres de Etiopía** es un tablero web interactivo diseñado para responder dos preguntas operativas cada mañana en menos de dos minutos:

1. **¿Se está cumpliendo hoy algún umbral oficial del marco vigente de Acción Anticipatoria por Inundaciones de EDRMC?**
2. **¿Qué emergencias reales y verificadas están ocurriendo en Etiopía** (inundaciones, sequía, sismos u otras amenazas) y cuál es su prioridad según el impacto humano (escala WMO-No. 1150)?

### Cambio principal confirmado con el equipo de Etiopía (v3.1)
Tras la confirmación con el equipo en Etiopía, el **Marco Nacional de Acción Anticipatoria por Inundaciones de EDRMC (septiembre de 2026)** es el **único protocolo de Acción Anticipatoria vigente** por el momento. Por ello, la versión **3.1**:

- **Simplifica el tablero a 4 pestañas claras:** **Monitor General**, **EDRMC Inundaciones (2026)**, **Pronóstico (Windy)** y **Metodología y Fuentes**.
- **Se enfoca en el protocolo oficial vigente:** Evalúa las **8 cuencas nacionales del Anexo 1** (*Abay, Awash, Baro-Akobo, Genale-Dawa, Omo-Gibe, Rift Valley, Tekeze y Wabi Shebelle*), integrando la **Fase I** (terciles estacionales EMI), la **Fase II** (lluvia excepcional a 7 días frente a umbrales P90/P99), la **contrastación hidrológica GloFAS v4 / MoWE**, los **4 niveles de alerta** y el **Mecanismo de Parada al Día 4**.
- **Es 100% reversible si el panorama cambia:** Los otros marcos (FAO Inundaciones, EDRMC Sequía y OCHA/CERF Sequía) no se eliminaron del sistema; quedaron desactivados mediante una configuración reversible para poder reactivarlos de inmediato si el equipo de Etiopía los confirma más adelante.

> **Garantía de veracidad:** Ningún número en el monitor es inventado ni simulado. Todos los valores de lluvia, caudal, índices climáticos (ENSO / IOD) y eventos humanitarios provienen de fuentes oficiales en vivo.

---

## 2. Situación operativa actual (`17 de diciembre de 2026 · 23:57 UTC`)

### Estado del protocolo vigente — EDRMC National Flood AA Framework (Sep 2026)

| Etapa | Estado hoy | Nivel indicativo | ¿Qué significa hoy para los equipos? |
|---|:---:|:---:|---|
| **Fase I — Preparación General (1 mes antes)** | **SE CUMPLE** | *Advisory* | La preparación estacional de la temporada Bega (OND) se mantiene activa (contexto climático: El Niño `+3.60 °C` e IOD Positivo `+0.41 °C`). |
| **Fase II — Activación (lluvia excepcional 7 días)** | **NO SE CUMPLE** | *Advisory* | **0 de 8 cuencas** superan los umbrales mensuales P90/P99 del Anexo 1 (máximo pronosticado para los próximos 7 días: **`12.4 mm`** en Omo-Gibe frente a `65.0 mm` de umbral). Tampoco hay señales de crecida en GloFAS (`0/8` estaciones, prob. máx. `0%`). **Mantener monitoreo rutinario; no activar desembolso.** |

### Eventos verificados activos y recientes (Escala Multiamenaza WMO-No. 1150)

Aunque el único protocolo AA activo hoy es el de inundaciones de EDRMC, el monitor sigue registrando emergencias verificadas de cualquier amenaza para ofrecer conciencia situacional completa:

- **Alerta ROJA — Sequía impulsada por El Niño (`EN CURSO`):** Afecta Oromia, Amhara, Tigray, Afar y Somali, con **3,500,000 personas afectadas** reportadas (GDACS `DR-1027450` e IFRC `MDRET042`, activa).
- **Registro histórico cerrado — Inundaciones y deslizamientos en la Zona Gamo (`FINALIZADO · 31 jul 2026`):** Ocurrió en marzo de 2026 en South Ethiopia (**96 fallecidos** y **11,000 desplazados**; GDACS `FL-1103798` e IFRC GO `#7841` / DREF `MDRET041`, cerrada el 31 de julio de 2026). No aparece en la ventana activa de 30d/90d; se conserva solo en el historial completo (`Todo`).
- **Alerta VERDE — Sismo M4.6 cerca de Metahara (`FINALIZADO`):** Corredor Awash-Fentale (17 nov 2026), sin víctimas reportadas (GDACS / USGS).

---

## 3. Cómo funciona el Marco Nacional de Inundaciones EDRMC (Sep 2026) en lenguaje sencillo

El marco está diseñado específicamente para **inundaciones fluviales** (*riverine floods*) en las 8 cuencas principales de Etiopía y funciona en dos etapas:

1. **Fase I — Preparación General (1 mes antes de la temporada):** Se activa cuando el pronóstico estacional por terciles del Instituto Meteorológico de Etiopía (**EMI**) alcanza el umbral histórico de riesgo (`≥ 75%` Normal+Sobre lo Normal y `≥ 25%` Sobre lo Normal en **Kiremt** y **Belg**; `≥ 85%` y `≥ 25%` en **Bega**). Permite convocar al **AAsTWG**, revisar acuerdos con proveedores y preposicionar suministros.
2. **Fase II — Activación (7 días antes del impacto):** Se activa cuando el pronóstico a 7 días prevé **lluvia excepcional** por encima del umbral mensual de la cuenca (**P90** en los meses pico de lluvia o **P99** al inicio y final de la temporada, entre `39.0` y `111.0 mm` según el Anexo 1), validado por el AAsTWG y contrastado con niveles de río (MoWE / GloFAS v4).
3. **Niveles de alerta y Mecanismo de Parada al Día 4:** El marco avanza en 4 niveles (*Advisory → Watch → Activation → Implementation*). Dentro de la ventana de implementación (7 a 0 días antes de la crecida), las acciones de alto costo o riesgo (*high-regret*) se revisan al **4.º día** y se detienen si el monitoreo en tiempo real confirma que el peligro disminuyó.

---

## 4. Recorrido rápido de 2 minutos por el visor

1. **Abra `Monitor General`:** Revise de un vistazo la tarjeta del marco vigente EDRMC, los indicadores clave (cuencas bajo umbral, estaciones GloFAS, ENSO e IOD) y las alertas rojas activas.
2. **Elija el idioma (`EN / ES / FR`)** en la esquina superior derecha.
3. **Ajuste la ventana temporal (`7d | 30d | 90d | Todo`)** — por defecto abre en **30 días** y permite fechas personalizadas.
4. **Entre a `EDRMC Inundaciones (2026)`:** Consulte la tabla de las **8 cuencas del Anexo 1** (lluvia pasada 7d, pronóstico ECMWF 7d, umbrales P90/P99 y contraste GloFAS v4), los umbrales de Fase I y la caja de SOPs / Parada al Día 4. Haga clic en cualquier fila para enfocar esa estación en el mapa.
5. **Active capas opcionales con un clic:** Ríos principales, lluvia pronosticada GloFAS, lluvia satelital NASA GPM IMERG, anomalías climáticas SPI o candidatos GDACS.
6. **Use `Guía de leyendas` y `Descargar`** para consultar siglas/colores o exportar los eventos filtrados a CSV.

---

## 5. Transparencia sobre fuentes nacionales (`17 de diciembre de 2026`)

El monitor audita automáticamente todos los días la disponibilidad de 7 fuentes oficiales y humanitarias:
- **En línea hoy (4/7):** Instituto Meteorológico de Etiopía (**EMI**), **IFRC GO / Cruz Roja Etíope**, **OCHA ReliefWeb** y ***The Ethiopian Reporter***.
- **Fuera de línea temporalmente hoy (3/7):** **EDRMC**, **MoWE** y **EPHI**. En lugar de ocultar estas caídas, el monitor las muestra con transparencia y mantiene enlaces directos a **Google Flood Hub** y **Copernicus GloFAS** para garantizar continuidad operativa.
