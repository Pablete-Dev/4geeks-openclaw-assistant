---
name: "4geeks-cohorts"
description: "Consulta mis cohortes académicas en 4Geeks desde GET /v1/admissions/user/me."
allowed-tools:
  - exec
user-invocable: true
---

# 4Geeks Cohorts

Lista las cohortes académicas del estudiante autenticado con ID, nombre, academia, programa, stage, educational_status y rol. Identifica la cohorte 1809 como cohorte de trabajo actual sin confundirla con educational_status.

## Requisitos

- `TOKEN_4GEEKS` definido en el entorno del Gateway.
- `curl` y `python3` disponibles.

## Endpoint documentado

- **GET** `/v1/admissions/user/me` — devuelve `cohorts[]` con datos completos de cada cohorte.

Documentado en STUDENT_API_CALLS_REFERENCE.es.md — sección "Admissions — usuario y cohortes".

## Comportamiento

1. Verifica que `TOKEN_4GEEKS` no esté vacío.
2. Consulta `GET /v1/admissions/user/me` con timeouts 10s/30s, sin redirecciones.
3. Extrae el arreglo `cohorts` de la respuesta. Cada ítem contiene:
   - `cohort.id`, `cohort.name`, `cohort.slug`
   - `cohort.academy.name` (academia)
   - `cohort.syllabus_version.name` (programa)
   - `cohort.stage` (estado del cohorte: STARTED, INACTIVE, PREWORK, ENDED, etc.)
   - `educational_status` (ACTIVE, GRADUATED, SUSPENDED, DROPPED)
   - `role` (STUDENT, etc.)
4. **Distingue `stage` de `educational_status`**: `stage` es el estado interno del cohorte (STARTED, INACTIVE, etc.), `educational_status` es el estado de la inscripción del estudiante (ACTIVE, GRADUATED, etc.). Ambos se muestran por separado.
5. Identifica la cohorte ID 1809 (`latam-aie-pt-5`) como cohorte de trabajo actual y la marca con `← cohorte de trabajo`. No usa `educational_status` para determinar esto.
6. **Elimina duplicados por `cohort.id`**: si un mismo cohorte aparece múltiples veces, se muestra una sola vez (se conserva la primera ocurrencia).
7. Acepta `EDUCATIONAL_STATUS` opcional para filtrar por estado de inscripción (ej. ACTIVE, GRADUATED).
8. Gestiona errores: token ausente, error de red, 401/403, 404, 500, JSON inválido.
9. Si no hay cohortes, informa.
10. Muestra: ID, nombre, academia, programa (syllabus), stage, educational_status, role.
11. Nunca muestra el token.

## Implementación

```bash
if [ -z "$TOKEN_4GEEKS" ]; then
  echo "ERROR: TOKEN_4GEEKS no está definido."
  exit 1
fi

FILTER="${EDUCATIONAL_STATUS:-}"

resp=$(curl -s -w "\n%{http_code}" \
  --connect-timeout 10 --max-time 30 \
  -H "Authorization: Token $TOKEN_4GEEKS" \
  "https://breathecode.herokuapp.com/v1/admissions/user/me" 2>&1)
exit_code=$?
http_code=$(echo "$resp" | tail -1)
body=$(echo "$resp" | sed '$d')

if [ "$exit_code" -ne 0 ] || [ "$http_code" = "000" ]; then
  echo "ERROR: No se pudo conectar con la API (error de red, código curl: $exit_code)."
  exit 1
fi

case "$http_code" in
  200)
    python_exit=0
    echo "$body" | FILTER="$FILTER" python3 -c "
import os, sys, json

FILTER = os.environ.get('FILTER', '')

try:
    d = json.load(sys.stdin)
except json.JSONDecodeError as e:
    print(f'ERROR: No se pudo parsear la respuesta JSON: {e}')
    sys.exit(1)

raw_cohorts = d.get('cohorts', [])

# Eliminar duplicados por cohort.id
seen = set()
cohorts = []
for c in raw_cohorts:
    cid = c.get('cohort', {}).get('id')
    if cid and cid not in seen:
        seen.add(cid)
        cohorts.append(c)
    elif not cid:
        cohorts.append(c)

# Filtrar por educational_status si se especificó
if FILTER:
    cohorts = [c for c in cohorts if c.get('educational_status', '') == FILTER]

if not cohorts:
    print('No se encontraron cohortes.' + (f' (filtro: {FILTER})' if FILTER else ''))
    sys.exit(0)

print(f'Total: {len(cohorts)} cohorte(s)' + (f' (filtro: {FILTER})' if FILTER else ''))
print()

for c in cohorts:
    co = c.get('cohort', {})
    cid = co.get('id', '?')
    name = co.get('name', '(sin nombre)')
    academy = co.get('academy', {}).get('name', '?')
    syllabus = co.get('syllabus_version', {}).get('name', '?')
    stage = co.get('stage', '?')
    ed_status = c.get('educational_status', '?')
    role = c.get('role', '?')

    marker = '  ← cohorte de trabajo' if cid == 1809 else ''
    print(f'  [{cid}] {name}{marker}')
    print(f'       Academia: {academy}')
    print(f'       Programa: {syllabus}')
    print(f'       Stage: {stage}  |  Ed. Status: {ed_status}  |  Rol: {role}')
    print()
" || python_exit=$?
    exit $python_exit
    ;;
  401|403)
    echo "ERROR: Autenticación fallida (HTTP $http_code). Revisa TOKEN_4GEEKS."
    exit 1
    ;;
  *)
    echo "ERROR: Respuesta inesperada HTTP $http_code."
    exit 1
    ;;
esac
```
