---
name: "4geeks-grades"
description: "Consulta calificaciones de proyectos en 4Geeks desde GET /v1/assignment/task/{task_id}, manejando datos ausentes."
allowed-tools:
  - exec
user-invocable: true
---

# 4Geeks Grades

Consulta las calificaciones y resultados de revisión de los proyectos del estudiante autenticado.

## Requisitos

- `TOKEN_4GEEKS` definido en el entorno del Gateway.
- `curl` y `python3` disponibles.

## Endpoints documentados

- **GET** `/v1/assignment/user/me/task?task_type=PROJECT&cohort={cohort_id}` — lista paginada.
- **GET** `/v1/assignment/task/{task_id}` — detalle de tarea.

## Comportamiento

1. Verifica `TOKEN_4GEEKS` no vacío.
2. Cohorte 1809 por defecto; acepta `COHORT_ID`.
3. Paginación completa: itera `next`/`offset` hasta agotar páginas. Límite 500 proyectos. Deduplicación por `id`. Detecta ciclos (misma URL `next` repetida).
4. Cada petición respeta el tiempo restante del límite global de 120s (vía `$SECONDS`). Si una petición requiere más tiempo del disponible, se omite y reporta parcial.
5. Valida URLs mediante parser estructurado (`urllib.parse`):
   - HTTPS obligatorio.
   - Hostname exacto: `breathecode.herokuapp.com`.
   - Puerto: solo 443 o ausente (implícito).
   - Ruta: debe comenzar con `/v1/assignment/task/` (detalle) o `/v1/assignment/user/me/task` (lista).
   - Rechaza credenciales en URL (`username:password@`).
   - Rechaza cualquier otro hostname, IP o esquema.
6. Bloquea redirecciones en todas las peticiones: `curl` sin `-L`. Si el código HTTP es 3xx, rechaza y reporta error de seguridad.
7. Consulta detalle solo cuando `task_status` es APPROVED o REJECTED.
8. Distingue: campo ausente/null → "Sin calificación numérica", valor 0 → "Calificación: 0", valor numérico → "Calificación: {valor}".
9. Si falla detalle individual, reporta error sin detener proceso.
10. Códigos de salida: 0 = completo, 1 = errores en detalles, 2 = parcial (paginación incompleta, timeout, límite alcanzado, ciclo detectado).
11. Indica si resultados son completos o parciales en el resumen.
12. Gestiona errores: token ausente, red, 401/403, 404, 500, JSON inválido, URL inválida, timeout global, ciclo paginación.
13. Sin exponer token, sin supresión silenciosa.
14. Transferencia shell→Python: variables booleanas como enteros (0/1) vía entorno. JSON transferido por archivos temporales, no por interpolación en código.
15. **Seguridad de archivos temporales**: `umask 077`, `mktemp -d`, directorio 700, archivos 600. `trap EXIT` elimina directorio en éxito y error. Si `mktemp` falla → salida con error antes de cualquier operación.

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
ALLOWED_TASK_PATH="/v1/assignment/task/"
BASE_URL="https://${ALLOWED_HOST}"

umask 077
TMPDIR=$(mktemp -d /tmp/4geeks_grades.XXXXXXXX) || { echo "ERROR: tmpdir"; exit 1; }
chmod 700 "$TMPDIR"
trap "rm -rf '$TMPDIR'" EXIT

paginacion_completa=1
detalles_fallidos=0
pages_consulted=0

# Función de validación estructurada de URL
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

# ---- FASE 1: Paginación completa ----
echo "[]" > "$TMPDIR/all_tasks.json"
chmod 600 "$TMPDIR/all_tasks.json"
offset=0
limit=50
total_known=0
: > "$TMPDIR/seen_urls.txt"
chmod 600 "$TMPDIR/seen_urls.txt"

while true; do
  elapsed=$((SECONDS - START_SEC))
  if [ $elapsed -ge $GLOBAL_TIMEOUT ]; then
    echo "ERROR: Tiempo global excedido (${GLOBAL_TIMEOUT}s). Resultados parciales."
    paginacion_completa=0
    break
  fi

  remaining=$((GLOBAL_TIMEOUT - elapsed))
  req_timeout=30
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

  # Guardar página en archivo temporal
  echo "$body" > "$TMPDIR/page.json"; chmod 600 "$TMPDIR/page.json"
  python3 -c "
import json
with open('$TMPDIR/page.json') as f:
    d = json.load(f)
print(json.dumps({'results': d.get('results',[]), 'next': d.get('next'), 'count': d.get('count',0)}))
" > "$TMPDIR/page_extracted.json" 2>&1 || { echo "ERROR: Parseo página."; exit 1; }
  chmod 600 "$TMPDIR/page_extracted.json"

  current_next=$(python3 -c "import json; d=json.load(open('$TMPDIR/page_extracted.json')); n=d.get('next'); print(n if n else '')")

  # Detectar ciclo (cualquier URL repetida, no solo consecutiva)
  if [ -n "$current_next" ] && grep -sxF "$current_next" "$TMPDIR/seen_urls.txt" >/dev/null 2>&1; then
    echo "ERROR: Ciclo de paginación detectado."
    paginacion_completa=0
    break
  fi
  [ -n "$current_next" ] && echo "$current_next" >> "$TMPDIR/seen_urls.txt"

  # Merge deduplicado usando archivos temporales
  python3 -c "
import json
with open('$TMPDIR/all_tasks.json') as f: existing = json.load(f)
with open('$TMPDIR/page_extracted.json') as f: page = json.load(f)
ids = {t['id'] for t in existing if 'id' in t}
for t in page.get('results',[]):
    tid = t.get('id')
    if tid and tid not in ids:
        ids.add(tid)
        existing.append(t)
with open('$TMPDIR/all_tasks.json', 'w') as f: json.dump(existing, f)
" 2>&1 || { echo "ERROR: Merge de páginas."; exit 1; }
  chmod 600 "$TMPDIR/all_tasks.json"

  total_known=$(python3 -c "import json; print(json.load(open('$TMPDIR/page_extracted.json')).get('count',0))")
  task_count=$(python3 -c "import json; print(len(json.load(open('$TMPDIR/all_tasks.json'))))")

  if [ "$task_count" -ge $MAX_PROJECTS ]; then
    echo "ADVERTENCIA: Límite $MAX_PROJECTS alcanzado."
    paginacion_completa=0
    break
  fi

  [ -z "$current_next" ] || [ "$current_next" = "None" ] && { paginacion_completa=1; break; }
  offset=$((offset + limit))
done

total=$(python3 -c "import json; print(len(json.load(open('$TMPDIR/all_tasks.json'))))")
[ "$total_known" -gt 0 ] && [ "$total" -lt "$total_known" ] && paginacion_completa=0

[ "$total" -eq 0 ] && { echo "No hay proyectos asignados."; exit 0; }

# ---- FASE 2: Procesar detalles ----
# Pasar variables a Python como entorno (enteros, no strings booleanos)
export PAG_COMPLETA="$paginacion_completa"
export PAGES_CONSULTED="$pages_consulted"
export COHORT_ID="$COHORT_ID"
export TMPDIR="$TMPDIR"
python3 << 'PYEOF'
import os, sys, json, subprocess
from urllib.parse import urlparse

COHORT_ID = os.environ.get('COHORT_ID', '1809')
TOKEN = os.environ.get('TOKEN_4GEEKS', '')
ALLOWED_HOST = 'breathecode.herokuapp.com'
ALLOWED_TASK_PATH = '/v1/assignment/task/'
BASE = f'https://{ALLOWED_HOST}'
PAG_COMPLETA = bool(int(os.environ.get('PAG_COMPLETA', '1')))
PAGES = int(os.environ.get('PAGES_CONSULTED', '0'))
TMPDIR = os.environ.get('TMPDIR')

if not TMPDIR or not os.path.isdir(TMPDIR):
    print('ERROR: TMPDIR no definido o no es un directorio.')
    sys.exit(1)

def validate_url(url):
    try:
        p = urlparse(url)
    except:
        return False, 'URL mal formada'
    if p.scheme != 'https': return False, f'Esquema {p.scheme}'
    if p.hostname != ALLOWED_HOST: return False, f'Host {p.hostname}'
    if p.port is not None and p.port != 443: return False, f'Puerto {p.port}'
    if p.username or p.password: return False, 'Credenciales en URL'
    if not p.path.startswith(ALLOWED_TASK_PATH): return False, f'Ruta {p.path}'
    return True, 'OK'

with open(os.path.join(TMPDIR, 'all_tasks.json')) as f: tasks = json.load(f)
total = len(tasks)
det_ok = det_fail = calif = no_calif = 0
errores = []

print(f'Calificaciones — cohorte {COHORT_ID}')
print(f'Total proyectos: {total}')
print(f'Páginas: {PAGES}')
if not PAG_COMPLETA: print('⚠ Resultados parciales')
print()

for t in tasks:
    tid = t.get('id')
    title = t.get('title','(sin título)')
    ts = t.get('task_status','?')
    rs = t.get('revision_status','?')
    rv = t.get('reviewed_at') or '-'
    score = None; sp = False; fb = None

    if tid and ts in ('APPROVED','REJECTED'):
        det_ok += 1
        u = f'{BASE}/v1/assignment/task/{tid}'
        ok, reason = validate_url(u)
        if not ok:
            errores.append(f'URL inválida tarea {tid}: {reason}')
            det_fail += 1; continue
        try:
            r = subprocess.run(['curl','-s','--connect-timeout','10','--max-time','30',
                '-H',f'Authorization: Token {TOKEN}', u],
                capture_output=True,text=True,timeout=35)
            if r.returncode != 0:
                errores.append(f'curl {r.returncode} tarea {tid}')
                det_fail += 1; continue
            d = json.loads(r.stdout)
            for c in ['score','grade','points','rating','qualification']:
                if c in d: sp = True
                if c in d and d[c] is not None: score = d[c]; break
                if c in d: break
            for c in ['feedback','reviewer_notes','teacher_notes']:
                if c in d and d[c] is not None:
                    f_ = str(d[c]).strip()
                    if f_: fb = f_; break
        except Exception as e:
            errores.append(f'Error tarea {tid}: {type(e).__name__}')
            det_fail += 1

    print(f'  {title}')
    print(f'    Estado: {ts}  |  Revisión: {rs}  |  Revisado: {rv}')
    if sp:
        calif += 1
        if score is None: print('    Calificación: Sin calificación numérica (null)')
        elif score == 0 or score == 0.0: print('    Calificación: 0')
        else: print(f'    Calificación: {score}')
    else:
        no_calif += 1
        if ts in ('APPROVED','REJECTED'): print('    Calificación: Sin calificación numérica')
        elif ts == 'DONE': print('    Calificación: No disponible (pendiente revisión)')
        else: print('    Calificación: No disponible (pendiente entrega)')
    if fb: print(f'    Feedback: {fb[:200]}')
    print()

for e in errores: print(f'  ⚠ {e}')
if errores: print()

print('--- Resumen ---')
print(f'  Total proyectos:       {total}')
print(f'  Páginas consultadas:   {PAGES}')
print(f'  Detalles consultados:  {det_ok}')
print(f'  Detalles fallidos:     {det_fail}')
print(f'  Con calificación:      {calif}')
print(f'  Sin calificación:      {no_calif}')
print(f'  Resultados:            {"completos" if PAG_COMPLETA else "parciales"}')

# Salida con código según resultados
if det_fail > 0:
    sys.exit(1)
elif not PAG_COMPLETA:
    sys.exit(2)
else:
    sys.exit(0)
PYEOF
pyth_exit=$?

exit $pyth_exit
```
