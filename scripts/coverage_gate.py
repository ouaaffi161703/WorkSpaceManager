#!/usr/bin/env python3
"""Lee los informes Cobertura (coverage.cobertura.xml) generados por coverlet,
muestra la cobertura de líneas y falla si está por debajo del umbral.

Uso: python3 scripts/coverage_gate.py <directorio-resultados> <umbral-%>
"""
import glob
import sys
import xml.etree.ElementTree as ET


def main():
    folder, threshold = sys.argv[1], float(sys.argv[2])
    reports = glob.glob(f"{folder}/**/coverage.cobertura.xml", recursive=True)
    if not reports:
        print(f"No hay informes de cobertura en {folder}; se omite el umbral.")
        return 0
    covered = valid = 0
    for report in reports:
        root = ET.parse(report).getroot()
        covered += int(root.get("lines-covered", 0))
        valid += int(root.get("lines-valid", 0))
    pct = 100.0 * covered / valid if valid else 0.0
    status = "✅" if pct >= threshold else "❌"
    print(f"### Cobertura de líneas {status}\n")
    print(f"| Líneas cubiertas | Líneas totales | Cobertura | Umbral |\n|---:|---:|---:|---:|")
    print(f"| {covered} | {valid} | **{pct:.1f} %** | {threshold:.0f} % |")
    return 0 if pct >= threshold else 1


if __name__ == "__main__":
    sys.exit(main())
