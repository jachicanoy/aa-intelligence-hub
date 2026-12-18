# Skills portables para replicar un observatorio de eventos de desastre

**Autor:** Jerson ACHICANOY · Information Management & GIS Expert · 3iS · diciembre de 2026
**Origen:** PRISMA Amazonía, Observatorio de Riesgos de la Cuenca Amazónica (ECHO-DP Amazonas, CO35)

Este paquete describe, en un formato independiente del proveedor de IA, cómo construir, operar y traspasar un observatorio de eventos de desastre como PRISMA Amazonía. Cada carpeta es una *skill*: un `SKILL.md` con instrucciones, más referencias, plantillas o scripts. El formato (Markdown con encabezado YAML `name` + `description`) es el estándar abierto de Agent Skills. Cualquier asistente que lea Markdown puede usarlo.

## Las skills

| Skill | Para qué sirve | Quién la usa |
|---|---|---|
| `monitor-eventos-diario` | Corrida diaria: buscar, verificar, deduplicar, clasificar y escribir eventos | Agente de IA programado (modelo rápido y económico) |
| `fuentes-oficiales-pipeline` | Integrar una fuente nacional o internacional (API, WMS/WFS, archivos) como capa o como candidatos | Desarrollador con IA de razonamiento |
| `visor-estatico-alertas` | Construir y mantener el visor web estático (Leaflet, i18n, capas, frescura) | Desarrollador con IA de razonamiento |
| `informe-trimestral-eventos` | Datos deterministas y narrativa del informe periódico, con aprobación humana | Analista con IA |
| `operacion-y-traspaso` | Revisión diaria, diagnóstico de fallas, correcciones manuales y traspaso | Persona responsable del sistema |

## Principios que comparten todas

1. **La unidad de información es el evento**, no la noticia: ID permanente, actualización en vez de duplicado.
2. **Nunca inventar** coordenadas, URL ni cifras; las cifras de impacto son solo las reportadas.
3. **Lo que se puede programar no se le pide a la IA.** La IA busca, verifica, deduplica y redacta; los scripts descargan, recortan, agregan y validan.
4. **La IA lee índices, no historiales, y escribe deltas, no artefactos completos.** Así el costo depende de los eventos del día y no de la edad del proyecto.
5. **Un escritor por archivo.** Cada archivo del repositorio tiene un solo proceso autorizado a escribirlo.
6. **Sin servidores propios:** repositorio Git como base de datos versionada, CI (GitHub Actions) como motor, hosting estático como visor.
7. **Una alerta, un aviso o una detección satelital no es un evento confirmado.** Las capas derivadas nunca crean ni modifican eventos.

## Cómo cargarlas en distintas IA

| Plataforma | Cómo usar el paquete |
|---|---|
| Claude (claude.ai, Claude Code, API) | Subir cada carpeta como Skill; el `description` decide cuándo se activa |
| ChatGPT (GPT personalizado / Projects) | Pegar el `SKILL.md` de la tarea en las instrucciones y subir `references/` y `scripts/` como archivos de conocimiento |
| Gemini (Gems / NotebookLM) | Instrucciones del Gem = `SKILL.md`; referencias como archivos adjuntos |
| Agentes propios (LangChain, OpenAI Agents SDK, Copilot, etc.) | `SKILL.md` como prompt de sistema de la tarea; `scripts/` como herramientas; validar siempre con `validar_eventos.py` antes de publicar |
| Ejecución sin agente (Actions + API de un modelo) | El workflow llama al modelo con el `SKILL.md` como instrucción y aplica el resultado solo si pasa la validación |

**Capacidades mínimas que necesita el agente de la corrida diaria:** búsqueda web, lectura de páginas, lectura y escritura de archivos, y `git` (o un conector con permiso de escritura limitado a un repositorio). Sin escritura al repositorio, el agente puede entregar los JSON y una persona o un workflow los sube.

## Parámetros a definir al replicar

Región y polígono oficial · países · prefijo de ID (`AMZ` en el original) · idiomas del público · fuentes nacionales por país · horario de la corrida (zona horaria) · cuenta institucional dueña de la tarea programada · repositorio y responsables (mínimo dos administradores).
