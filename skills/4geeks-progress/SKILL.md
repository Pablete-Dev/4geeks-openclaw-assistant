---
name: "4geeks-progress"
description: "Genera resumen de progreso académico en 4Geeks: totales únicos, % entrega y aprobación con manejo de N/D, indeterminados y parciales."
allowed-tools:
  - exec
user-invocable: true
---

# 4Geeks Progress

Genera un resumen del progreso académico del estudiante autenticado en la cohorte activa, clasificando los proyectos únicos recuperados y calculando porcentajes de entrega y aprobación con manejo explícito de casos límite.

## Requisitos

- `TOKEN_4GEEKS` definido en el entorno del Gateway.
- `curl` y `python3` disponibles.

## Endpoint

`GET /v1/assignment/user/me/task?task_type=PROJECT&cohort={cohort_id}`

## Comportamiento

1. Verifica `TOKEN_4GEEKS` no vacío.
2. Cohorte 1809 por defecto; acepta `COHORT_ID`.
3. Paginación completa: itera `next`/`offset` hasta agotar. Límite 500. Deduplicación por `id`. Detecta ciclos.
4. Valida URLs: HTTPS, hostname `breathecode.herokuapp.com`, puerto 443, sin credenciales, ruta documentada.
5. Bloquea redirecciones: `curl` sin `-L`; 3xx rechazado como error.
6. Timeout global 120s vía `$SECONDS`, peticiones ajustadas al tiempo restante.
7. **Métricas calculadas exclusivamente sobre proyectos únicos recuperados** (deduplicados por `id`).
8. Clasifica cada proyecto con categorías **mutuamente excluyentes** evaluadas en este orden. Criterios consistentes con 4geeks-pending:

   | Categoría | Prioridad | Condición |
   |---|---|---|
   | **❓ Indeterminado** | 0ª | Combinaciones contradictorias o sin respaldo documental: APPROVED+REJECTED, DONE+revision_status=APPROVED, DONE sin delivered_at, PENDING+delivered_at, status vacío/desconocido |
   | **✅ Aprobado** | 1ª | `task_status` = APPROVED y `revision_status` ≠ REJECTED (no contradictorio) |
   | **🟠 Requiere correcciones** | 2ª | `task_status` = REJECTED o `revision_status` = REJECTED |
   | **🟡 Pendiente de revisión** | 3ª | `task_status` = DONE y `delivered_at` existe (revision_status no REJECTED ni APPROVED) |
   | **🔴 No entregado** | 4ª | `task_status` = PENDING y `delivered_at` es null |
   | **❓ Indeterminado** | 5ª | Cualquier otra combinación residual |

9. **Cálculo de entregas**: Se distinguen dos tipos:
   - **Entregas confirmadas por fecha**: proyectos con `delivered_at` no nulo y estado documentado no contradictorio.
   - **Entregas inferidas por estado**: proyectos sin `delivered_at` pero cuyo `task_status` documentado implica entrega (APROBADO o REJECTED). Se muestran por separado en el reporte.
   - **% entrega** = (pendiente_revision + requiere_correccion + aprobado) / total × 100
   - Proyectos indeterminados no se contabilizan en el numerador de entrega ni aprobación. El reporte informa que si se resolvieran, ambas métricas podrían aumentar.
   
10. **Cálculo de aprobación**: Se considera aprobado únicamente un proyecto clasificado en la categoría `✅ Aprobado`. No se infiere aprobación desde ningún otro estado.
    - **% aprobación** = aprobados / total × 100

11. **Manejo de total = 0**: Si no hay proyectos, muestra estructura completa con porcentajes como **N/D** (no división por cero, no ocultar). No se usa `0.0%` ambiguo.

12. **Datos parciales**: Si el `count` de API no coincide con los registros únicos recuperados, o si se alcanzó el límite de 500 o el timeout global:
    - Las métricas se muestran con advertencia explícita: **"⚠ Datos provisionales — los porcentajes reflejan solo los proyectos recuperados, no el total real del curso."**
    - Código de salida **2** (no 0, no 1).

13. **Reporte de estados indeterminados**: Si hay proyectos en `❓ Indeterminado`, se muestra un desglose de los valores que los causaron y se informa su impacto: estos proyectos no se contabilizan ni como entregados ni como aprobados, lo que subestima ambas métricas.

14. **Verificación de suma**: La suma de todas las categorías (incluyendo indeterminados) debe coincidir exactamente con el total de proyectos únicos. Si no coincide → error (exit 1).

15. **Seguridad de archivos temporales**: `umask 077`, `mktemp -d`, directorio 700, archivos 600, `trap rm -rf EXIT`. `TMPDIR` se exporta al heredoc Python. **No hay fallback a `/tmp`**: si `TMPDIR` no está definido o no es un directorio válido en Python, el script falla con error explícito (exit 1). Si `mktemp` falla en shell → error antes de cualquier operación.

16. Muestra: cohorte, fecha/hora UTC, total, desglose por categoría, entregas confirmadas vs inferidas, % entrega, % aprobación, nota de alcance, y si hay indeterminados su desglose e impacto.

17. Códigos de salida: 0 = completo, 1 = error, 2 = parcial (count mismatch, timeout, límite, ciclo).

18. Sin supresión silenciosa. Sin exponer token.

19. Variables shell→Python como enteros vía entorno. JSON por archivos temporales.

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
TMPDIR=$(mktemp -d /tmp/4geeks_progress.XXXXXXXX) || { echo "ERROR: tmpdir"; exit 1; }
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
try:
  p=urlparse(url)
  if p.scheme != 'https': print('ERROR: scheme'); sys.exit(1)
  if p.hostname != ALLOWED_HOST: print('ERROR: host'); sys.exit(1)
  if p.port is not None and p.port != 443: print('ERROR: port'); sys.exit(1)
  if p.username or p.password: print('ERROR: creds'); sys.exit(1)
  if not p.path.startswith(prefix): print('ERROR: path'); sys.exit(1)
  print('OK')
except: print('ERROR'); sys.exit(1)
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

  [ "$task_count" -ge $MAX_PROJECTS ] && { echo "ADVERTENCIA: Límite $MAX_PROJECTS alcanzado."; paginacion_completa=0; break; }
  [ -z "$current_next" ] || [ "$current_next" = "None" ] && { paginacion_completa=1; break; }
  offset=$((offset + limit))
done

total=$(python3 -c "import json; print(len(json.load(open('$TMPDIR/all_tasks.json'))))")
[ "$total_known" -gt 0 ] && [ "$total" -lt "$total_known" ] && paginacion_completa=0

export PAG_COMPLETA="$paginacion_completa"
export PAGES_CONSULTED="$pages_consulted"
export TOTAL_KNOWN="$total_known"
export TMPDIR="$TMPDIR"
export COHORT_ID="$COHORT_ID"
python3 << 'PYEOF'
import os, sys, json
from datetime import datetime, timezone

PAG_COMPLETA = bool(int(os.environ.get('PAG_COMPLETA', '1')))
PAGES = int(os.environ.get('PAGES_CONSULTED', '0'))
TOTAL_KNOWN = int(os.environ.get('TOTAL_KNOWN', '0'))
COHORT = os.environ.get('COHORT_ID', '1809')
TMPDIR = os.environ.get('TMPDIR')

# Sin fallback a /tmp: si TMPDIR no está definido o no es directorio, error explícito
if not TMPDIR or not os.path.isdir(TMPDIR):
    print('ERROR: TMPDIR no definido o inválido.')
    sys.exit(1)

with open(os.path.join(TMPDIR, 'all_tasks.json')) as f:
    tasks = json.load(f)

total = len(tasks)

# Clasificación mutuamente excluyente consistente con 4geeks-pending
cats = {
    'aprobado': [],
    'requiere_correccion': [],
    'pendiente_revision': [],
    'no_entregado': [],
    'indeterminado': []
}

for t in tasks:
    tstatus = t.get('task_status', '')
    rstatus = t.get('revision_status', '')
    delivered = t.get('delivered_at')

    # 0ª: Indeterminado — contradictorio o sin respaldo documental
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
    # 1ª: Aprobado (no contradictorio)
    elif tstatus == 'APPROVED':
        cats['aprobado'].append(t)
    # 2ª: Requiere correcciones
    elif tstatus == 'REJECTED' or rstatus == 'REJECTED':
        cats['requiere_correccion'].append(t)
    # 3ª: Pendiente de revisión
    elif tstatus == 'DONE' and delivered:
        cats['pendiente_revision'].append(t)
    # 4ª: No entregado
    elif tstatus == 'PENDING' and not delivered:
        cats['no_entregado'].append(t)
    # 5ª: Indeterminado residual
    else:
        cats['indeterminado'].append(t)

ap = len(cats['aprobado'])
rc = len(cats['requiere_correccion'])
pr = len(cats['pendiente_revision'])
ne = len(cats['no_entregado'])
ind = len(cats['indeterminado'])

# Verificar suma = total
if ap + rc + pr + ne + ind != total:
    print(f'ERROR: Suma categorías ({ap+rc+pr+ne+ind}) != total ({total})')
    sys.exit(1)

now = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')

print(f'Resumen de progreso — cohorte {COHORT}')
print(f'Consulta: {now}')
print(f'Páginas consultadas: {PAGES}')
print()

es_provisional = False

if not PAG_COMPLETA:
    es_provisional = True
    print('⚠ Datos provisionales — los porcentajes reflejan solo los')
    print(f'  proyectos recuperados ({total} de {TOTAL_KNOWN} reportados por la API).')
    print('  No representan el progreso real del curso.')
    print()

print(f'Total de proyectos únicos: {total}')
print()

if total == 0:
    print('  ✅ Aprobados:                0')
    print('  🟠 Requieren corrección:     0')
    print('  🟡 Pendientes de revisión:   0')
    print('  🔴 No entregados:            0')
    print('  ❓ Indeterminados:           0')
    print()
    print('  📊 % Entrega:      N/D  (sin proyectos)')
    print('  📊 % Aprobación:   N/D  (sin proyectos)')
    print()
    print('No hay proyectos asignados en esta cohorte.')
    sys.exit(0)

# Entregas confirmadas por fecha
confirmadas = len([t for t in cats['aprobado'] if t.get('delivered_at')]) \
            + len([t for t in cats['requiere_correccion'] if t.get('delivered_at')]) \
            + len([t for t in cats['pendiente_revision'] if t.get('delivered_at')])

# Entregas inferidas por estado (sin delivered_at pero estado documentado que implica entrega)
inferidas = len([t for t in cats['aprobado'] if not t.get('delivered_at')]) \
          + len([t for t in cats['requiere_correccion'] if not t.get('delivered_at')])

# Métricas
entregados = pr + rc + ap
pct_entrega = (entregados / total * 100) if total > 0 else 0.0
pct_aprobacion = (ap / total * 100) if total > 0 else 0.0

print(f'  ✅ Aprobados:              {ap:>3}')
print(f'  🟠 Requieren corrección:   {rc:>3}')
print(f'  🟡 Pendientes de revisión: {pr:>3}')
print(f'  🔴 No entregados:          {ne:>3}')

if ind > 0:
    print(f'  ❓ Indeterminados:         {ind:>3}')
    print()
    print('  Desglose de indeterminados:')
    for t in cats['indeterminado']:
        tid = t.get('id', '?')
        tst = t.get('task_status', 'null')
        rst = t.get('revision_status', 'null')
        dlv = 'sí' if t.get('delivered_at') else 'no'
        print(f'    • ID {tid}: task_status={tst}, revision_status={rst}, delivered_at={dlv}')
    print()
    print('  Impacto: Estos proyectos no se contabilizan ni como entregados')
    print('  ni como aprobados. Si se resolvieran, % entrega y % aprobación')
    print('  podrían aumentar.')
    print()

print(f'  📊 Entregas confirmadas por fecha: {confirmadas}')
print(f'  📊 Entregas inferidas por estado:  {inferidas}')
print(f'  📊 % Entrega:    {pct_entrega:.1f}%  ({entregados} entregados / {total} total)')
print(f'  📊 % Aprobación: {pct_aprobacion:.1f}%  ({ap} aprobados / {total} total)')
print()

if not PAG_COMPLETA:
    print('Nota: Resultados parciales — los porcentajes son provisionales y')
    print('reflejan solo los proyectos efectivamente recuperados.')
else:
    print('Nota: estas métricas corresponden a los proyectos devueltos por la')
    print('API y pueden no reflejar la totalidad del curso.')

if es_provisional:
    sys.exit(2)
else:
    sys.exit(0)
PYEOF
pyth_exit=$?

exit $pyth_exit
```
