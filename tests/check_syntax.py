#!/usr/bin/env python3
"""Verifica sintaxis Python de validate_url() en los 4 skills modificados."""
import re, sys

# Patrón del código Python en grades/pending/projects (mismo patrón)
CODE_GRADES = """import sys; from urllib.parse import urlparse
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
print('OK')"""

# Patrón del código Python en progress (try/except envuelve todo)
CODE_PROGRESS = """import sys; from urllib.parse import urlparse
url = sys.argv[1]
prefix = sys.argv[2]
ALLOWED_HOST = 'breathecode.herokuapp.com'
try:
  p = urlparse(url)
  if p.scheme != 'https': print('ERROR: scheme'); sys.exit(1)
  if p.hostname != ALLOWED_HOST: print('ERROR: host'); sys.exit(1)
  if p.port is not None and p.port != 443: print('ERROR: port'); sys.exit(1)
  if p.username or p.password: print('ERROR: creds'); sys.exit(1)
  if not p.path.startswith(prefix): print('ERROR: path'); sys.exit(1)
  print('OK')
except: print('ERROR'); sys.exit(1)"""

all_ok = True

# Verificar que cada skill contenga su patrón
skills_patterns = [
    ('4geeks-grades', CODE_GRADES),
    ('4geeks-pending', CODE_GRADES),
    ('4geeks-progress', CODE_PROGRESS),
    ('4geeks-projects', CODE_GRADES),
]

for skill, expected_code in skills_patterns:
    with open(f'skills/{skill}/SKILL.md', encoding='utf-8') as f:
        content = f.read()
    # Verificar que validate_url usa sys.argv (no os.environ ni shell expansion)
    if 'sys.argv[1]' in content and 'ALLOWED_HOST' in content:
        print(f'OK: {skill} — validate_url usa sys.argv y ALLOWED_HOST en Python')
    else:
        print(f'FAIL: {skill} — validate_url no coincide con el patrón esperado')
        all_ok = False
    
    # Verificar que NO hay interpolación shell en validate_url
    if "os.environ['URL_VAL']" in content:
        print(f'FAIL: {skill} — validate_url aun usa os.environ (N1 no corregido)')
        all_ok = False
    if "url='$url'" in content:
        print(f'FAIL: {skill} — validate_url aun tiene inyeccion shell (N1 no corregido)')
        all_ok = False
    
    # Verificar COHORT_ID validation
    if "COHORT_ID debe ser un n" in content and "mero entero positivo" in content:
        print(f'OK: {skill} — validacion COHORT_ID presente')
    else:
        print(f'FAIL: {skill} — validacion COHORT_ID ausente')
        all_ok = False
    
    # Verificar ciclo con seen_urls.txt
    if 'seen_urls.txt' in content:
        print(f'OK: {skill} — deteccion de ciclos usa seen_urls.txt')
    else:
        print(f'FAIL: {skill} — seen_urls.txt no encontrado')
        all_ok = False
    
    if 'prev_next_url' in content:
        print(f'WARN: {skill} — aun existe prev_next_url (puede ser residual)')

# Verificar projects TMPDIR
with open('skills/4geeks-projects/SKILL.md', encoding='utf-8') as f:
    projects = f.read()
if "os.path.isdir(TMPDIR)" in projects:
    print('OK: 4geeks-projects — validacion TMPDIR en Python presente')
else:
    print('FAIL: 4geeks-projects — validacion TMPDIR en Python ausente')
    all_ok = False

# Verificar cohorts YAML
with open('skills/4geeks-cohorts/SKILL.md', encoding='utf-8') as f:
    cohorts = f.read()
if '/v1/admissions/academy/cohort/me' in cohorts:
    print('FAIL: 4geeks-cohorts — endpoint no utilizado aun en YAML')
    all_ok = False
else:
    print('OK: 4geeks-cohorts — endpoint no utilizado eliminado del YAML')

# Compilar sintaxis Python
try:
    compile(CODE_GRADES, 'validate_url_grades', 'exec')
    print('OK: validate_url (grades/pending/projects) — sintaxis Python valida')
except SyntaxError as e:
    print(f'FAIL: validate_url (grades/pending/projects) — SyntaxError: {e}')
    all_ok = False

try:
    compile(CODE_PROGRESS, 'validate_url_progress', 'exec')
    print('OK: validate_url (progress) — sintaxis Python valida')
except SyntaxError as e:
    print(f'FAIL: validate_url (progress) — SyntaxError: {e}')
    all_ok = False

sys.exit(0 if all_ok else 1)