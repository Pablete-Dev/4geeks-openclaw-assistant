# Mi Asistente 4Geeks — OpenClaw Skills

Asistente personal para OpenClaw que consulta el progreso académico en 4Geeks Academy mediante seis skills especializadas.

## Estructura

```
skills/
  4geeks-auth/      SKILL.md   — Validación de autenticación
  4geeks-projects/  SKILL.md   — Proyectos asignados
  4geeks-pending/   SKILL.md   — Proyectos pendientes
  4geeks-progress/  SKILL.md   — Resumen de progreso
  4geeks-cohorts/   SKILL.md   — Cohortes académicas
  4geeks-grades/    SKILL.md   — Calificaciones y feedback
tests/
  test_validate.py             — Pruebas sintéticas (27)
  check_syntax.py              — Comprobaciones estáticas (17)
```

## Capacidades

| Skill | Endpoint | Función |
|---|---|---|
| 4geeks-auth | `GET /v1/admissions/user/me` | Validar token y autenticación |
| 4geeks-projects | `GET /v1/assignment/user/me/task` | Listar proyectos con estado |
| 4geeks-pending | `GET /v1/assignment/user/me/task` | Clasificar pendientes localmente |
| 4geeks-progress | `GET /v1/assignment/user/me/task` | Métricas de entrega y aprobación |
| 4geeks-cohorts | `GET /v1/admissions/user/me` | Identificar cohortes activas |
| 4geeks-grades | `GET /v1/assignment/task/{id}` | Calificaciones y feedback |

## Requisitos

- OpenClaw 2026.7.1 o superior
- curl, python3
- Token de API de 4Geeks Academy

## Configuración segura

El token se almacena en `~/.openclaw/.env` con permisos `600` y se referencia mediante `env.vars.TOKEN_4GEEKS` en `openclaw.json`:

```bash
# Crear archivo de entorno con permisos restrictivos
echo 'TOKEN_4GEEKS=tu_token_aqui' > ~/.openclaw/.env
chmod 600 ~/.openclaw/.env
```

Ejemplo de `openclaw.json`:
```json
{
  "env.vars": {
    "TOKEN_4GEEKS": ""
  }
}
```

Ninguna skill imprime, registra ni expone el valor del token.

## Instalación

1. Clonar el repositorio en el workspace de OpenClaw.
2. Configurar `TOKEN_4GEEKS` en `~/.openclaw/.env` con permisos `600`.
3. Referenciar la variable mediante `env.vars.TOKEN_4GEEKS` en `openclaw.json`.
4. Verificar con la skill `4geeks-auth`.
5. Consultar `SKILL_LOG.md` para detalles de desarrollo y pruebas.

## Nota

Las correcciones locales (validate_url con `sys.argv`, validación COHORT_ID, ciclos con `seen_urls.txt`, TMPDIR validado) no han sido desplegadas al VPS de producción. La versión instalada en OpenClaw corresponde a la exportación del 22 de diciembre de 2026 sin estas correcciones.

## Documentación

- [`SKILL_LOG.md`](SKILL_LOG.md) — Bitácora completa de desarrollo, prompts, pruebas e incidencias.
- [`AUDIT_FINAL.md`](AUDIT_FINAL.md) — Auditoría estática de la exportación del VPS.
- [`LOCAL_FIXES.md`](LOCAL_FIXES.md) — Correcciones aplicadas localmente.
- [`STUDENT_API_CALLS_REFERENCE.es.md`](STUDENT_API_CALLS_REFERENCE.es.md) — Referencia oficial de endpoints 4Geeks.