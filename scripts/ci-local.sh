#!/usr/bin/env bash
# Ejecuta en el contenedor las mismas etapas que el pipeline de GitHub Actions
# para los servicios que han cambiado respecto a main (o para el que se indique).
#
# Uso: scripts/ci-local.sh [servicio]      p. ej. scripts/ci-local.sh booking
set -uo pipefail
export PATH="$PWD/.tools:$HOME/.dotnet:$HOME/.local/bin:$PATH"
RESULTS=()
OUT=ci-local-out
mkdir -p "$OUT"

stage() { printf '\n\033[1;36m━━━ %s ━━━\033[0m\n' "$*"; }
record() { RESULTS+=("$1|$2"); }
have() { command -v "$1" >/dev/null 2>&1; }

echo "Usuario: $(whoami)@$(hostname)   Fecha: $(date '+%Y-%m-%d %H:%M:%S')   Commit: $(git rev-parse --short HEAD)"

stage "0. Detección de cambios"
if [[ $# -gt 0 ]]; then
  services=("$@")
else
  base=$(git merge-base origin/main HEAD 2>/dev/null || git rev-list --max-parents=0 HEAD)
  mapfile -t services < <(git diff --name-only "$base" HEAD | awk -F/ '$1=="services"{print $2} $1=="shared"{print "ALL"}' | sort -u)
  if printf '%s\n' "${services[@]}" | grep -qx ALL; then
    mapfile -t services < <(ls services)
  fi
  git diff --stat "$base" HEAD | tail -n 15
fi
echo "Servicios a validar: ${services[*]:-ninguno}"

stage "1. Revisión de secretos (gitleaks)"
if have gitleaks; then
  baseline=(); [[ -f .gitleaks-baseline.json ]] && baseline=(--baseline-path .gitleaks-baseline.json)
  if gitleaks git . --config .gitleaks.toml "${baseline[@]}" --redact --no-banner -v; then record secretos OK; else record secretos FALLO; fi
else record secretos "OMITIDO (sin gitleaks)"; fi

for svc in "${services[@]}"; do
  dir="services/$svc"
  [[ -d "$dir" ]] || continue

  stage "2. [$svc] Compilación"
  if have dotnet; then
    if dotnet build "$dir/src" -c Release 2>&1 | tee "$OUT/build-$svc.log" | tail -n 5; then record "$svc build" OK; else record "$svc build" FALLO; fi
  else record "$svc build" "OMITIDO (sin dotnet)"; fi

  for kind in UnitTests IntegrationTests; do
    stage "3. [$svc] Pruebas ($kind)"
    shopt -s nullglob; projects=("$dir"/tests/*"$kind"*/*.csproj); shopt -u nullglob
    if [[ ${#projects[@]} -eq 0 ]]; then record "$svc $kind" "SIN PRUEBAS"; continue; fi
    if have dotnet; then
      if dotnet test "${projects[0]}" -c Release --collect:"XPlat Code Coverage" --results-directory "$OUT/tests-$svc" --logger "console;verbosity=normal"; then
        record "$svc $kind" OK; else record "$svc $kind" FALLO; fi
    else record "$svc $kind" "OMITIDO (sin dotnet)"; fi
  done
  if [[ -d "$OUT/tests-$svc" ]]; then python3 scripts/coverage_gate.py "$OUT/tests-$svc" 10 || true; fi

  stage "4. [$svc] SAST (Semgrep)"
  sast_cmd=()
  if have semgrep; then sast_cmd=(semgrep)
  elif have docker && docker info >/dev/null 2>&1; then sast_cmd=(docker run --rm -v "$PWD:/src" -w /src semgrep/semgrep semgrep)
  fi
  if [[ ${#sast_cmd[@]} -gt 0 ]]; then
    if "${sast_cmd[@]}" scan --config p/csharp --config p/owasp-top-ten --metrics off --error "$dir"; then
      record "$svc SAST" "OK (sin hallazgos)"; else record "$svc SAST" "HALLAZGOS (revisar)"; fi
  else record "$svc SAST" "OMITIDO (sin semgrep ni docker)"; fi

  stage "5. [$svc] Clean code (dotnet format)"
  if have dotnet; then
    if dotnet format "$dir/src" --verify-no-changes --verbosity normal; then record "$svc clean-code" OK; else record "$svc clean-code" "AVISOS"; fi
  else record "$svc clean-code" "OMITIDO (sin dotnet)"; fi

  stage "6. [$svc] Code churn (últimos 30 días)"
  bash scripts/code_churn.sh "$dir" | tee "$OUT/churn-$svc.md"; mv -f churn-*.csv "$OUT/" 2>/dev/null
  record "$svc churn" OK

  stage "7. [$svc] SBOM (syft, CycloneDX)"
  sbom="$OUT/sbom-$svc.cdx.json"
  if have syft && have dotnet && dotnet publish "$dir/src" -c Release -o "$OUT/publish-$svc" >/dev/null 2>&1; then
    SYFT_CHECK_FOR_APP_UPDATE=false syft scan "dir:$OUT/publish-$svc" -o "cyclonedx-json=$sbom" -o table | head -n 30
    kind="syft, directas + transitivas"
  else
    python3 scripts/sbom_from_csproj.py "$dir/src" > "$sbom"
    python3 -c "import json;[print(f\"  {c['name']:60} {c['version']}\") for c in json.load(open('$sbom'))['components']]"
    kind="csproj, solo directas"
  fi
  record "$svc SBOM" "OK ($(python3 -c "import json;print(len(json.load(open('$sbom')).get('components',[])))") componentes, $kind)"
done

stage "Resumen"
printf '%-32s %s\n' "ETAPA" "RESULTADO"
for r in "${RESULTS[@]}"; do printf '%-32s %s\n' "${r%%|*}" "${r#*|}"; done
echo "Informes en $OUT/"
