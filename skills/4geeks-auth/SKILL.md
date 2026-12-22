---
name: "4geeks-auth"
description: "Valida autenticación con API 4Geeks: GET /v1/admissions/user/me con token de entorno."
allowed-tools:
  - exec
user-invocable: true
---

# 4Geeks Auth

Valida que el token `TOKEN_4GEEKS` esté configurado y autentique correctamente contra la API de 4Geeks.

## Requisitos

- `TOKEN_4GEEKS` definido en el entorno del Gateway (configurado vía `openclaw config set TOKEN_4GEEKS="..." --secret`).
- `curl` y `python3` disponibles.

## Uso

Invocar como cualquier skill: el agente ejecuta la validación y reporta el resultado.

## Comportamiento

1. Verifica que `TOKEN_4GEEKS` no esté vacío.
2. Hace `GET https://breathecode.herokuapp.com/v1/admissions/user/me` con header `Authorization: Token $TOKEN_4GEEKS`, timeouts de conexión 10s y total 30s.
3. No sigue redirecciones (sin `-L`) para evitar enviar credenciales a otros dominios.
4. Captura código de salida de curl y HTTP 000 como error de conexión.
5. HTTP 200: extrae y muestra `id` y nombre completo concatenando `first_name` + `last_name`, manejando valores ausentes.
6. HTTP 3xx: informa redirección detectada y bloqueada.
7. HTTP 401/403: informa error de autenticación.
8. Otros códigos HTTP: informa respuesta inesperada.
9. Nunca imprime ni registra el valor del token ni el header completo.

## Implementación

```bash
# Script interno (no invocar directamente)
if [ -z "$TOKEN_4GEEKS" ]; then
  echo "ERROR: TOKEN_4GEEKS no está definido."
  exit 1
fi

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
    result=$(echo "$body" | python3 -c "
import sys, json
d = json.load(sys.stdin)
first = d.get('first_name') or ''
last = d.get('last_name') or ''
name = (first + ' ' + last).strip() or '(sin nombre)'
print(d.get('id', '?'), name, sep=' | ')
" 2>/dev/null)
    if [ -n "$result" ]; then
      echo "Autenticado — ID: $result"
    else
      echo "ERROR: No se pudo parsear la respuesta JSON."
    fi
    ;;
  301|302|307|308)
    echo "ERROR: Redirección detectada (HTTP $http_code). No se sigue por seguridad de credenciales."
    ;;
  401|403)
    echo "ERROR: Autenticación fallida (HTTP $http_code). Revisa TOKEN_4GEEKS."
    ;;
  *)
    echo "ERROR: Respuesta inesperada HTTP $http_code."
    ;;
esac
```
