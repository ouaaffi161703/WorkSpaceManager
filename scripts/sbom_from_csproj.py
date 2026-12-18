#!/usr/bin/env python3
"""SBOM CycloneDX mínimo a partir de los PackageReference de los .csproj
(dependencias directas). Se usa cuando no hay SDK de .NET para publicar el
servicio y que syft analice el resultado (que además incluye las transitivas).

Uso: python3 scripts/sbom_from_csproj.py services/booking/src > sbom.cdx.json
"""
import datetime
import json
import pathlib
import sys
import uuid
import xml.etree.ElementTree as ET


def main():
    root = pathlib.Path(sys.argv[1])
    projects = sorted(root.rglob("*.csproj"))
    seen, components = set(), []
    queue = list(projects)
    while queue:
        proj = queue.pop(0).resolve()
        if proj in seen:
            continue
        seen.add(proj)
        tree = ET.parse(proj)
        for ref in tree.iter("PackageReference"):
            name, ver = ref.get("Include"), ref.get("Version", "?")
            purl = f"pkg:nuget/{name}@{ver}"
            if name and purl not in {c["purl"] for c in components}:
                components.append({"type": "library", "name": name, "version": ver, "purl": purl,
                                   "properties": [{"name": "origen", "value": proj.name}]})
        for ref in tree.iter("ProjectReference"):
            inc = ref.get("Include", "").replace("\\", "/")
            queue.append(proj.parent / inc)
    bom = {"bomFormat": "CycloneDX", "specVersion": "1.5", "serialNumber": f"urn:uuid:{uuid.uuid4()}",
           "version": 1, "metadata": {"timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                      "component": {"type": "application", "name": root.parent.name},
                                      "tools": [{"name": "sbom_from_csproj.py"}]},
           "components": components}
    json.dump(bom, sys.stdout, indent=2)


if __name__ == "__main__":
    main()
