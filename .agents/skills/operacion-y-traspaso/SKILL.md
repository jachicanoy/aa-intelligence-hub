---
name: operacion-y-traspaso
description: Opera, diagnostica y traspasa un monitor de desastres basado en Git, CI y una tarea diaria de IA. Revisión diaria, correcciones manuales, tabla de fallas, seguridad y checklist para que el sistema sobreviva a un cambio de personal.
---

# Operación y traspaso

**Autor:** Jerson ACHICANOY · 3iS · diciembre de 2026 · Origen: operación de PRISMA Amazonía

## 1. Ciclo diario de referencia (Bogotá, UTC−5)

| Hora | Proceso | Disparo |
|---|---|---|
| 06:00–06:30 | Alertas nacionales y candidatos globales | Cron (UTC) |
| 09:00 | Tarea diaria de IA | Tarea programada |
| Después del push de la IA | Agregados, capas y publicación | Evento `push` |
| 10:00 | Focos de calor | Cron |
| Tarde | *Heartbeat* de agregados: garantiza que la fecha avance cada día | Cron |

Los crons de la CI son de mejor esfuerzo: pueden retrasarse en horas de alta carga, así que ningún proceso crítico debe depender de una hora exacta.

## 2. Revisión diaria (10–15 min)

1. Confirmar en el visor que "Última actualización" es de hoy.
2. Leer el resumen de la corrida de IA.
3. Revisar la pestaña Actions:
   - en verde, todo normal;
   - "cancelled" ocasionales son normales si hay un grupo de concurrencia compartido;
   - en rojo, diagnosticar (sección 4).
4. En los eventos nuevos rojos y naranjas, comprobar que el enlace de la fuente sea directo y que la ubicación sea razonable.
5. Revisar que la tarea haya considerado los candidatos marcados como posible actualización.

## 3. Correcciones manuales

- **Editar un evento:** se edita `Events/<ID>.json` conservando todas las claves en orden (usar otro evento como plantilla). Luego:
  - `LAST_UPDATED_DATE` = hoy y `UPDATE_COUNT` + 1;
  - se agrega una nota fechada en todos los idiomas;
  - se valida con `validar_eventos.py` y se hace commit.
- **Nunca:**
  - editar los agregados (los sobrescribe el siguiente proceso);
  - borrar un evento: se cierra con `ENDED` y una fuente.
- **Ejecutar un proceso a mano:** Actions → workflow → *Run workflow* → `main`.

## 4. Diagnóstico de fallas

| Síntoma | Causa probable | Acción |
|---|---|---|
| Fecha de ayer | El *heartbeat* no corrió | Ejecutar el workflow de agregados a mano |
| Evento que no aparece | Agregados cancelados en cola; coordenadas fuera del polígono; `ENDED` hace más de 90 días | Regenerar los agregados; revisar las coordenadas y el estado de pertenencia a la región |
| Agregados en rojo | Un evento o un impacto con formato inválido | El log indica el archivo y la clave |
| Capa de focos vacía | Llave vencida o API caída | Renovar la llave y actualizar el *secret* |
| Capa nacional vacía | Normal si no hay alertas; anormal si cambió la ruta, el formato o la codificación | Abrir la URL de origen y ajustar el script |
| Fuente "no alcanzable" en la CI | Filtro por IP del proveedor | Pasar a consulta desde el navegador con respaldo (skill `fuentes-oficiales-pipeline`) |
| Tarea de IA que dura segundos o no corre | Sin acceso al repositorio, credencial vencida, equipo apagado o cuenta sin permisos | Revisar el historial de la tarea y la credencial; ejecutarla a mano |
| Push de la tarea rechazado | Credencial sin permiso o vencida | Renovar la app o el token |
| Muchas corridas "cancelled" | Grupo de concurrencia compartido | Un grupo por workflow + reintento |
| Publicación de Pages fallida | Falla de infraestructura de GitHub (p. ej. *Docker pull*) | Relanzar el job fallido |

## 5. Seguridad

- **Repositorio público:** nunca credenciales, datos personales ni datos con licencia restrictiva (p. ej. ACLED a nivel de evento). Lo sensible va a un almacenamiento con control de acceso y al visor solo llega agregado.
- **Llaves:** como *secrets*, registradas con correo institucional; rotarlas si alguna vez se expusieron.
- **Escritura de la IA:** mediante una app de GitHub instalada solo en el repositorio, nunca con un token personal guardado en un equipo.
- **Gobierno:** mínimo dos Owners de la organización y dos administradores del repositorio.

## 6. Checklist de traspaso

- [ ] Persona responsable designada, con cuenta institucional de IA y rol de admin del repositorio.
- [ ] App de IA para GitHub aprobada por un Owner, limitada al repositorio.
- [ ] Tarea diaria **recreada en la cuenta institucional**, en la nube y con el prompt vigente. Las tareas programadas pertenecen a quien las crea y no se transfieren.
- [ ] Una semana en paralelo y comparación de resultados.
- [ ] Tareas y credenciales del responsable saliente apagadas y revocadas.
- [ ] Llaves de API institucionales; cuentas de servicios nacionales a nombre de la organización.
- [ ] Opción más durable evaluada: la tarea como workflow de CI con la API del modelo como *secret*.
- [ ] Plan B sin IA documentado: fuentes estructuradas como candidatos y una persona que decide qué se registra.
- [ ] Entregados: guía técnica, guía no técnica, bitácora de cambios, estas skills y la grabación de la sesión técnica.
