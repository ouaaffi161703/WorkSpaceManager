#!/usr/bin/env python3
"""Compara dos SBOM CycloneDX (JSON) y muestra las dependencias añadidas,
eliminadas o actualizadas. Se usa en el pipeline para detectar cambios de
dependencias entre la rama base y la PR.

Uso: python3 scripts/sbom_diff.py sbom-base.cdx.json sbom-pr.cdx.json [--fail-on-added]
"""
import json
import sys


def components(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    result = {}
    for comp in data.get("components", []):
        if comp.get("type") not in (None, "library", "framework"):
            continue
        name = comp.get("name")
        if comp.get("group"):
            name = f'{comp["group"]}/{name}'
        result[name] = comp.get("version", "?")
    return result


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    base, head = components(argv[1]), components(argv[2])
    added = sorted(set(head) - set(base))
    removed = sorted(set(base) - set(head))
    changed = sorted(n for n in set(base) & set(head) if base[n] != head[n])

    print("### Cambios de dependencias (SBOM)\n")
    print(f"Componentes en la base: **{len(base)}** · en la PR: **{len(head)}**\n")
    if not (added or removed or changed):
        print("Sin cambios de dependencias.")
    else:
        print("| Cambio | Componente | Versión |\n|---|---|---|")
        for n in added:
            print(f"| ➕ añadida | `{n}` | {head[n]} |")
        for n in removed:
            print(f"| ➖ eliminada | `{n}` | {base[n]} |")
        for n in changed:
            print(f"| 🔄 actualizada | `{n}` | {base[n]} → {head[n]} |")
    if "--fail-on-added" in argv and added:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
