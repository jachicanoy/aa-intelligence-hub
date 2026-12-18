# Re-verificación y cierre por amenaza

| Amenaza | Re-verificar cada | Cierre |
|---|---|---|
| Pronóstico (cualquiera) | 3–7 días | Ventana vencida sin confirmación → `ENDED` por caducidad, sin afirmar que no ocurrió |
| Sismo | — | `ENDED` de inmediato, salvo riesgo secundario (réplicas, deslizamiento, tsunami) |
| Lluvia extrema, tormenta, inundación repentina | 7 días | Priorizar el cierre a los 14 días, solo con fuente |
| Inundación de río, deslizamiento | 14 días | Priorizar el cierre a los 30 días, solo con fuente |
| Incendio forestal | 7–10 días | Focos satelitales de los últimos 14 días como señal, nunca como prueba única |
| Sequía | 30 días | Solo con fuente |
| Deforestación | 30–60 días | Condición estructural |

**Silencio prolongado:** si un evento supera el doble de su umbral sin una novedad real y la búsqueda del día no encuentra nada, se agrega **una sola vez** la nota `SIN RESPALDO TRAS MÚLTIPLES INTENTOS (<fecha>)` en todos los idiomas.

- La nota no cambia `EVENT_STATUS` ni `ALERT_PRIORITY`.
- Si la frase ya existe en el evento, no se repite. Esto evita bucles de auto-actualización.

**Retención en el visor:** los eventos `ENDED` salen del visor 90 días después de su última actualización. Siguen para siempre en el historial de Git.
