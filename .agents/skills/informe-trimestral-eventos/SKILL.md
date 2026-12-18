---
name: informe-trimestral-eventos
description: Produce el informe situacional periódico (trimestral o mensual) de un monitor de desastres. Datos calculados por script a partir de los eventos, narrativa redactada con IA y aprobada por una persona, publicación en rutas fijas y en varios idiomas.
---

# Informe situacional periódico

**Autor:** Jerson ACHICANOY · 3iS · diciembre de 2026 · Origen: Informe Situacional Regional de PRISMA Amazonía

## 1. División del trabajo

| Parte | Quién | Por qué |
|---|---|---|
| Conteos, tablas, impactos reportados, clasificación de fuentes | **Script determinista** (`build_report_data.py` → `Reports/<AAAA-QN>/data.json`) | Reproducible y auditable; las cifras no se redactan, se calculan |
| Resumen ejecutivo, contexto climático por país, recomendaciones | **IA** sobre `data.json` y fuentes climáticas citadas (NOAA, OMM, servicios nacionales) | Requiere síntesis y redacción |
| Aprobación | **Persona responsable** | Es un producto público |

## 2. Reglas de datos (script)

- **Periodo:** eventos con `FIRST_DETECTED_DATE` dentro del trimestre (el trimestre se deriva del ID). Incluir también los activos que vienen de periodos anteriores, marcados como tales.
- **Normalización de países:** unificar variantes (Brazil/Brasil, Peru/Perú). En el original, ignorarlas excluyó a Brasil y el informe pasó de 18 a 24 eventos al corregirlo.
- **Fuera de la región:** excluir los eventos `OUTSIDE`.
- **Impactos:** sumar solo cifras reportadas, la última vigente por evento, con personas y familias por separado. Advertir el posible doble conteo entre eventos del mismo territorio.
- **Prioridades:** contarlas con la escala vigente (cuatro niveles), declarando el cambio de escala si ocurrió dentro del periodo.
- **Nivel de fuente:** clasificar la fuente por palabra clave; lo que no se reconoce queda "sin clasificar", nunca se adivina.

## 3. Redacción

- **Estructura:**
  1. Resumen ejecutivo.
  2. Cifras clave.
  3. Mapa por región administrativa.
  4. Eventos destacados (rojos y naranjas).
  5. Contexto climático (ENSO y anomalías).
  6. Recomendaciones.
  7. Metodología y limitaciones.
  8. Fuentes.
- **Tono:** técnico y neutral. Nada de "borrador", "versión" ni pendientes en el producto final.
- **Fecha de generación:** el primer día del periodo siguiente.
- **Cifras:** citar la fuente de cada cifra; las proyecciones y los "potencialmente afectados" no se presentan como afectados.
- **Idiomas:** todos los del proyecto (ES/PT/EN en el original), con las mismas cifras.

## 4. Publicación

1. Exportar a PDF en cada idioma.
2. Subir a rutas fijas: `Reports/Informe_trimestral_vigente.pdf`, `_EN.pdf`, `_PT.pdf`. Archivar la versión del trimestre en `Reports/<AAAA-QN>/`.
3. Actualizar `Reports/latest.json` con el trimestre vigente. El visor no se modifica entre trimestres.
4. Probar la descarga desde el visor en cada idioma.
