# Patrones reales del original (PRISMA Amazonía)

## IDEAM (Colombia): servidor, archivos estáticos

- **Hidrología:** shapefile de alertas vigentes (`/ospa/Alertas/modelos/hidrologia/`), filtrado por área hidrográfica Amazonas.
- **Deslizamientos e incendios:** CSV por municipio **sin geometría**, unidos por código DANE a una capa de referencia de 40 municipios (IGAC/MinAmbiente), versionada en el repositorio.
- **Codificación:** los archivos vienen en `latin1`.
- **Fuente descartada:** un CSV que no se actualizaba desde junio, aunque seguía publicado.
- **Niveles:** Alto = actuar, Medio = prepararse, Bajo = estar informado.

## SENAMHI (Perú): navegador, API + WMS

- **API:** `https://servicios.senamhi.gob.pe/api/`, con CORS abierto.
  - `hydrology/warnings`: puntos por estación con lat/lon y nivel 2/3/4.
  - `risks/weather-warnings`: lista de avisos, sin geometría.
  - `risks/weather-warnings/{id}`: un mapa por día, con un enlace WFS.
  - `risks/weather-warnings/by-location?latitude=&longitude=`: avisos que aplican a un punto.
- **WMS de IDESEP:** `https://idesep.senamhi.gob.pe/geoserver/ows`.
  - `g_aviso:view_aviso` responde con `viewparams=qry:<número>_<mapa>_<año>` y `cql_filter=cod_even<>13`; sin `viewparams` la capa sale vacía.
  - `g_acti_quebrada:view_av_activ_qdra`: activación de quebradas, con fecha del día.
  - `g_09_03:09_03_999_03_001_513_0000_00_00`: FWI, con fecha del día.
- **Bloqueos:**
  - Los runners de GitHub reciben *timeout* (filtro por IP de origen), mientras que desde Colombia responde.
  - GeoServer no admite CORS, tiene `X-Frame-Options: SAMEORIGIN` y no acepta JSONP. Por eso el popup se arma con la API `by-location`.
- **Descartadas:** capas de movimientos en masa (3 polígonos sin fecha) y capas vacías.
- **Niveles:** Extrema/Fuerte/Moderada → Alto/Medio/Bajo; se usan los colores oficiales `#ff0000`/`#ffa500`/`#ffff00`.

## GDACS (global): servidor, candidatos

- **Tipos:** FL, DR y VO (WF lo cubre FIRMS).
- **Consulta:** 90 días, 100 por página, pausa de 0,4 s entre llamadas.
- **Verificación:** con el polígono y por nombre de subdivisión.
- **Emparejamiento:** 21 días / 150 km con los eventos existentes.
- **Filtro:** solo candidatos con cifras tipo Sendai.

## NASA FIRMS (global): servidor, capa

- **Fuentes:** VIIRS NOAA-20 y NOAA-21 NRT (375 m); la llave va como *secret*.
- **Recorte:** consulta por caja envolvente y recorte al polígono.
- **Ventana:** 7 días.
- **Rendimiento:** se agrega a celdas de 0,25° si un día supera 1500 puntos.
- **Red:** se fuerza IPv4 por fallos de DNS en los runners.
