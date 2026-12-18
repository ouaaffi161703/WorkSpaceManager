#!/usr/bin/env bash
# Calcula el code churn (líneas añadidas + borradas) de una ruta del repositorio.
# Los ficheros movidos o renombrados (por ejemplo, en la reorganización del monorepo)
# no cuentan como código nuevo: git los detecta como renombrados (-M).
#
# Uso: scripts/code_churn.sh <ruta> [rango-git]
#   scripts/code_churn.sh services/booking                     # últimos 30 días
#   scripts/code_churn.sh services/booking origin/main..HEAD   # solo los commits de una PR
# Variables: CHURN_SINCE (por defecto "30 days ago"), CHURN_TOP (por defecto 15)
# Salida: tabla Markdown por la salida estándar y CSV en churn-<ruta>.csv
set -euo pipefail

path="${1:?indica la ruta, por ejemplo services/booking}"
range="${2:-}"
since="${CHURN_SINCE:-30 days ago}"

args=(log -M --numstat --format=@%H)
if [[ -n "$range" ]]; then args+=("$range"); scope="commits $range"; else args+=(--since="$since"); scope="desde '$since'"; fi

# shellcheck disable=SC2016  # el código Python va entre comillas simples a propósito
# Sin filtrar por ruta en git log para que git pueda emparejar los renombrados
git "${args[@]}" | python3 -c '
import re, subprocess, sys
path, scope, top = sys.argv[1], sys.argv[2], int(sys.argv[3])
stats, touched, current = {}, set(), None
def new_name(f):
    # "a/{old => new}/b" o "old => new" -> nombre nuevo
    f = re.sub(r"\{[^{}]* => ([^{}]*)\}", r"\1", f)
    return f.split(" => ")[-1].replace("//", "/")
for line in sys.stdin:
    line = line.rstrip("\n")
    if line.startswith("@"):
        current = line[1:]; continue
    parts = line.split("\t")
    if len(parts) != 3 or parts[0] == "-":
        continue
    add, dele, name = int(parts[0]), int(parts[1]), new_name(parts[2])
    if not name.startswith(path.rstrip("/")):
        continue
    touched.add(current)
    if add + dele == 0:
        continue  # renombrado sin cambios de contenido
    s = stats.setdefault(name, [0, 0, 0]); s[0] += add; s[1] += dele; s[2] += 1
rows = sorted(stats.items(), key=lambda kv: -(kv[1][0] + kv[1][1]))
tadd = sum(v[0] for v in stats.values()); tdel = sum(v[1] for v in stats.values())
csv = "churn-" + path.strip("/").replace("/", "-") + ".csv"
with open(csv, "w") as fh:
    fh.write("file,added,deleted,churn,commits\n")
    for f, (a, d, c) in rows:
        fh.write(f"{f},{a},{d},{a+d},{c}\n")
print(f"### Code churn de `{path}` ({scope})\n")
print("| Métrica | Valor |\n|---|---|")
print(f"| Commits | {len(touched)} |\n| Ficheros modificados | {len(rows)} |\n| Líneas añadidas | {tadd} |\n| Líneas borradas | {tdel} |\n| **Churn total** | **{tadd + tdel}** |\n")
if rows:
    print("| Fichero | + | − | Churn | Commits |\n|---|---:|---:|---:|---:|")
    for f, (a, d, c) in rows[:top]:
        print(f"| `{f}` | {a} | {d} | {a+d} | {c} |")
files = subprocess.run(["git", "ls-files", "--", path], capture_output=True, text=True).stdout.split()
loc = 0
for f in files:
    if f.endswith((".cs", ".ts", ".tsx")):
        try:
            loc += sum(1 for _ in open(f, encoding="utf-8", errors="ignore"))
        except OSError:
            pass
if loc:
    print(f"\nChurn relativo: {tadd + tdel} / {loc} líneas de código = **{100 * (tadd + tdel) / loc:.1f} %**")
' "$path" "$scope" "${CHURN_TOP:-15}"
