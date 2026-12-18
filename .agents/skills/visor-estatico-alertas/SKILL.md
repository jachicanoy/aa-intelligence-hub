---
name: visor-estatico-alertas
description: Construye o modifica el visor web estático de un monitor de desastres (HTML único, Leaflet, sin build) con eventos, capas WMS recortadas a la región, pestañas por país, multilingüe, indicadores de frescura y QA reproducible.
---

# Visor estático de alertas

**Autor:** Jerson ACHICANOY · 3iS · diciembre de 2026 · Origen: visor de PRISMA Amazonía

## 1. Decisiones de diseño

| Decisión | Motivo | Costo aceptado |
|---|---|---|
| Un `index.html` con CSS y JS embebidos, **sin framework ni build** | Cualquier persona lo edita en GitHub; Pages lo sirve sin configuración; no hay dependencias que actualizar | Archivo grande con estado global (modularizar con ES modules cuando crezca el equipo) |
| Leaflet (versión fija desde un CDN) | Liviano, estable, maneja WMS/WMTS y GeoJSON | — |
| Datos por `fetch()` relativo, en paralelo | El HTML casi nunca cambia; los datos cambian a diario | — |
| i18n con un diccionario `DICT` por idioma y una función que aplica los textos (`data-i18n`) | Tres idiomas sin librerías | Toda cadena nueva va en los tres idiomas |

## 2. Datos que carga

- **Obligatorios:** `events.json`, `meta.json` y el polígono de la región. Si alguno falla, mostrar un mensaje de error.
- **Opcionales:** capas de focos de calor, alertas nacionales, candidatos e informe vigente. Si alguno falla, la capa queda vacía y el visor sigue funcionando.
- **"Última actualización":** es el **máximo** entre la fecha de eventos y la de cada capa, para que no parezca congelado en días sin eventos.

## 3. Funciones del Monitor

- **Filtros:**
  - país, con zoom a su geometría real;
  - amenaza;
  - prioridad;
  - rango de fechas;
  - **semana móvil de 7 días por defecto** (el rango manual tiene prioridad).
- **Lista de alertas:**
  - un indicador de frescura por evento (≤7, 8–21 y >21 días desde la última confirmación), independiente de la prioridad;
  - clic en la tarjeta para filtrar a ese evento.
- **KPIs de población afectada reportada:** solo cifras publicadas; personas y familias por separado; marca de cifra parcial.
- **Banner de alertas rojas.**
- **Menú de descargas:** CSV filtrado e informes en rutas fijas.

## 4. Capas externas (WMS/WMTS)

- **Por defecto:** apagadas si son pronósticos.
- **Leyenda:** la oficial, pedida con `GetLegendGraphic`. Los parámetros cambian por servidor (versión 1.1.1 o 1.3.0, `SLD_VERSION`): verificarlos con curl.
- **Recorte a la región:** las capas van en un *pane* propio con `clip-path: url(#mascara)`.
  - El `<path>` se calcula con **`map.latLngToLayerPoint`** (coordenadas de capa) y `fill-rule="evenodd"` para los huecos, y se recalcula en `zoomend`/`viewreset`/`resize`.
  - **Error conocido:** con `latLngToContainerPoint` el recorte queda desplazado después de arrastrar el mapa, porque el *pane* vive dentro de `mapPane`, que se traslada.
- **Candidatos no verificados:** se distinguen visualmente (p. ej. violeta punteado).

## 5. Pestañas de fuentes nacionales

- **Visibilidad:** cada fuente nacional tiene su pestaña, visible **solo** cuando el filtro de país coincide. Al cambiar de país, si la pestaña activa se oculta, se vuelve al Monitor.
- **Mapa:** propio, inicializado la primera vez que se abre la pestaña; se llama `invalidateSize()` al mostrarla.
- **Consulta en vivo (modo navegador):**
  - API con *timeout* de 15 s;
  - polígonos como WMS;
  - popup por punto con la API de consulta por ubicación cuando el GeoServer no permite `GetFeatureInfo` entre dominios.
- **Respaldo:** si la consulta en vivo falla, se usa la instantánea del repositorio con el aviso "datos de la última actualización exitosa".
- **Leyenda:** escala común (Alto/Medio/Bajo) con el término nativo de la fuente debajo.

## 6. QA antes de publicar

1. Servidor estático local (`python -m http.server`) con datos reales descargados del sitio.
2. `node --check` del JavaScript extraído de los `<script>`.
3. Playwright en 1400, 900 y 375 px, en los tres idiomas: sin errores de consola, pestañas por país que aparecen y desaparecen, popups y leyendas traducidos.
4. Arrastrar el mapa y hacer zoom para verificar el recorte de las capas WMS.
5. Después del push, verificar en el sitio publicado que el cambio llegó: buscar una cadena nueva en el HTML servido. Si Pages falla por infraestructura, se relanza el job.
6. Registrar el cambio en la bitácora, en el panel "Acerca de" (en todos los idiomas) y en las guías.
