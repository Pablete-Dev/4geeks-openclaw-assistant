# SKILL LOG — Mi Asistente 4Geeks

> **Proyecto:** Enseñándole a OpenClaw a seguir tu progreso.
> **Módulo:** Advanced Personal Assistants with OpenClaw — 4Geeks Academy.
> **Desarrollo:** 21–22 de diciembre de 2026.
> **Entorno:** VPS Ubuntu 22.04.5 LTS, OpenClaw 2026.7.1-2, DeepSeek V4 Flash (LiteLLM 4Geeks).
> **Entrega:** Repositorio personal GitHub (no fork).

---

## 1. Objetivo

Desarrollar un asistente personal basado en OpenClaw capaz de consultar el progreso académico del estudiante en 4Geeks Academy mediante seis skills especializadas, utilizando exclusivamente endpoints GET documentados, con almacenamiento seguro del token de autenticación y gestión completa de paginación, errores y resultados parciales.

---

## 2. Configuración inicial y seguridad

### 2.1 Token de estudiante

El token `TOKEN_4GEEKS` se almacenó en `~/.openclaw/.env` con permisos restrictivos y se referenció mediante `env.vars.TOKEN_4GEEKS` en `openclaw.json`. Ninguna skill imprime, registra ni expone el valor del token. La variable tiene alcance global; el aislamiento por skill queda como mejora futura.

### 2.2 Estructura de cada skill

Cada skill sigue el formato requerido por OpenClaw:

- **SKILL.md** en `skills/<nombre>/` con frontmatter YAML (`name`, `description`, `allowed-tools`, `user-invocable`), comportamiento documentado e implementación en Bash/Python.
- **Archivos auxiliares:** No requeridos; toda la lógica reside en SKILL.md.
- **Mecanismo de creación:** `skill_workshop` para generar proposals y solicitar aprobación.

---

## 3. Conversación de descubrimiento

### Prompt real

> *"Vamos a desarrollar un asistente para consultar mi progreso académico en 4Geeks mediante su API. Primero, identifica cómo puedes crear y almacenar skills personalizadas en tu entorno. Indica la ubicación, estructura requerida y mecanismo seguro para utilizar variables de entorno con credenciales. No crees ni modifiques archivos todavía. No muestres secretos. Responde de forma breve y técnica."*

### Resultado

OpenClaw identificó:
- Workspace de skills en `~/.openclaw/skills/`.
- Estructura `SKILL.md` con frontmatter YAML (name, description, allowed-tools, user-invocable).
- Archivos auxiliares opcionales.
- Mecanismo `skill_workshop` para generar proposals y solicitar aprobación antes de aplicar cambios.

Se verificó la disponibilidad de `TOKEN_4GEEKS` sin mostrar su contenido.

### Referencia de API

Proporcionada por el estudiante:
https://github.com/4GeeksAcademy/ai-engineering-syllabus/blob/main/content/projects/openclaw-integration/STUDENT_API_CALLS_REFERENCE.es.md
---

## 4. Skills

### 4.1 4geeks-auth — Autenticación

**Necesidad:** Validar que el token de autenticación funciona antes de cualquier otra operación.

**Prompt real:**

> *"Crea una skill personalizada llamada `4geeks-auth` en el workspace local mediante skill_workshop. Objetivo: validar mi autenticación con la API de 4Geeks. Requisitos: - Leer TOKEN_4GEEKS desde el entorno. - Consultar GET https://breathecode.herokuapp.com/v1/admissions/user/me. - Utilizar el header Authorization: Token seguido del token. - Mostrar únicamente ID y nombre del usuario autenticado. - Gestionar errores 401, 403, token ausente y errores de conexión. - Nunca mostrar ni registrar credenciales. - No modificar la configuración global ni otras skills. - Generar el proposal para mi aprobación. Mantén la implementación mínima y reutilizable. No inventes datos ni resultados de pruebas."*

**Endpoint:** `GET /v1/admissions/user/me`

**Descripción:** Verifica que `TOKEN_4GEEKS` no esté vacío, realiza la consulta con `curl`, captura el código de salida y HTTP, extrae `id`, `first_name` y `last_name` de la respuesta JSON. Bloquea redirecciones (sin `-L`). Nunca imprime el token.

**Prueba real en VPS:**
- HTTP 200
- Autenticación válida
- ID y nombre recuperados correctamente tras corrección inicial (uso de `first_name` + `last_name`)

**Limitaciones:** Ninguna observada. Skill estable.

---

### 4.2 4geeks-projects — Proyectos asignados

**Necesidad:** Listar los proyectos académicos asignados con su estado actual.

**Prompt real:**

> *"Encontramos la documentación oficial: https://raw.githubusercontent.com/4GeeksAcademy/ai-engineering-syllabus/main/content/projects/openclaw-integration/STUDENT_API_CALLS_REFERENCE.es.md Retoma la creación de 4geeks-projects. Utiliza GET /v1/assignment/user/me/task con task_type=PROJECT y cohort=1809. Estados oficiales: PENDING, DONE, APPROVED, REJECTED. Reutiliza TOKEN_4GEEKS, timeouts y protecciones existentes. Valida la estructura real de la respuesta, gestiona paginación y muestra título, estado y fecha si existe. Realiza únicamente consultas GET documentadas. No explores rutas alternativas ni inventes datos. Genera el proposal mediante skill_workshop, pendiente de aprobación. Responde brevemente."*

**Endpoint:** `GET /v1/assignment/user/me/task?task_type=PROJECT&cohort={cohort_id}`

**Descripción:** Consulta todos los proyectos de la cohorte (por defecto 1809) con paginación completa, deduplicación por `id`, detección de ciclos, límite de 500 proyectos, timeout global de 120s, validación estructurada de URL y bloqueo de redirecciones. Muestra título, `task_status`, `revision_status` y `delivered_at`.

**Prueba real en VPS:**
- HTTP 200
- 7 proyectos recuperados, todos `task_status=PENDING`, `revision_status=PENDING`, `delivered_at=null`
- Código de salida 0 (completo)

**Proyectos recuperados:**
1. Showcase your friend's artist talent with a website.
2. Milestone 1 — Your Company's Public Website.
3. Command Line Challenge.
4. My first collaborative professional project.
5. Cinema Seat Manager in TypeScript.
6. Todo List CLI with Python.
7. A simple Dashboard with Tailwind CSS.

**Limitaciones:** Los 7 proyectos corresponden a los devueltos por la API en el momento de la consulta. No representan necesariamente la totalidad del curso.

---

### 4.3 4geeks-pending — Proyectos pendientes

**Necesidad:** Identificar qué proyectos requieren acción distinguiendo no entregados, pendientes de revisión y pendientes de corrección.

**Prompt real:**

> *"Crea una skill llamada 4geeks-pending mediante skill_workshop. Objetivo: listar mis proyectos pendientes. Requisitos: - Reutilizar la lógica de consulta de 4geeks-projects sin modificarla. - Usar la documentación oficial ya proporcionada. - Seleccionar por defecto la cohorte 1809. - Filtrar task_status=PENDING y distinguir proyectos no entregados de aquellos pendientes de revisión o corrección. - Mostrar título, estados, fecha disponible y total de pendientes. - Gestionar paginación, lista vacía y errores. - Mantener las protecciones de credenciales y timeouts existentes. - No inventar fechas límite ni prioridades. Genera el proposal pendiente de aprobación. No lo apliques todavía. Responde brevemente."*

**Endpoint:** `GET /v1/assignment/user/me/task?task_type=PROJECT&cohort={cohort_id}` (sin filtro `task_status` en endpoint — clasificación local)

**Descripción:** Recupera todos los proyectos y los clasifica localmente según `task_status`, `revision_status` y `delivered_at`. Categorías mutuamente excluyentes: no entregado, pendiente de revisión, requiere correcciones, indeterminado. Clasificación consistente con 4geeks-progress. Incluye paginación, deduplicación, detección de ciclos, timeout global, validación URL y bloqueo de redirecciones.

**Prueba real en VPS:**
- HTTP 200
- 7 proyectos no entregados
- 0 pendientes de revisión, 0 correcciones, 0 indeterminados
- Código de salida 0

**Limitaciones:** La clasificación depende de los valores devueltos por la API. Combinaciones no documentadas (APPROVED+REJECTED, DONE+APPROVED) se marcan como indeterminadas.

---

### 4.4 4geeks-progress — Progreso académico

**Necesidad:** Obtener un resumen cuantitativo del progreso con porcentajes de entrega y aprobación.

**Prompt real:**

> *"Crea una skill llamada 4geeks-progress mediante skill_workshop. Objetivo: generar un resumen de mi progreso académico. Requisitos: - Reutilizar la lógica de 4geeks-projects y 4geeks-pending sin modificarlas. - Usar la documentación oficial y la cohorte 1809 por defecto. - Mostrar total de proyectos, no entregados, pendientes de revisión, requieren correcciones y aprobados. - Calcular porcentajes de entrega y aprobación por separado. - Gestionar división por cero, paginación y errores. - Mostrar cohorte y fecha de consulta. - Aclarar que las métricas corresponden a los proyectos devueltos por la API, no necesariamente al curso completo. - Mantener las protecciones existentes. - No inventar datos ni realizar consultas a endpoints no documentados. Genera el proposal pendiente de aprobación. No lo apliques todavía. Responde brevemente."*

**Endpoint:** `GET /v1/assignment/user/me/task?task_type=PROJECT&cohort={cohort_id}`

**Descripción:** Clasifica los proyectos únicos recuperados usando el mismo árbol de decisión que 4geeks-pending. Calcula:
- **Entregas confirmadas:** proyectos con `delivered_at` no nulo.
- **Entregas inferidas:** proyectos sin `delivered_at` con estado que implica entrega (APPROVED/REJECTED).
- **% Entrega:** (pendiente_revisión + requiere_corrección + aprobado) / total × 100.
- **% Aprobación:** aprobados / total × 100.
- **N/D** cuando total = 0 (no división por cero).

Incluye verificación de suma de categorías, datos parciales e indeterminados.

**Prueba real en VPS:**
- HTTP 200
- 7 proyectos, 7 no entregados, 0 aprobados
- 0% entrega, 0% aprobación (dentro del conjunto recuperado)
- Código de salida 0

**Incidencias:** NameError con COHORT_ID, error de transferencia TMPDIR, clasificación de estados contradictorios. Corregidas durante desarrollo.

**Limitaciones:** Métricas solo sobre proyectos devueltos por la API, no necesariamente el curso completo.

---

### 4.5 4geeks-cohorts — Cohortes académicas

**Necesidad:** Identificar cohortes activas y distinguir la cohorte de trabajo (1809).

**Prompt real:**

> *"Crea una skill llamada 4geeks-cohorts mediante skill_workshop. Objetivo: consultar mis cohortes académicas en 4Geeks. Requisitos: - Utilizar exclusivamente endpoints GET de la documentación oficial. - Mostrar ID, nombre, academia, programa y estado de cada cohorte. - Identificar la cohorte 1809 como mi cohorte de trabajo actual. - Permitir filtrar por estado. - Gestionar paginación, datos ausentes y errores. - Reutilizar TOKEN_4GEEKS, timeouts y protecciones. - No modificar otras skills ni inventar datos. Genera el proposal pendiente de aprobación."*

**Endpoint utilizado:** `GET /v1/admissions/user/me`

**Descripción:** Extrae `cohorts[]`, elimina duplicados por `cohort.id`, filtra por `EDUCATIONAL_STATUS`, identifica cohorte 1809 como trabajo, distingue `stage` de `educational_status`.

**Prueba real en VPS:**
- HTTP 200, 26 cohortes, 22 ACTIVE
- Cohorte 1809: latam-aie-pt-5, STARTED, ACTIVE, STUDENT
- Código de salida 0

**Corrección posterior:** Referencia YAML a `/v1/admissions/academy/cohort/me` eliminada (nunca usado).

**Limitaciones:** Sin paginación implementada; endpoint probablemente no pagina.

---

### 4.6 4geeks-grades — Calificaciones

**Necesidad:** Consultar calificaciones y feedback de proyectos evaluados.

**Prompt real:**

> *"Crea una skill llamada 4geeks-grades mediante skill_workshop. Objetivo: consultar mis calificaciones y resultados de evaluaciones en 4Geeks. Requisitos: - Revisa la documentación oficial e identifica endpoints GET para calificaciones. - Usa cohorte 1809 por defecto. - Muestra proyecto, calificación, estado de revisión, feedback y fecha si la API los proporciona. - Distingue proyectos sin calificar de calificación cero. - Gestiona paginación, datos ausentes y errores. - Conserva protecciones y timeouts de skills anteriores. - No modifiques otras skills. Si no existe endpoint documentado, detente e informa. Genera el proposal pendiente de aprobación."*

**Endpoints:** `GET /v1/assignment/user/me/task` (lista), `GET /v1/assignment/task/{task_id}` (detalle).

**Descripción:** Paginación completa, validación URL, redirecciones bloqueadas, timeout 120s, límite 500. Consulta detalle solo si task_status es APPROVED/REJECTED. Distingue ausente/null, cero y valor numérico. Códigos: 0 completo, 1 errores en detalle, 2 parcial.

**Prueba real en VPS:**
- HTTP 200, 7 proyectos sin calificar (todos PENDING)
- 0 consultas de detalle
- Código de salida 0

**Casos sintéticos evaluados:** calificación cero, null, campo ausente, feedback presente/ausente.

**Limitaciones:** Sin calificaciones reales recuperadas (todo pendiente). Casos sintéticos, no reales.
---

## 5. Resumen de incidencias y correcciones

### Durante desarrollo conversacional

| Incidencia | Skill | Corrección |
|---|---|---|
| Nombre no extraído correctamente | 4geeks-auth | Uso de `first_name` + `last_name` |
| NameError con COHORT_ID | 4geeks-progress | Variable corregida en Python |
| Error transferencia TMPDIR | 4geeks-progress | Exportación correcta al heredoc |
| Clasificación estados contradictorios | 4geeks-progress | Árbol de decisión ajustado |
| Aprobaciones expiradas, aplicaciones CLI, repeticiones | Varias | Nuevas solicitudes de approval |

### Durante auditoría estática (Cline)

| Hallazgo | Skills | Severidad | Corrección |
|---|---|---|---|
| COH-1: Endpoint YAML no usado | cohorts | 🟡 Media | Referencia eliminada |
| N1: Inyección shell en validate_url | grades, pending, progress, projects | 🟡 Media | URL vía `sys.argv`, Python estático |
| N1: Validación COHORT_ID ausente | grades, pending, progress, projects | 🟡 Media | `case` rechaza vacío/cero/no dígitos |
| N1: Ciclos solo consecutivos | grades, pending, progress, projects | 🟡 Media | `seen_urls.txt` con `grep -sxF` |
| N2: TMPDIR no validado | projects | ⚪ Baja | `os.path.isdir` con `sys.exit(1)` |

### Auditoría original (AUDIT_REPORT.md) — resuelto

| Hallazgo | Skills | Estado |
|---|---|---|
| `urllib.request` con token | grades | Resuelto (usa `subprocess.run(['curl'])`) |
| Redirecciones no bloqueadas | grades | Resuelto |
| Timeouts sin control global | grades | Resuelto (timeout global 120s) |

---

## 6. Diferencia entre versión VPS y versión local

### Versión instalada en OpenClaw (VPS)

- Exportada mediante `tar.gz` desde el VPS.
- SHA256: `760b550587f0e6cc872f159f93f71a4776915928d1618c2bc89173a9470759ac`
- 6 skills funcionales probadas con HTTP 200 y exit 0.
- Incluye hallazgos COH-1, N1, N2 sin corregir.

### Versión local (este repositorio)

- Corregida por Cline tras exportación.
- 5 skills modificadas: validate_url con `sys.argv`, validación COHORT_ID, ciclos con `seen_urls.txt`, TMPDIR validado, YAML cohorts corregido.
- **No desplegada al VPS.** Las correcciones no están en producción.

---

## 7. Pruebas reales frente a sintéticas y estáticas

### Pruebas reales (VPS)

| Skill | HTTP | Resultado | Código |
|---|---|---|---|
| 4geeks-auth | 200 | Autenticación válida | 0 |
| 4geeks-projects | 200 | 7 proyectos | 0 |
| 4geeks-pending | 200 | 7 no entregados | 0 |
| 4geeks-progress | 200 | 0% entrega, 0% aprobación | 0 |
| 4geeks-cohorts | 200 | 26 cohortes | 0 |
| 4geeks-grades | 200 | 7 sin calificar | 0 |

### Pruebas sintéticas (locales)

- **27 tests** en `tests/test_validate.py`: validación URL, COHORT_ID, ciclos, TMPDIR.
- Reimplementación Python. **Sin ejecución Bash real, sin API.**
- Resultado: 27/27 OK.

### Comprobaciones estáticas (locales)

- **17 checks** en `tests/check_syntax.py`: inspección de código fuente.
- Resultado: 17/17 OK.

---

## 8. Referencias a informes técnicos

| Archivo | Contenido |
|---|---|
| `AUDIT_REPORT.md` | Auditoría estática versión original (2026-12-21). Incompleto (truncado). |
| `AUDIT_FINAL.md` | Auditoría estática exportación definitiva VPS (2026-12-22). Contraste completo. |
| `LOCAL_FIXES.md` | Correcciones locales con código antes/después, pruebas y limitaciones. |

---

## 9. Conclusión de aprendizaje

1. **Construcción conversacional:** Skills desarrolladas mediante conversación con OpenClaw vía Telegram, usando `skill_workshop` para proposals. El proceso requiere gestionar ciclos de approval y verificación.

2. **Seguridad por diseño:** Token nunca expuesto. Redirecciones bloqueadas. URLs validadas estructuralmente. Archivos temporales con `umask 077` y `trap EXIT`.

3. **Madurez del código:** Auditoría original: 3 hallazgos altos (resueltos pre-exportación). Auditoría final: 2 medios + 1 bajo (corregidos localmente). 7 hallazgos no verificables por AUDIT_REPORT.md truncado.

4. **VPS vs local:** Producción funcional pero con vulnerabilidades de inyección shell. Versión local las corrige pero no está desplegada.

5. **Documentación:** Trazabilidad completa: prompts reales, resultados, auditorías, correcciones y limitaciones. Sin datos inventados.