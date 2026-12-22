# Auditoría estática final — OpenClaw Skills

> **Informe:** Auditoría estática de la exportación definitiva del VPS, previa a correcciones locales.
> **Fecha:** 2026-12-22
> **Alcance:** 6 archivos `skills/*/SKILL.md`
> **Método:** Revisión de código fuente. Sin ejecución de pruebas, sin consultas a APIs, sin acceso externo.
> **Propósito:** Verificar YAML, endpoints, dependencias, autenticación, credenciales incrustadas, timeouts, redirecciones, paginación, errores, consistencia entre skills y contraste con AUDIT_REPORT.md.

---

## Resumen ejecutivo

| Skill | Hallazgos AUDIT_REPORT.md | Nuevos (N1–N2) | Estado general |
|---|---|---|---|
| 4geeks-auth | 0 | 0 | ✅ Sin hallazgos |
| 4geeks-cohorts | 2 (1 pendiente, 1 no verificable) | 0 | ⚠️ COH-1 pendiente |
| 4geeks-grades | 3 altos (resueltos), 2 medios (no verificables) | N1 | ⚠️ N1 requiere corrección |
| 4geeks-pending | 2 altos, 1 medio (no verificables) | N1 | ⚠️ N1 requiere corrección |
| 4geeks-progress | 2 medios, 1 bajo (no verificables) | N1 | ⚠️ N1 requiere corrección |
| 4geeks-projects | 2 altos, 1 bajo (no verificables) | N1, N2 | ⚠️ N1, N2 requieren corrección |

---

## Convenciones de gravedad

| Gravedad | Significado |
|---|---|
| 🔴 **Alta** | Error confirmado que puede causar pérdida de datos, fallo silencioso, o exposición de credenciales. |
| 🟡 **Media** | Inconsistencia comprobada o riesgo con impacto acotado. |
| ⚪ **Baja** | Situación que podría volverse problemática según contexto externo, o deficiencia de robustez. |

---

## 1. Contraste con AUDIT_REPORT.md

### 1.1 4geeks-auth (`skills/4geeks-auth/SKILL.md`)

#### Ficha técnica
| Campo | Valor |
|---|---|
| Endpoint | `GET /v1/admissions/user/me` |
| Auth | `Authorization: Token $TOKEN_4GEEKS` (curl) |
| Timeouts | `--connect-timeout 10 --max-time 30` |
| Redirecciones | Bloqueadas (sin `-L`), captura `301\|302\|307\|308` |
| Paginación | No aplica |
| Token impreso | Nunca |

#### Hallazgos AUDIT_REPORT.md
| # | Hallazgo | Gravedad | Estado |
|---|---|---|---|
| — | Sin observaciones críticas. | — | **Resuelto** (sin cambios necesarios) |

---

### 1.2 4geeks-cohorts (`skills/4geeks-cohorts/SKILL.md`)

#### Ficha técnica
| Campo | Valor |
|---|---|
| Endpoint usado | `GET /v1/admissions/user/me` |
| Auth | `Authorization: Token $TOKEN_4GEEKS` (curl) |
| Timeouts | `--connect-timeout 10 --max-time 30` |
| Redirecciones | Bloqueadas (sin `-L`), sin caso explícito 3xx (cae en `*)`) |
| Paginación | No implementada |
| Token impreso | Nunca |
| Deduplicación | Sí, por `cohort.id` |

#### Hallazgos AUDIT_REPORT.md
| # | Hallazgo | Líneas | Gravedad | Estado |
|---|---|---|---|---|
| COH-1 | La descripción YAML menciona endpoint `/v1/admissions/academy/cohort/me` que nunca se usa. Solo se consulta `/v1/admissions/user/me`. | YAML L3 vs. impl. L57 | 🟡 **Media** | **Pendiente** |
| COH-2 | No hay gestión de paginación (endpoint `/user/me` probablemente no page). | L54–57 | ⚪ **Baja** | **No verificable estáticamente** (depende de API) |
---

## 2. Nuevos defectos detectados (N1–N2)

| # | Skill | Archivo:Línea | Gravedad | Defecto | Corrección mínima |
|---|---|---|---|---|---|
| **N1** | grades, pending, progress, projects | `SKILL.md` — `validate_url()`: L76–78 (grades), L83–85 (pending), L97–100 (progress), L76–78 (projects) | 🟡 **Media** | **Inyección shell en `validate_url()`**: la URL se inserta directamente en código Python mediante `url='$url'` dentro de un string shell con comillas dobles. Si `$COHORT_ID` contiene una comilla simple (`'`), la cadena Python se rompe y se elude la validación de hostname/ruta. | Pasar la URL vía variable de entorno (`URL_VAL="$url" python3 -c "..."`) y leerla con `os.environ['URL_VAL']`. |
| **N2** | 4geeks-projects | `SKILL.md`:L198 (bloque Python) | ⚪ **Baja** | **Falta validación de TMPDIR en Python**: a diferencia de grades (L213–215), pending (L179–181) y progress (L196–198), projects no verifica que `TMPDIR` exista antes de leer `$TMPDIR/all_tasks.json`. | Exportar `TMPDIR` y agregar verificación antes del primer `open()`. |

---

## 3. Verificaciones específicas

### 3.1 YAML, endpoints, dependencias, credenciales incrustadas

| Aspecto | Resultado |
|---|---|
| Estructura YAML | Válida en los 6 skills (`name`, `description`, `allowed-tools: [exec]`, `user-invocable: true`). |
| Coincidencia endpoints | Correcta salvo COH-1 (endpoint en YAML no usado). |
| Dependencias declaradas | `curl` y `python3` en todos. Sin dependencias externas no listadas. |
| Credenciales incrustadas | **Ninguna.** Todos usan `$TOKEN_4GEEKS` vía entorno. Ningún skill imprime el token. |

### 3.2 Autenticación, validación URL, bloqueo de redirecciones

| Skill | Auth | Validación URL | Redirecciones |
|---|---|---|---|
| auth | `Authorization: Token $TOKEN_4GEEKS` | Hardcodeada (no necesita) | `301\|302\|307\|308` explícito |
| cohorts | `Authorization: Token $TOKEN_4GEEKS` | Hardcodeada (no necesita) | Sin `-L`, implícita vía `*)` |
| grades | `Authorization: Token $TOKEN_4GEEKS` | `urllib.parse` — **N1** | `30[0-9]\|31[0-9]\|32[0-9]` |
| pending | `Authorization: Token $TOKEN_4GEEKS` | `urllib.parse` — **N1** | `30[0-9]\|31[0-9]\|32[0-9]` |
| progress | `Authorization: Token $TOKEN_4GEEKS` | `urllib.parse` — **N1** | `30[0-9]\|31[0-9]\|32[0-9]` |
| projects | `Authorization: Token $TOKEN_4GEEKS` | `urllib.parse` — **N1** | `30[0-9]\|31[0-9]\|32[0-9]` |
### 3.3 Paginación, deduplicación, ciclos, count mismatch, límites, timeouts

| Skill | Paginación | Dedup | Ciclos | Count mismatch | Límite | Timeout global |
|---|---|---|---|---|---|---|
| auth | N/A | N/A | N/A | N/A | N/A | 30s fijo |
| cohorts | N/A | `cohort.id` | N/A | N/A | N/A | 30s fijo |
| grades | `offset`/`limit` + `next` | `id` | `next` repetido | `total` vs `total_known` | 500 | 120s |
| pending | `offset`/`limit` + `next` | `id` | `next` repetido | `total` vs `total_known` | 500 | 120s |
| progress | `offset`/`limit` + `next` | `id` | `next` repetido | `total` vs `total_known` | 500 | 120s |
| projects | `offset`/`limit` + `next` | `id` | `next` repetido | `total` vs `total_known` | 500 | 120s |

### 3.4 Códigos de salida

| Skill | exit 0 | exit 1 | exit 2 |
|---|---|---|---|
| auth | implícito | error | — |
| cohorts | implícito | error | — |
| grades | completo | errores en detalle | parcial |
| pending | completo | error | parcial |
| progress | completo | error | parcial |
| projects | completo | error | parcial |

### 3.5 Permisos temporales, limpieza, fallback a /tmp

| Skill | `umask 077` | `mktemp -d` | `chmod 700/600` | `trap EXIT` | Verificación TMPDIR en Python |
|---|---|---|---|---|---|
| auth | N/A | No usa | N/A | N/A | N/A |
| cohorts | N/A | No usa | N/A | N/A | N/A |
| grades | L64 | L65 | L66, L93, L149, L174 | L67 | L213–215 |
| pending | L73 | L74 | L75, L99, L138 | L76 | L179–181 |
| progress | L87 | L88 | L89, L113 | L90 | L196–198 |
| projects | L63 | L66 | L67, L93, L137, L143 | L68 | **N2** (falta) |
### 3.6 Consistencia de clasificación entre pending y progress

Ambos skills implementan el **mismo árbol de decisión** en el mismo orden:

| Orden | Condición | pending | progress |
|---|---|---|---|
| 0ª | `APPROVED` + `REJECTED` | indeterminado | indeterminado |
| 1ª | `DONE` + `APPROVED` | indeterminado | indeterminado |
| 2ª | `PENDING` + `delivered_at` presente | indeterminado | indeterminado |
| 3ª | `DONE` + sin `delivered_at` | indeterminado | indeterminado |
| 4ª | status desconocido | indeterminado | indeterminado |
| 5ª | `APPROVED` (no contradictorio) | **excluido** (continue) | **aprobado** |
| 6ª | `REJECTED` o `revision_status=REJECTED` | requiere_corrección | requiere_corrección |
| 7ª | `DONE` + `delivered_at` presente | pendiente_revisión | pendiente_revisión |
| 8ª | `PENDING` + sin `delivered_at` | no_entregado | no_entregado |
| 9ª | residual | indeterminado | indeterminado |

**Resultado:** Clasificación **consistente**. La única diferencia (APPROVED → excluido vs aprobado) es intencional por diseño.

### 3.7 Métricas confirmadas/inferidas y N/D cuando total=0 (progress)

| Aspecto | Estado |
|---|---|
| Entregas confirmadas (con `delivered_at`) | Implementado (L290–292). |
| Entregas inferidas (por estado, sin fecha) | Implementado (L295–296). |
| % Entrega = (pr + rc + ap) / total × 100 | Implementado (L299–300). |
| % Aprobación = aprobados / total × 100 | Implementado (L301). |
| N/D cuando total = 0 | Implementado (L276–287): `N/D` en ambos, sin división por cero, exit 0. |

### 3.8 Endpoint no utilizado en YAML de cohorts

**COH-1 confirmado como Pendiente.** La descripción YAML (L3) menciona `/v1/admissions/academy/cohort/me` que nunca se usa (solo se consulta `/v1/admissions/user/me`, L57).
---

## 4. Tabla consolidada de hallazgos

### Hallazgos de AUDIT_REPORT.md

| ID | Skill | Descripción | Líneas | Gravedad | Estado |
|---|---|---|---|---|---|
| COH-1 | cohorts | Endpoint en YAML no usado en implementación | YAML L3 vs L57 | 🟡 Media | **Pendiente** |
| COH-2 | cohorts | Sin paginación (depende de API) | L54–57 | ⚪ Baja | **No verificable** |
| GRADES-H1 | grades | `urllib.request` con token (resumen L22) | — | 🔴 Alta | **Resuelto** |
| GRADES-H2 | grades | Redirecciones no bloqueadas (resumen L22) | — | 🔴 Alta | **Resuelto** |
| GRADES-H3 | grades | Timeouts sin control global (resumen L22) | — | 🔴 Alta | **Resuelto** |
| GRADES-M* | grades | 2 hallazgos medios (no detallados) | — | 🟡 Media | **No verificable** |
| PEND-H* | pending | 2 hallazgos altos (no detallados) | — | 🔴 Alta | **No verificable** |
| PEND-M* | pending | 1 hallazgo medio (no detallado) | — | 🟡 Media | **No verificable** |
| PROG-M* | progress | 2 hallazgos medios (no detallados) | — | 🟡 Media | **No verificable** |
| PROG-L* | progress | 1 hallazgo bajo (no detallado) | — | ⚪ Baja | **No verificable** |
| PROJ-H* | projects | 2 hallazgos altos (no detallados) | — | 🔴 Alta | **No verificable** |
| PROJ-L* | projects | 1 hallazgo bajo (no detallado) | — | ⚪ Baja | **No verificable** |

### Nuevos hallazgos (esta auditoría)

| ID | Skill | Descripción | Líneas | Gravedad |
|---|---|---|---|---|
| **N1** | grades, pending, progress, projects | Inyección shell en `validate_url()`: `url='$url'` sin escape de comillas simples. `$COHORT_ID` malicioso puede eludir validación de hostname/ruta. | grades L76–78, pending L83–85, progress L97–100, projects L76–78 | 🟡 **Media** |
| **N2** | projects | Falta verificación de `TMPDIR` en bloque Python. Inconsistente con grades/pending/progress. Sin riesgo operativo inmediato por guardia en shell (L66), pero deficiencia de robustez. | projects L198 | ⚪ **Baja** |

---

## 5. Limitaciones

1. **AUDIT_REPORT.md incompleto:** Las secciones detalladas de grades, pending, progress y projects no están presentes en el archivo (truncado tras cohorts, L78). No fue posible contrastar los hallazgos individuales de esas skills. Solo se contrastaron los 3 hallazgos altos de grades mencionados en el resumen ejecutivo (L22).
2. **COH-2 no verificable:** Determinar si el endpoint `/v1/admissions/user/me` pagina requiere conocimiento del comportamiento real de la API, no accesible en auditoría estática.
3. **Sin ejecución:** No se ejecutaron pruebas, no se consultaron APIs, no se accedió a redes. Los hallazgos son exclusivamente de revisión de código fuente.

---

## 6. Conclusión

| Métrica | Valor |
|---|---|
| Hallazgos críticos (🔴 Alta) pendientes | **0** |
| Hallazgos medios (🟡) pendientes | **2** (COH-1, N1) |
| Hallazgos bajos (⚪) pendientes | **1** (N2) |
| Hallazgos no verificables | **7** |
| Hallazgos resueltos | **3** (GRADES-H1/H2/H3) |

**El código está mayoritariamente preparado para entrega.** Los 3 hallazgos altos del AUDIT_REPORT.md original están resueltos. Los defectos restantes son:

- **COH-1** (Media): documentación menor — endpoint no usado en descripción YAML.
- **N1** (Media): inyección shell en `validate_url()` — afecta a 4 skills, requiere corrección si `COHORT_ID` puede provenir de fuente no confiable.
- **N2** (Baja): falta verificación TMPDIR en projects — menor, no bloqueante.

No se detectaron credenciales incrustadas, exposición de token, fallas de autenticación, redirecciones no bloqueadas, ni timeouts ausentes. La paginación, deduplicación, detección de ciclos, count mismatch y manejo de resultados parciales están implementados correctamente en los 4 skills que lo requieren. La clasificación entre pending y progress es consistente.