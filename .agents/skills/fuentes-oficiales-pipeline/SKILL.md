---
name: fuentes-oficiales-pipeline
description: Integra una fuente oficial (API JSON, WMS/WFS, shapefile o CSV) a un monitor de desastres como capa o como candidatos. Cubre verificación en vivo, recorte a la región, armonización de niveles, workflow de CI y consulta desde el navegador cuando el servidor bloquea la CI.
---

# Integración de fuentes oficiales

**Autor:** Jerson ACHICANOY · 3iS · diciembre de 2026 · Origen: PRISMA Amazonía (IDEAM, SENAMHI, GDACS, NASA FIRMS)

Usa esta skill para sumar al monitor un servicio meteorológico, hidrológico o de gestión del riesgo, o un sistema global de alertas. Regla de modelo: **una alerta, un aviso o una detección no es un evento.** La fuente alimenta una **capa** (lo que muestra el visor) o una lista de **candidatos** (lo que revisa el agente diario). Nunca escribe en `Events/` ni en `Impacts/`.

## 1. Verificar la fuente en vivo antes de escribir código

Usa `references/checklist_verificacion.md`. Lo mínimo:

1. **URL real y formato:** API JSON, WMS/WFS, shapefile, CSV o PDF.
2. **Codificación:** algunos servicios entregan `latin1`, no UTF-8.
3. **Fecha real de actualización:** consultar atributos de fecha vía WFS, la API o los metadatos. **Una capa sin fecha verificable no se integra como alerta.** Una fuente que dejó de actualizarse se descarta aunque siga respondiendo.
4. **Geometría:** si no la tiene, identificar la clave para cruzarla con una capa de referencia (p. ej. código municipal oficial).
5. **Acceso:**
   - ¿Responde desde la CI (GitHub Actions)?
   - ¿Responde desde el navegador (CORS)?
   - ¿Permite incrustarse en otra página (X-Frame-Options)?
   - ¿Acepta JSONP?
   - ¿Pide clave? En ese caso, registrarla con cuenta institucional, nunca personal.

## 2. Elegir la arquitectura

| Situación | Arquitectura | Ejemplo real |
|---|---|---|
| La CI alcanza la fuente | **Servidor:** workflow programado que descarga, recorta y escribe `<FUENTE>_Alerts/*.geojson` + `meta.json` | IDEAM, GDACS, FIRMS |
| La CI no la alcanza (filtro por IP), pero la API tiene CORS y el mapa sirve WMS | **Navegador:** el visor consulta la API en vivo y pide los polígonos como WMS; una instantánea del servidor queda de **respaldo** | SENAMHI |
| Ni la CI ni el navegador | Un equipo o servidor en la región con salida permitida, o un acuerdo con el proveedor para habilitar el acceso | — |

**En todos los casos:**

- mostrar la fecha y hora del dato;
- avisar cuando el dato tenga más de 24 h o venga del respaldo;
- si la fuente falla, conservar la última instantánea válida, **nunca** publicar una capa vacía por error.

## 3. Procesar (patrón común)

1. Descargar con reintentos y *timeout* corto. Antes, comprobar que el servidor sea alcanzable; si no, emitir un aviso y salir sin escribir.
2. Normalizar: codificación, tipos y coordenadas en WGS84 con orden [lon, lat].
3. Recortar al polígono oficial con `shapely`: puntos con `contains`, polígonos con `intersection`; simplificar a unos 500 m y redondear a 4 decimales.
4. Armonizar niveles a una escala común para el usuario (Alto/Medio/Bajo), **conservando el término original** de la fuente.
5. Escribir una instantánea completa: un día sin alertas da una capa vacía, y eso es válido.
6. Escribir `meta.json` con la hora de la corrida y los conteos.

Plantilla: `templates/fetch_fuente_plantilla.py`. Workflow: `templates/workflow_plantilla.yml`, con grupo de concurrencia **propio** y reintento de `pull --rebase` + `push`.

## 4. Candidatos para el agente (fuentes globales)

- Filtrar por tipo de amenaza útil y por ventana de tiempo. En el original, GDACS FL/DR/VO con ventana de 90 días.
- Verificar la geografía con el polígono **y** con el nombre de la subdivisión. Cuidado con coincidencias parciales de texto: "Mato Grosso do Sul" no es "Mato Grosso".
- Emparejar con eventos existentes por tiempo y distancia (original: 21 días / 150 km) y marcar `POSSIBLE_UPDATE` o `POSSIBLE_NEW_EVENT`.
- Guardar solo candidatos con cifras útiles. Para el agente siempre cuentan como `SINGLE_SOURCE`.

## 5. Visor

En el visor, la fuente va en una pestaña o capa propia, visible solo cuando aplica (p. ej. al filtrar por el país de la fuente). Lleva su leyenda, popups trilingües y la nota "son avisos de amenaza, no eventos confirmados". Detalles en la skill `visor-estatico-alertas`.

## 6. Documentar

Registrar en la bitácora:

- URLs exactas, parámetros y codificación;
- capas descartadas y por qué;
- restricciones de acceso;
- fecha de verificación.

Agregar la fuente a la lista de fuentes por país.

Patrones reales (IDEAM, SENAMHI, GDACS, FIRMS): `references/patrones_reales.md`.
