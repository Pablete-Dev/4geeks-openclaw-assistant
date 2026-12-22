---
name: "4geeks-projects"
description: "Consulta proyectos académicos asignados en 4Geeks: GET /v1/assignment/user/me/task con task_type=PROJECT."
allowed-tools:
  - exec
user-invocable: true
---

# 4Geeks Projects

Lista los proyectos académicos (tipo PROJECT) asignados al estudiante autenticado, con título, estado y fechas de entrega.

## Requisitos

- `TOKEN_4GEEKS` definido en el entorno del Gateway.
- `curl` y `python3` disponibles.

## Endpoint

`GET /v1/assignment/user/me/task?task_type=PROJECT&cohort={cohort_id}`

Documentado en STUDENT_API_CALLS_REFERENCE.es.md — sección "Assignments — tareas y entregas".

## Comportamiento

1. Verifica que `TOKEN_4GEEKS` no esté vacío.
2. Por defecto usa cohorte ID 1809 (`latam-aie-pt-5`). Acepta `COHORT_ID` opcional.
3. Paginación completa: itera `next`/`offset` hasta agotar páginas. Límite 500 proyectos. Deduplicación por `id`. Detecta ciclos (misma URL `next` repetida).
4. Valida URLs mediante parser estructurado: HTTPS, hostname exacto `breathecode.herokuapp.com`, puerto 443, sin credenciales, rutas documentadas.
5. Bloquea redirecciones: `curl` sin `-L`. Códigos 3xx rechazados como error de seguridad.
6. Cada petición respeta el tiempo restante del límite global de 120s (vía `$SECONDS`).
7. Gestiona errores: token ausente, error de red (exit code + HTTP 000), 401/403, 404, 500, redirección, JSON inválido, timeout global, ciclo paginación.
8. Muestra título, `task_status` (PENDING/DONE/APPROVED/REJECTED), `revision_status` y `delivered_at` sin alterar sus valores.
9. Si la lista está vacía, informa "No hay proyectos asignados".
10. Si `count` de la API no coincide con los registros únicos recuperados, reporta como resultados parciales.
11. Códigos de salida: 0 = completo, 1 = error, 2 = parcial (timeout, límite, ciclo, count mismatch).
12. Sin supresión silenciosa de errores. Sin exponer token.
13. Transferencia shell→Python: variables como enteros vía entorno. JSON por archivos temporales.
14. Archivos temporales con `umask 077`, `mktemp -d`, directorios 700, archivos 600, limpieza via `trap`.

## Estados oficiales

- **task_status:** PENDING, DONE, APPROVED, REJECTED
- **revision_status:** PENDING, APPROVED, REJECTED (cuando aplica)

## Implementación

```bash
if [ -z "$TOKEN_4GEEKS" ]; then
  echo "ERROR: TOKEN_4GEEKS no está definido."
  exit 1
fi

COHORT_ID="${COHORT_ID:-1809}"
case "$COHORT_ID" in ''|0|*[!0-9]*) echo "ERROR: COHORT_ID debe ser un número entero positivo."; exit 1 ;; esac
MAX_PROJECTS=500
GLOBAL_TIMEOUT=120
START_SEC=$SECONDS
ALLOWED_HOST="breathecode.herokuapp.com"
ALLOWED_LIST_PATH="/v1/assignment/user/me/task"
BASE_URL="https://${ALLOWED_HOST}"

# umask restrictivo antes de crear temporales
umask 077

# Directorio temporal seguro
TMPDIR=$(mktemp -d /tmp/4geeks_projects.XXXXXXXX) || { echo "ERROR: No se pudo crear tmpdir."; exit 1; }
chmod 700 "$TMPDIR"
trap "rm -rf '$TMPDIR'" EXIT

paginacion_completa=1
pages_consulted=0

# Validación estructurada de URL
validate_url() {
  python3 -c "
import sys; from urllib.parse import urlparse
url = sys.argv[1]
prefix = sys.argv[2]
ALLOWED_HOST = 'breathecode.herokuapp.com'
try: p = urlparse(url)
except: print('ERROR'); sys.exit(1)
if p.scheme != 'https': print('ERROR'); sys.exit(1)
if p.hostname != ALLOWED_HOST: print('ERROR'); sys.exit(1)
if p.port is not None and p.port != 443: print('ERROR'); sys.exit(1)
if p.username or p.password: print('ERROR'); sys.exit(1)
if not p.path.startswith(prefix): print('ERROR'); sys.exit(1)
print('OK')
" "$1" "$2" 2>&1
  return $?
}

# ---- Paginación completa ----
echo "[]" > "$TMPDIR/all_tasks.json"
chmod 600 "$TMPDIR/all_tasks.json"
offset=0; limit=50; total_known=0
: > "$TMPDIR/seen_urls.txt"
chmod 600 "$TMPDIR/seen_urls.txt"

while true; do
  elapsed=$((SECONDS - START_SEC))
  if [ $elapsed -ge $GLOBAL_TIMEOUT ]; then
    echo "ERROR: Tiempo global excedido (${GLOBAL_TIMEOUT}s). Resultados parciales."
    paginacion_completa=0; break
  fi

  remaining=$((GLOBAL_TIMEOUT - elapsed)); req_timeout=30
  [ $remaining -lt $req_timeout ] && req_timeout=$remaining
  [ $req_timeout -lt 5 ] && { echo "ERROR: Tiempo insuficiente."; paginacion_completa=0; break; }

  page_url="${BASE_URL}/v1/assignment/user/me/task?task_type=PROJECT&cohort=${COHORT_ID}&limit=${limit}&offset=${offset}"

  validate_url "$page_url" "$ALLOWED_LIST_PATH" || { echo "ERROR: URL lista no válida."; exit 1; }

  resp=$(curl -s -w "\n%{http_code}" \
    --connect-timeout 10 --max-time $req_timeout \
    -H "Authorization: Token $TOKEN_4GEEKS" \
    "$page_url" 2>&1)
  exit_code=$?
  http_code=$(echo "$resp" | tail -1)
  body=$(echo "$resp" | sed '$d')

  case "$http_code" in
    30[0-9]|31[0-9]|32[0-9])
      echo "ERROR: Redirección detectada (HTTP $http_code). Bloqueada."
      exit 1 ;;
  esac

  if [ "$exit_code" -ne 0 ] || [ "$http_code" = "000" ]; then
    echo "ERROR: Error de red (curl: $exit_code)."
    exit 1
  fi
  if [ "$http_code" != "200" ]; then
    echo "ERROR: HTTP $http_code."
    exit 1
  fi

  pages_consulted=$((pages_consulted + 1))

  echo "$body" > "$TMPDIR/page.json"
  chmod 600 "$TMPDIR/page.json"
  python3 -c "
import json
with open('$TMPDIR/page.json') as f: d = json.load(f)
print(json.dumps({'results': d.get('results',[]), 'next': d.get('next'), 'count': d.get('count',0)}))
" > "$TMPDIR/page_extracted.json" 2>&1 || { echo "ERROR: Parseo página."; exit 1; }
  chmod 600 "$TMPDIR/page_extracted.json"

  current_next=$(python3 -c "import json; d=json.load(open('$TMPDIR/page_extracted.json')); n=d.get('next'); print(n if n else '')")

  # Detectar ciclo (cualquier URL repetida, no solo consecutiva)
  if [ -n "$current_next" ] && grep -sxF "$current_next" "$TMPDIR/seen_urls.txt" >/dev/null 2>&1; then
    echo "ERROR: Ciclo de paginación detectado."
    paginacion_completa=0; break
  fi
  [ -n "$current_next" ] && echo "$current_next" >> "$TMPDIR/seen_urls.txt"

  # Merge deduplicado
  python3 -c "
import json
with open('$TMPDIR/all_tasks.json') as f: existing = json.load(f)
with open('$TMPDIR/page_extracted.json') as f: page = json.load(f)
ids = {t['id'] for t in existing if 'id' in t}
for t in page.get('results',[]):
    tid = t.get('id')
    if tid and tid not in ids:
        ids.add(tid); existing.append(t)
with open('$TMPDIR/all_tasks.json', 'w') as f: json.dump(existing, f)
" 2>&1 || { echo "ERROR: Merge de páginas."; exit 1; }

  total_known=$(python3 -c "import json; print(json.load(open('$TMPDIR/page_extracted.json')).get('count',0))")
  task_count=$(python3 -c "import json; print(len(json.load(open('$TMPDIR/all_tasks.json'))))")

  if [ "$task_count" -ge $MAX_PROJECTS ]; then
    echo "ADVERTENCIA: Límite $MAX_PROJECTS alcanzado."
    paginacion_completa=0; break
  fi

  [ -z "$current_next" ] || [ "$current_next" = "None" ] && { paginacion_completa=1; break; }
  offset=$((offset + limit))
done

total=$(python3 -c "import json; print(len(json.load(open('$TMPDIR/all_tasks.json'))))")
[ "$total_known" -gt 0 ] && [ "$total" -lt "$total_known" ] && paginacion_completa=0

if [ "$total" -eq 0 ]; then
  echo "No hay proyectos asignados."
  exit 0
fi

# ---- Mostrar resultados ----
export PAG_COMPLETA="$paginacion_completa"
export PAGES_CONSULTED="$pages_consulted"
export TOTAL_KNOWN="$total_known"
export TMPDIR="$TMPDIR"
python3 -c "
import os, sys, json

PAG_COMPLETA = bool(int(os.environ.get('PAG_COMPLETA', '1')))
PAGES = int(os.environ.get('PAGES_CONSULTED', '0'))
TOTAL_KNOWN = int(os.environ.get('TOTAL_KNOWN', '0'))
TMPDIR = os.environ.get('TMPDIR')

if not TMPDIR or not os.path.isdir(TMPDIR):
    print('ERROR: TMPDIR no definido o inválido.')
    sys.exit(1)

with open(os.path.join(TMPDIR, 'all_tasks.json')) as f: tasks = json.load(f)
total = len(tasks)

# Verificar coincidencia count vs únicos
if TOTAL_KNOWN > 0 and total < TOTAL_KNOWN:
    PAG_COMPLETA = False

print(f'Total: {total} proyecto(s)')
print(f'Páginas consultadas: {PAGES}')
if not PAG_COMPLETA:
    print(f'⚠ Resultados parciales: count API={TOTAL_KNOWN}, únicos recuperados={total}')
print()

for t in tasks:
    title = t.get('title', '(sin título)')
    tstatus = t.get('task_status', '?')
    rstatus = t.get('revision_status', '?')
    delivered = t.get('delivered_at') or ''
    if delivered:
        delivered = delivered[:10]
    else:
        delivered = '-'
    print(f'  {title}')
    print(f'    Estado: {tstatus}  |  Revisión: {rstatus}  |  Entrega: {delivered}')

if not PAG_COMPLETA:
    sys.exit(2)
else:
    sys.exit(0)
" 2>&1
pyth_exit=$?

exit $pyth_exit
```
