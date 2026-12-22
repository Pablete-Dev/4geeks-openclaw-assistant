---
name: "4geeks-pending"
description: "Lista proyectos pendientes en 4Geeks filtrando task_status=PENDING, distinguiendo no entregados vs. pendientes de revisión o corrección."
allowed-tools:
  - exec
user-invocable: true
---

# 4Geeks Pending

Lista los proyectos pendientes del estudiante autenticado consultando todos los proyectos de la cohorte y clasificándolos localmente según `task_status`, `revision_status` y `delivered_at`.

## Requisitos

- `TOKEN_4GEEKS` definido en el entorno del Gateway.
- `curl` y `python3` disponibles.

## Endpoint

`GET /v1/assignment/user/me/task?task_type=PROJECT&cohort={cohort_id}`

Sin filtro `task_status` en el endpoint — clasificación local. Documentado en STUDENT_API_CALLS_REFERENCE.es.md.

## Comportamiento

1. Verifica `TOKEN_4GEEKS` no vacío.
2. Cohorte 1809 por defecto; acepta `COHORT_ID`.
3. Paginación completa: itera `next`/`offset` hasta agotar. Límite 500. Deduplicación por `id`. Detecta ciclos.
4. Valida URLs: HTTPS, hostname `breathecode.herokuapp.com`, puerto 443, sin credenciales, ruta documentada.
5. Bloquea redirecciones: `curl` sin `-L`; 3xx rechazado como error.
6. Timeout global 120s vía `$SECONDS`, peticiones ajustadas al tiempo restante.
7. Clasifica cada proyecto con categorías **mutuamente excluyentes** en este orden de evaluación. **Consistente con 4geeks-progress:**

   | Categoría | Prioridad | Condición |
   |---|---|---|
   | **❓ Indeterminado** | 0ª | Combinaciones no documentadas: APPROVED+REJECTED (contradictorio), DONE+revision_status=APPROVED (sin respaldo), PENDING+delivered_at, DONE+no-delivered_at, status vacío/desconocido |
   | **🟠 Requiere correcciones** | 1ª | `task_status` = REJECTED o `revision_status` = REJECTED |
   | **🟡 Pendiente de revisión** | 2ª | `task_status` = DONE y `delivered_at` existe (revision_status no REJECTED ni APPROVED) |
   | **🔴 No entregado** | 3ª | `task_status` = PENDING y `delivered_at` es null |
   | **✅ Aprobado (excluido)** | — | `task_status` = APPROVED y no contradictorio — no se incluye en pendientes |
   | **❓ Indeterminado** | 4ª | Cualquier otra combinación residual |

   Combinaciones en indeterminado:
   - `task_status` = APPROVED con `revision_status` = REJECTED (contradictorio)
   - `task_status` = DONE con `revision_status` = APPROVED (sin respaldo documental)
   - `task_status` = PENDING con `delivered_at` presente (contradictorio)
   - `task_status` = DONE sin `delivered_at` (contradictorio)
   - `task_status` vacío o desconocido
   - Cualquier otro valor no documentado

8. Si `count` de API no coincide con únicos recuperados, reporta parcial.
9. Códigos de salida: 0 = completo, 1 = error, 2 = parcial.
10. Sin supresión silenciosa. Sin exponer token.
11. Archivos temporales: `umask 077`, `mktemp -d`, directorios 700, archivos 600, `trap rm -rf EXIT`.
12. Variables shell→Python como enteros vía entorno. JSON por archivos temporales.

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

umask 077
TMPDIR=$(mktemp -d /tmp/4geeks_pending.XXXXXXXX) || { echo "ERROR: tmpdir"; exit 1; }
chmod 700 "$TMPDIR"
trap "rm -rf '$TMPDIR'" EXIT

paginacion_completa=1
pages_consulted=0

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
  validate_url "$page_url" "$ALLOWED_LIST_PATH" || { echo "ERROR: URL inválida."; exit 1; }

  resp=$(curl -s -w "\n%{http_code}" \
    --connect-timeout 10 --max-time $req_timeout \
    -H "Authorization: Token $TOKEN_4GEEKS" \
    "$page_url" 2>&1)
  exit_code=$?
  http_code=$(echo "$resp" | tail -1)
  body=$(echo "$resp" | sed '$d')

  case "$http_code" in
    30[0-9]|31[0-9]|32[0-9])
      echo "ERROR: Redirección detectada (HTTP $http_code). Bloqueada."; exit 1 ;;
  esac
  [ "$exit_code" -ne 0 ] || [ "$http_code" = "000" ] && { echo "ERROR: Red curl $exit_code."; exit 1; }
  [ "$http_code" != "200" ] && { echo "ERROR: HTTP $http_code."; exit 1; }

  pages_consulted=$((pages_consulted + 1))

  echo "$body" > "$TMPDIR/page.json"; chmod 600 "$TMPDIR/page.json"
  python3 -c "
import json
with open('$TMPDIR/page.json') as f: d = json.load(f)
print(json.dumps({'results':d.get('results',[]),'next':d.get('next'),'count':d.get('count',0)}))
" > "$TMPDIR/page_extracted.json" 2>&1 || { echo "ERROR: Parseo."; exit 1; }
  chmod 600 "$TMPDIR/page_extracted.json"

  current_next=$(python3 -c "import json; d=json.load(open('$TMPDIR/page_extracted.json')); n=d.get('next'); print(n if n else '')")
  if [ -n "$current_next" ] && grep -sxF "$current_next" "$TMPDIR/seen_urls.txt" >/dev/null 2>&1; then
    echo "ERROR: Ciclo."; paginacion_completa=0; break
  fi
  [ -n "$current_next" ] && echo "$current_next" >> "$TMPDIR/seen_urls.txt"

  python3 -c "
import json
with open('$TMPDIR/all_tasks.json') as f: e=json.load(f)
with open('$TMPDIR/page_extracted.json') as f: p=json.load(f)
ids={t['id'] for t in e if 'id' in t}
for t in p.get('results',[]):
    tid=t.get('id')
    if tid and tid not in ids: ids.add(tid); e.append(t)
with open('$TMPDIR/all_tasks.json','w') as f: json.dump(e,f)
" 2>&1 || { echo "ERROR: Merge."; exit 1; }

  total_known=$(python3 -c "import json; print(json.load(open('$TMPDIR/page_extracted.json')).get('count',0))")
  task_count=$(python3 -c "import json; print(len(json.load(open('$TMPDIR/all_tasks.json'))))")

  [ "$task_count" -ge $MAX_PROJECTS ] && { echo "ADVERTENCIA: Límite $MAX_PROJECTS."; paginacion_completa=0; break; }
  [ -z "$current_next" ] || [ "$current_next" = "None" ] && { paginacion_completa=1; break; }
  offset=$((offset + limit))
done

total=$(python3 -c "import json; print(len(json.load(open('$TMPDIR/all_tasks.json'))))")
[ "$total_known" -gt 0 ] && [ "$total" -lt "$total_known" ] && paginacion_completa=0
[ "$total" -eq 0 ] && { echo "No hay proyectos asignados."; exit 0; }

export PAG_COMPLETA="$paginacion_completa"
export PAGES_CONSULTED="$pages_consulted"
export TOTAL_KNOWN="$total_known"
export TMPDIR="$TMPDIR"
python3 << 'PYEOF'
import os, sys, json

PAG_COMPLETA = bool(int(os.environ.get('PAG_COMPLETA', '1')))
PAGES = int(os.environ.get('PAGES_CONSULTED', '0'))
TOTAL_KNOWN = int(os.environ.get('TOTAL_KNOWN', '0'))
TMPDIR = os.environ.get('TMPDIR')

if not TMPDIR:
    print('ERROR: TMPDIR no definido.')
    sys.exit(1)

with open(os.path.join(TMPDIR, 'all_tasks.json')) as f:
    tasks = json.load(f)

if TOTAL_KNOWN > 0 and len(tasks) < TOTAL_KNOWN:
    PAG_COMPLETA = False

# Clasificación mutuamente excluyente consistente con 4geeks-progress
cats = {
    'indeterminado': [],
    'requiere_correccion': [],
    'pendiente_revision': [],
    'no_entregado': []
}

for t in tasks:
    tstatus = t.get('task_status', '')
    rstatus = t.get('revision_status', '')
    delivered = t.get('delivered_at')

    # 0ª: Indeterminado — sin respaldo documental o contradictorio
    if tstatus == 'APPROVED' and rstatus == 'REJECTED':
        cats['indeterminado'].append(t)
    elif tstatus == 'DONE' and rstatus == 'APPROVED':
        cats['indeterminado'].append(t)
    elif tstatus == 'PENDING' and delivered:
        cats['indeterminado'].append(t)
    elif tstatus == 'DONE' and not delivered:
        cats['indeterminado'].append(t)
    elif tstatus not in ('PENDING', 'DONE', 'APPROVED', 'REJECTED', ''):
        cats['indeterminado'].append(t)

    # Aprobado no contradictorio: excluir (no es pendiente)
    elif tstatus == 'APPROVED':
        continue

    # 1ª: Requiere correcciones
    elif tstatus == 'REJECTED' or rstatus == 'REJECTED':
        cats['requiere_correccion'].append(t)

    # 2ª: Pendiente de revisión
    elif tstatus == 'DONE' and delivered:
        cats['pendiente_revision'].append(t)

    # 3ª: No entregado
    elif tstatus == 'PENDING' and not delivered:
        cats['no_entregado'].append(t)

    # 4ª: Indeterminado residual
    else:
        cats['indeterminado'].append(t)

total_pend = sum(len(v) for v in cats.values())

if total_pend == 0:
    print('No hay proyectos pendientes.')
    if not PAG_COMPLETA:
        sys.exit(2)
    else:
        sys.exit(0)

print(f'Total pendientes: {total_pend}')
print(f'Páginas consultadas: {PAGES}')
if not PAG_COMPLETA:
    print(f'⚠ Resultados parciales: count API={TOTAL_KNOWN}, únicos={len(tasks)}')
print()

if cats['no_entregado']:
    print('🔴 No entregados:')
    for t in cats['no_entregado']:
        print(f'  \u2022 {t.get("title", "(sin título)")}')

if cats['pendiente_revision']:
    print()
    print('🟡 Pendientes de revisión:')
    for t in cats['pendiente_revision']:
        d = (t.get('delivered_at') or '')[:10]
        print(f'  \u2022 {t.get("title", "(sin título)")}  (entregado: {d})')

if cats['requiere_correccion']:
    print()
    print('🟠 Requieren correcciones:')
    for t in cats['requiere_correccion']:
        d = (t.get('delivered_at') or '')[:10]
        print(f'  \u2022 {t.get("title", "(sin título)")}  (entregado: {d})')

if cats['indeterminado']:
    print()
    print('❓ Indeterminados (sin respaldo documental):')
    for t in cats['indeterminado']:
        tid = t.get('id', '?')
        ts = t.get('task_status', '?')
        rs = t.get('revision_status', '?')
        dlv = 'sí' if t.get('delivered_at') else 'no'
        print(f'  \u2022 ID {tid}: {t.get("title", "(sin título)")}  ({ts}/{rs}, entregado: {dlv})')

if not PAG_COMPLETA:
    sys.exit(2)
else:
    sys.exit(0)
PYEOF
pyth_exit=$?

exit $pyth_exit
```
