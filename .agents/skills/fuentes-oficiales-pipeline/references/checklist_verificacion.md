# Checklist de verificación de una fuente (antes de integrarla)

- [ ] URL exacta del recurso (no la portada) y tipo: API JSON / WMS / WFS / shapefile / CSV / PDF.
- [ ] Respuesta real descargada y guardada como muestra (fecha y hora de la prueba).
- [ ] Codificación correcta (UTF-8 o latin1) y nombres de campos.
- [ ] **Vigencia:** campo de fecha presente y con valores recientes, comparado en al menos dos días distintos.
- [ ] Geometría presente, o clave para unirla a una capa de referencia oficial.
- [ ] Sistema de referencia (EPSG) y orden de coordenadas.
- [ ] Escala de niveles de la fuente y su significado oficial (para armonizar sin perder el término original).
- [ ] Acceso desde la CI (curl en un workflow de prueba) y desde el navegador (fetch en la consola).
- [ ] Cabeceras CORS, X-Frame-Options y soporte JSONP (define si el visor puede pedir el detalle de un punto).
- [ ] Licencia o condiciones de uso; si exige clave, cuenta institucional.
- [ ] Tamaño de la respuesta y tiempo de descarga (para el recorte y la simplificación).
- [ ] Decisión documentada: integrar como capa, como candidatos o descartar.
