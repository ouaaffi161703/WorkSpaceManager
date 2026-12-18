#!/usr/bin/env bash
# Prueba de integración del pipeline: añade una dependencia NuGet al servicio booking
# en una rama, la sube y abre una PR para ver el pipeline completo en GitHub Actions.
#
# Uso: scripts/demo-add-dependency.sh [paquete] [version]
set -euo pipefail
pkg="${1:-Serilog.AspNetCore}"
ver="${2:-8.0.2}"
csproj=services/booking/src/BookingService.csproj
branch="feat/booking-${pkg,,}"
branch="${branch//./-}"

git switch main && git pull --ff-only
git switch -c "$branch"

if command -v dotnet >/dev/null; then
  dotnet add "$csproj" package "$pkg" --version "$ver"
else
  python3 - "$csproj" "$pkg" "$ver" <<'PY'
import sys, re
path, pkg, ver = sys.argv[1:]
text = open(path, encoding="utf-8").read()
line = f'    <PackageReference Include="{pkg}" Version="{ver}" />\n'
text = text.replace('<PackageReference Include="Swashbuckle.AspNetCore"', line.strip() + '\n    <PackageReference Include="Swashbuckle.AspNetCore"', 1)
open(path, "w", encoding="utf-8").write(text)
PY
fi
git --no-pager diff
git commit -am "deps(booking): añadir ${pkg} ${ver}"
git push -u origin "$branch"
gh pr create --fill --base main --head "$branch" \
  --title "deps(booking): añadir ${pkg} ${ver}" \
  --body "Prueba de integración del pipeline: se añade la dependencia ${pkg} ${ver} al servicio booking. Debe ejecutarse solo la CI de booking y el SBOM debe mostrar los componentes nuevos."
gh pr checks --watch || true
