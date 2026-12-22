# Auditoría de skills/*/SKILL.md — OpenClaw

> **Informe:** Auditoría estática de la versión original exportada.
> **Fecha:** 2026-12-21
> **Alcance:** 6 archivos `skills/*/SKILL.md`
> **Método:** Revisión de código fuente. Sin ejecución de pruebas, sin consultas a APIs, sin acceso externo.
> **Propósito:** Verificar estructura YAML, endpoints, dependencias, autenticación, credenciales incrustadas, timeouts, redirecciones, paginación, errores y consistencia entre skills.

---

## Resumen ejecutivo

| Skill | Hallazgos críticos | Hallazgos altos | Hallazgos medios | Hallazgos bajos/potenciales |
|---|---|---|---|---|
| 4geeks-auth | — | — | — | — |
| 4geeks-cohorts | — | — | 1 | 1 |
| 4geeks-grades | — | 3 | 2 | — |
| 4geeks-pending | — | 2 | 1 | — |
| 4geeks-progress | — | — | 2 | 1 |
| 4geeks-projects | — | 2 | — | 1 |

**Skill más crítico:** `4geeks-grades` — uso de `urllib.request` con el token de autenticación, redirecciones no bloqueadas, y timeouts sin control global.

---

## Convenciones de gravedad

| Gravedad | Color | Significado |
|---|---|---|
| 🔴 **Alta** | Rojo | Error confirmado que puede causar pérdida de datos, fallo silencioso, o exposición de credenciales. |
| 🟡 **Media** | Amarillo | Inconsistencia comprobada o riesgo con impacto acotado. |
| ⚪ **Potencial/Baja** | Gris | Situación que podría volverse problemática según contexto externo (exactitud de la API, volumen de datos). |

---

## 1. 4geeks-auth (`skills/4geeks-auth/SKILL.md`)

### Ficha técnica

| Campo | Valor |
|---|---|
| Endpoint | `GET /v1/admissions/user/me` |
| Auth | `Authorization: Token $TOKEN_4GEEKS` (curl) |
| Timeouts | `--connect-timeout 10 --max-time 30` |
| Redirecciones | Bloqueadas (sin `-L`) |
| Paginación | No aplica (recurso de usuario único) |
| Token impreso | Nunca (explícitamente documentado) |

### Hallazgos

| # | Hallazgo | Líneas | Gravedad | Tipo | Corrección |
|---|---|---|---|---|---|
| — | Sin observaciones críticas. Estructura YAML correcta. Todos los puntos de comportamiento se cumplen. | — | — | — | — |

---

## 2. 4geeks-cohorts (`skills/4geeks-cohorts/SKILL.md`)

### Ficha técnica

| Campo | Valor |
|---|---|
| Endpoint documentado | `GET /v1/admissions/user/me` y `GET /v1/admissions/academy/cohort/me` |
| Endpoint usado | Solo `GET /v1/admissions/user/me` |
| Auth | `Authorization: Token $TOKEN_4GEEKS` (curl) |
| Timeouts | `--connect-timeout 10 --max-time 30` |
| Redirecciones | Bloqueadas (sin `-L`) |
| Paginación | No implementada |
| Token impreso | Nunca |
| Deduplicación | Sí, por `cohort.id` |
| Filtro | `EDUCATIONAL_STATUS` opcional vía entorno |

### Hallazgos

| # | Hallazgo | Líneas | Gravedad | Tipo | Corrección |
|---|---|---|---|---|---|
| COH-1 | La descripción YAML menciona el endpoint `/v1/admissions/academy/cohort/me` que **nunca se usa** en la implementación. Solo se consulta `/v1/admissions/user/me`. | Línea 3 (frontmatter) vs. implementación (líneas 54-57) | 🟡 **Media** | Error confirmado (documentación vs. implementación) | Eliminar la mención del endpoint no usado en la descripción YAML, o implementar la llamada a `/v1/admissions/academy/cohort/me`. |
| COH-2 | No hay gestión de paginación (aunque el endpoint `/user/me` probablemente no page por ser un recurso de usuario único). | Líneas 54-57 (curl URL sin `&limit=` ni seguimiento de `next`) | ⚪ **Potencial** | Riesgo | Confirmar que la API nunca pagina este recurso; si lo hiciera, implementar manejo de `next`. |