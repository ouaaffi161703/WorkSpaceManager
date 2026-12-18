#!/usr/bin/env bash
# Configura el repositorio de GitHub para la POC (requiere gh autenticado: gh auth login).
#  - etiquetas de ticketing (incident, severity, service:*, hotfix, dora-report)
#  - permisos de GitHub Actions para crear PR (release-please) y escribir
#  - CODEOWNERS con tu usuario
set -euo pipefail
repo="${1:?indica tu repositorio: scripts/setup-github.sh TU_USUARIO/WorkSpaceManager}"
# Muy importante en un fork: que gh trabaje contra TU repositorio y no contra el original
gh repo set-default "$repo"
user="$(gh api user --jq .login)"
echo "Repositorio: $repo   Usuario: $user"

label() { gh label create "$1" -R "$repo" --color "$2" --description "$3" --force >/dev/null && echo "  etiqueta $1"; }
label incident        B60205 "Incidente en producción (CFR / MTTR)"
label severity:critical D93F0B "Severidad crítica"
label auto-detected   FBCA04 "Abierto automáticamente por el monitor"
label hotfix          E99695 "Corrección urgente de producción (cuenta para el CFR)"
label dora-report     0E8A16 "Informe periódico de métricas DORA"
for s in api-gateway booking space-management identity audit; do label "service:$s" 1D76DB "Servicio $s"; done

gh api -X PUT "repos/$repo/actions/permissions/workflow" \
  -f default_workflow_permissions=write -F can_approve_pull_request_reviews=true
echo "  GitHub Actions puede crear PR (release-please)"

sed -i "s/@equipo-[a-z]*/@$user/g" .github/CODEOWNERS
echo "  CODEOWNERS -> @$user (haz commit de este cambio)"
