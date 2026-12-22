# LOCAL FIXES — Correcciones aplicadas a skills locales

> **Propósito:** Reporte de correcciones implementadas tras la auditoría estática final (AUDIT_FINAL.md).
> **Fecha:** 2026-12-22
> **Alcance:** 5 archivos `skills/*/SKILL.md` modificados (4geeks-auth excluido).
> **Método:** Edición directa del código fuente. Sin ejecución de scripts Bash reales, sin consultas a APIs, sin credenciales reales.

---

## 1. Archivos modificados

| # | Skill | Archivo | Hallazgo corregido |
|---|---|---|---|
| 1 | 4geeks-cohorts | `skills/4geeks-cohorts/SKILL.md` | COH-1: endpoint no usado en YAML |
| 2 | 4geeks-grades | `skills/4geeks-grades/SKILL.md` | N1: inyección shell, validación COHORT_ID, ciclos no consecutivos |
| 3 | 4geeks-pending | `skills/4geeks-pending/SKILL.md` | N1: inyección shell, validación COHORT_ID, ciclos no consecutivos |
| 4 | 4geeks-progress | `skills/4geeks-progress/SKILL.md` | N1: inyección shell, validación COHORT_ID, ciclos no consecutivos |
| 5 | 4geeks-projects | `skills/4geeks-projects/SKILL.md` | N1: inyección shell, validación COHORT_ID, ciclos no consecutivos; N2: TMPDIR |

---

## 2. Detalle de cambios por hallazgo

### COH-1 — Endpoint no utilizado en YAML
**Archivo:** `skills/4geeks-cohorts/SKILL.md` L3
**Cambio:** La descripción YAML pasó de:
```
"Consulta mis cohortes académicas en 4Geeks desde GET /v1/admissions/user/me y /v1/admissions/academy/cohort/me."
```
a:
```
"Consulta mis cohortes académicas en 4Geeks desde GET /v1/admissions/user/me."
```
El endpoint `/v1/admissions/academy/cohort/me` nunca se usaba en la implementación.

---

### N1 — validate_url: inyección shell corregida (4 skills)
**Archivos:** grades L75–91, pending L82–98, progress L96–112, projects L74–90

**Antes:** La URL se insertaba directamente en código Python mediante `url='$url'` dentro de un string shell con comillas dobles. Si `$COHORT_ID` contenía una comilla simple (`'`), la cadena Python se rompía.

```bash
# ANTES (vulnerable)
validate_url() {
  local url="$1" prefix="$2"
  URL_VAL="$url" python3 -c "
import os, sys; from urllib.parse import urlparse
url = os.environ['URL_VAL']
...
if p.hostname!='$ALLOWED_HOST': ...  # expansión shell
if not p.path.startswith('$prefix'):  # expansión shell
"
```

**Después:** URL y prefix vía `sys.argv`. `ALLOWED_HOST` hardcodeado en Python. Sin expansión shell dentro del código Python.

```bash
# DESPUÉS (sin inyección)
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
```

Validaciones conservadas: HTTPS, hostname exacto, puerto 443, sin credenciales, rutas autorizadas.

---

### N1 — COHORT_ID validado como entero positivo (4 skills)
**Archivos:** grades L56, pending L66, progress L80, projects L55

```bash
case "$COHORT_ID" in ''|0|*[!0-9]*) echo "ERROR: COHORT_ID debe ser un número entero positivo."; exit 1 ;; esac
```

Rechaza: vacío, cero, negativos, alfanumérico, no dígitos.

---

### N1 — Ciclos: detección no consecutiva (4 skills)
**Archivos:** grades L99–100 + L156–162, pending L102–103 + L144–147, progress L117–118 + L159–162, projects L96–97 + L150–155

**Antes:** Solo comparaba `$current_next` contra `$prev_next_url` (última URL vista). No detectaba A→B→C→A.

**Después:** Archivo `$TMPDIR/seen_urls.txt` con `grep -sxF` (coincidencia exacta, cadena fija). Cada `current_next` se verifica contra todas las URLs registradas.

```bash
# Inicialización (antes del while)
: > "$TMPDIR/seen_urls.txt"
chmod 600 "$TMPDIR/seen_urls.txt"

# Dentro del while
if [ -n "$current_next" ] && grep -sxF "$current_next" "$TMPDIR/seen_urls.txt" >/dev/null 2>&1; then
    echo "ERROR: Ciclo de paginación detectado."
    paginacion_completa=0; break
fi
[ -n "$current_next" ] && echo "$current_next" >> "$TMPDIR/seen_urls.txt"
```

---

### N2 — TMPDIR validado en Python (projects)
**Archivo:** `skills/4geeks-projects/SKILL.md` L195–204

**Antes:** Sin verificación de TMPDIR en Python. Expansión shell directa `'$TMPDIR/all_tasks.json'`.

**Después:** Exporta TMPDIR, lee vía `os.environ.get()`, verifica con `os.path.isdir()`, usa `os.path.join()`.

```python
export TMPDIR="$TMPDIR"
python3 -c "
...
TMPDIR = os.environ.get('TMPDIR')
if not TMPDIR or not os.path.isdir(TMPDIR):
    print('ERROR: TMPDIR no definido o inválido.')
    sys.exit(1)
with open(os.path.join(TMPDIR, 'all_tasks.json')) as f:
    tasks = json.load(f)
"
```
---

## 3. Pruebas ejecutadas

### 3.1 Pruebas sintéticas (27 tests) — `tests/test_validate.py`

Suite unittest que reimplementa en Python puro la lógica de validación extraída de los skills. **No ejecuta Bash, no consulta APIs.**

| Categoría | Tests | Casos |
|---|---|---|
| **TestValidateURL** (10) | `test_valid_url`, `test_http_rejected`, `test_wrong_host`, `test_ip_rejected`, `test_non_443_port`, `test_credentials_in_url`, `test_wrong_path`, `test_malformed_url`, **`test_single_quote_in_url`**, `test_empty_url` | URL válida, HTTP, host incorrecto, IP, puerto no 443, credenciales embebidas, ruta incorrecta, URL malformada, **comilla simple en query string**, URL vacía |
| **TestCohortID** (7) | `test_valid_default`, `test_valid_other`, `test_empty`, `test_zero`, `test_negative`, `test_alpha`, `test_alphanumeric` | 1809, 12345, vacío, cero, negativo, alfabético, alfanumérico |
| **TestCycleDetection** (6) | `test_no_cycle_first_url`, `test_no_cycle_distinct`, **`test_cycle_non_consecutive`**, `test_cycle_consecutive`, `test_empty_url_never_cycle`, `test_cycle_with_query_string` | Primera URL, URLs distintas, **A→B→C→A**, A→A, URL vacía nunca ciclo, URL con query string |
| **TestTMPDIR** (4) | `test_tmpdir_valid`, `test_tmpdir_empty`, `test_tmpdir_nonexistent`, `test_tmpdir_is_file_not_dir` | Directorio válido, vacío, inexistente, archivo regular |

**Resultado: 27/27 OK**

### 3.2 Comprobaciones estáticas (17 checks) — `tests/check_syntax.py`

Script que inspecciona el código fuente de cada skill sin ejecutarlo. Verifica presencia/ausencia de patrones.

| # | Skill | Check | Resultado |
|---|---|---|---|
| 1 | 4geeks-grades | validate_url usa `sys.argv` y `ALLOWED_HOST` en Python | OK |
| 2 | 4geeks-grades | Validación COHORT_ID presente | OK |
| 3 | 4geeks-grades | Ciclos usa `seen_urls.txt` | OK |
| 4 | 4geeks-pending | validate_url usa `sys.argv` y `ALLOWED_HOST` en Python | OK |
| 5 | 4geeks-pending | Validación COHORT_ID presente | OK |
| 6 | 4geeks-pending | Ciclos usa `seen_urls.txt` | OK |
| 7 | 4geeks-progress | validate_url usa `sys.argv` y `ALLOWED_HOST` en Python | OK |
| 8 | 4geeks-progress | Validación COHORT_ID presente | OK |
| 9 | 4geeks-progress | Ciclos usa `seen_urls.txt` | OK |
| 10 | 4geeks-projects | validate_url usa `sys.argv` y `ALLOWED_HOST` en Python | OK |
| 11 | 4geeks-projects | Validación COHORT_ID presente | OK |
| 12 | 4geeks-projects | Ciclos usa `seen_urls.txt` | OK |
| 13 | 4geeks-projects | Validación TMPDIR en Python presente | OK |
| 14 | 4geeks-cohorts | Endpoint no utilizado eliminado del YAML | OK |
| 15 | validate_url (grades/pending/projects) | Sintaxis Python compilable | OK |
| 16 | validate_url (progress) | Sintaxis Python compilable | OK |
| 17 | Todos | Ausencia de `os.environ['URL_VAL']` y `url='$url'` | OK |

**Resultado: 17/17 OK**

---

## 4. Limitaciones pendientes

1. **Sin ejecución Bash real:** El entorno Windows carece de un shell Bash funcional para los scripts de los skills. La lógica `case` de COHORT_ID y `grep -sxF` de ciclos se verificó sintácticamente pero no se ejecutó en Bash. La validación se realizó mediante reimplementación Python equivalente.
2. **Sin conexión a API:** No se probó contra endpoints reales. Solo lógica de validación y control de flujo.
3. **7 hallazgos no verificables:** Provenientes de AUDIT_REPORT.md (secciones truncadas). No fue posible contrastarlos por falta de detalle original.
4. **Archivos no modificados:** `AUDIT_REPORT.md`, `AUDIT_FINAL.md`, `skills/4geeks-auth/SKILL.md`, archivos tar.gz, y evidencias se conservan sin cambios.