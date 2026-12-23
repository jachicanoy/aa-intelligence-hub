# Documentos de Referencia y Protocolos — `Ethiopia_Monitor`

## Protocolo Oficial Vigente (Activo en el Monitor v3.1)

Confirmado con el equipo de Etiopía como el **único marco de Acción Anticipatoria vigente** actualmente en el monitor:

- **[`Ethiopia Flood AA Framework 2026.pdf`](Ethiopia%20Flood%20AA%20Framework%202026.pdf)** — *Ethiopian Disaster Risk Management Commission (EDRMC): National Flood Anticipatory Action Framework for Ethiopia (September 2026)*.
  - **Alcance:** Inundaciones fluviales (*riverine floods*) en **8 cuencas nacionales** (Anexo 1: Abay, Awash, Baro-Akobo, Genale-Dawa, Omo-Gibe, Rift Valley, Tekeze, Wabi Shebelle).
  - **Fase I (Preparación General):** Terciles estacionales EMI con 1 mes de antelación (Kiremt/Belg: `SN+N ≥ 75%` y `SN ≥ 25%`; Bega: `SN+N ≥ 85%` y `SN ≥ 25%`).
  - **Fase II (Activación):** Pronóstico de lluvia excepcional a 7 días superando los umbrales mensuales **P90/P99** del Anexo 1 (`39.0–111.0 mm`), validado por el AAsTWG y contrastado con modelos hidrológicos y estaciones de MoWE.
  - **Gobernanza y SOPs:** 4 niveles indicativos de alerta (*Advisory → Watch → Activation → Implementation*), **Mecanismo de Parada al Día 4** para acciones *high-regret* y revisión post-acción (AAR) en 30 días.

---

## Marcos de Referencia Inactivos (Conservados de Forma Reversible)

Los siguientes documentos se conservan en la carpeta solo como **referencia histórica/técnica** mientras se mantengan desactivados en el monitor (`ACTIVE_PROTOCOLS = ["edrmc_flood"]` en `scripts/update_real_data.py`). Su código en el monitor es **100% reversible** y puede reactivarse en cualquier momento si el equipo de Etiopía confirma su vigencia:

- `Ethiopia Flood Trigger FAO.docx` — Protocolo de inundaciones FAO (desactivado temporalmente).
- `Simplified Flood Anticipatory Action Framework_ Ethiopia_June 2025_V2.pdf` — Versión simplificada anterior (Junio 2025, sustituida por el marco nacional de septiembre de 2026).
- `Ethiopia Disaster Risk Management Commission_Common Framework for Drought AA 310524_version007 (002).docx` — Marco común de sequía EDRMC (Mayo 2024, desactivado temporalmente).
- `CERF Ethiopia Anticipatory Action Framework.pdf` — Marco de sequía OCHA/CERF (desactivado temporalmente).

---

## Entregables del Monitor (`docs/entregables/`)

Contiene los documentos técnicos, guías ejecutivas no técnicas y presentaciones del monitor en **español e inglés** (`.md`, `.docx`, `.pptx`), alineados a la versión **3.1**.
