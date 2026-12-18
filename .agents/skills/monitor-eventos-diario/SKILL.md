---
name: monitor-eventos-diario
description: Corrida diaria de un monitor de eventos de desastre. Busca, verifica, deduplica, clasifica y escribe eventos como un JSON por evento en un repositorio Git, con prioridad basada en impacto (WMO-No. 1150).
---

# Monitor diario de eventos de desastre

**Autor:** Jerson ACHICANOY · 3iS · diciembre de 2026 · Origen: PRISMA Amazonía

Esta skill define una corrida diaria completa. La unidad es el **evento** (un fenómeno físico), no la noticia. El agente solo escribe en `Events/` e `Impacts/`; todo lo demás lo generan procesos deterministas. Se recomienda un modelo rápido y económico: la tarea es repetitiva, corre 365 veces al año y su calidad depende de seguir reglas, no de razonamiento creativo.

## 0. Parámetros (completar al replicar)

| Parámetro | Valor en el original | Al replicar |
|---|---|---|
| Repositorio y rama | `3iS-Global/echo_dp_amazon_monitor`, `main` | Repositorio del proyecto |
| Prefijo de ID | `AMZ` | 3 letras de la región |
| Región | Cuenca amazónica en Bolivia, Brasil, Colombia, Ecuador, Perú y Venezuela | Región y países |
| Polígono oficial | `amazon_basin_project.geojson` | Polígono del proyecto |
| Idiomas | ES, PT, EN | Idiomas del público |
| Candidatos automáticos | `GDACS_Candidates/candidates.json` | Los que existan |
| Hora de la corrida | 09:00 America/Bogota | Después de que corran los procesos de fuentes |

El país no basta: el evento debe estar dentro del polígono o tener conexión directa con él. Si la geografía es dudosa, `AMAZON_BASIN_STATUS = UNCERTAIN` y se reporta aparte.

## 1. Preparar

1. Actualizar el clon (`git pull --rebase`). Si quedó un bloqueo de una corrida anterior (`.git/index.lock`), eliminarlo.
2. Leer **solo** `index.json` (campos mínimos de todos los eventos) y los archivos de candidatos. **No** leer `events.json` ni los CSV completos: el costo debe depender de los eventos del día, no del historial.
3. Abrir un `Events/<ID>.json` solo cuando haya una coincidencia probable.

## 2. Re-verificar antes de buscar lo nuevo

Para cada evento activo cuyo `LAST_UPDATED_DATE` supere su umbral, buscar la actualización en su fuente original. Umbrales y reglas de cierre: `references/reverificacion.md`. Aplicar la regla de **silencio prolongado** una sola vez por evento.

## 3. Buscar eventos nuevos

- Ventana: últimas 24 h, o hasta 72 h si el evento sigue evolucionando.
- Búsquedas dirigidas por **país × amenaza**, en todos los idiomas del proyecto.
- Amenazas: inundación, inundación repentina, lluvia extrema, sequía, sismo, deslizamiento, incendio forestal, deforestación, calor extremo, tormenta severa.
- Jerarquía de fuentes: `references/fuentes.md`. Las redes sociales son pistas, nunca confirmación.
- Los candidatos automáticos (p. ej. GDACS) son pistas: si son la única fuente, `SINGLE_SOURCE`. Si un candidato viene marcado como posible actualización de un ID, evaluarlo como actualización.

## 4. Deduplicar (crítico)

Antes de crear un ID, comparar contra `index.json`: misma amenaza, mismo lugar o cuenca, fechas iguales o solapadas, impactos relacionados, mismo fenómeno físico. Si coincide, se **actualiza**; no se crea un registro nuevo. Una noticia que repite lo mismo no es una actualización.

Cuenta como actualización significativa:

- cifras nuevas;
- municipios nuevos;
- cierre oficial;
- expansión del área;
- evacuaciones;
- mejores coordenadas.

Al actualizar:

- `LAST_UPDATED_DATE` = hoy;
- `UPDATE_COUNT` + 1;
- se agrega (sin borrar) en `NOTES_*` la nota `ACTUALIZACIÓN <fecha>: <dato>, fuente: <medio>`;
- se suma la fuente a `OTHER_SOURCE_URLS`.

## 5. Escribir

- **ID nuevo:** `<PREFIJO>-YYYYMMDD-NNN`, con la fecha de hoy (la del primer registro, no la del fenómeno) y el siguiente correlativo libre de hoy según `index.json`. Es permanente: nunca cambia ni se reutiliza.
- **`Events/<ID>.json`:** exactamente las 50 claves de `references/schema_evento.json`, en ese orden y con sus dominios.
- **`Impacts/<ID>.json`** (opcional, solo si una fuente publicó cifras): las 12 claves de `references/schema_impactos.json`, con estas reglas:
  - solo cifras reportadas, nunca proyecciones;
  - `null` significa no reportado y `0` significa reportado como cero;
  - personas y familias nunca se convierten entre sí;
  - la cifra más reciente **reemplaza** a la anterior, no se suma.
- **Prioridad:** `references/escala_prioridad.md`. Nunca se copia el color de la fuente.
- **Coordenadas:** WGS84 en grados decimales, sin falsa precisión (para un municipio, 4 decimales y `APPROXIMATE`).
- **URL:** siempre directas a la nota o el boletín, nunca a la portada. Si no se puede verificar, `UNAVAILABLE`.

## 6. Validar y publicar

1. Ejecutar `python scripts/validar_eventos.py` sobre los archivos modificados. Si falla, corregir y repetir; **no publicar con errores**.
2. Si no hay cambios, **no** hacer commit.
3. `git add` solo de los archivos tocados en `Events/` e `Impacts/` → commit con fecha → `git pull --rebase` → `git push`. El push dispara los procesos de agregados y publicación.

## 7. Reglas que nunca se rompen

1. Nunca inventar coordenadas, URL ni cifras.
2. Nunca cargar proyecciones ni "potencialmente afectados" en `Impacts/`.
3. Nunca reutilizar un ID ni borrar un archivo de `Events/`.
4. Nunca editar agregados, capas, visor, scripts, workflows ni la bitácora.
5. Nunca promover un candidato automático sin cruce de fuentes.
6. Nunca cerrar un evento por adivinar; un pronóstico no es un evento observado.
7. Si las fuentes se contradicen, `CONFLICTING_INFORMATION`; nunca resolverlo adivinando.
8. Nunca mostrar credenciales en el resumen ni en los registros.

## 8. Resumen final

En este orden:

1. Nuevos (ID, país, amenaza, prioridad).
2. Actualizados (qué cambió).
3. Re-verificados y cerrados (con su fuente).
4. Notas de silencio prolongado agregadas.
5. Eventos en rojo.
6. Cifras cargadas en `Impacts/`.
7. Casos que requieren verificación geográfica o de fuente.
8. Resultado del push (hash corto o "sin cambios").
