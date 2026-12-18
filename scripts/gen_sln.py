#!/usr/bin/env python3
"""Genera WorkSpaceManager.sln con todos los .csproj del monorepo (sin necesitar
el SDK de .NET). Uso: python3 scripts/gen_sln.py"""
import pathlib
import uuid

SDK_GUID = "{9A19103F-16F7-4668-BE54-9A1E7A4F7556}"
root = pathlib.Path(__file__).resolve().parent.parent
projects = sorted(p for p in root.glob("**/*.csproj") if "node_modules" not in p.parts)

lines = ["", "Microsoft Visual Studio Solution File, Format Version 12.00",
         "# Visual Studio Version 17", "VisualStudioVersion = 17.0.31903.59",
         "MinimumVisualStudioVersion = 10.0.40219.1"]
ids = []
for proj in projects:
    pid = "{" + str(uuid.uuid5(uuid.NAMESPACE_URL, str(proj.relative_to(root)))).upper() + "}"
    ids.append(pid)
    rel = str(proj.relative_to(root)).replace("/", "\\")
    lines += [f'Project("{SDK_GUID}") = "{proj.stem}", "{rel}", "{pid}"', "EndProject"]
lines += ["Global", "\tGlobalSection(SolutionConfigurationPlatforms) = preSolution",
          "\t\tDebug|Any CPU = Debug|Any CPU", "\t\tRelease|Any CPU = Release|Any CPU",
          "\tEndGlobalSection", "\tGlobalSection(ProjectConfigurationPlatforms) = postSolution"]
for pid in ids:
    for cfg in ("Debug", "Release"):
        lines += [f"\t\t{pid}.{cfg}|Any CPU.ActiveCfg = {cfg}|Any CPU",
                  f"\t\t{pid}.{cfg}|Any CPU.Build.0 = {cfg}|Any CPU"]
lines += ["\tEndGlobalSection", "EndGlobal", ""]
(root / "WorkSpaceManager.sln").write_text("\r\n".join(lines), encoding="utf-8")
print(f"WorkSpaceManager.sln generado con {len(projects)} proyectos")
