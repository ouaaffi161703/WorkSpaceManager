# ADR 0002 · Versionado semántico independiente por servicio

- **Estado:** aceptada

## Contexto
Para preparar versiones rápido hace falta saber qué ha cambiado en cada servicio y
generar la versión sin trabajo manual.

## Decisión
- **Conventional Commits** en los títulos de PR (`feat(booking): …`, `fix(identity): …`,
  `deps(booking): …`).
- **release-please** en modo *manifest*: abre una PR de release por servicio con el
  `CHANGELOG.md` y el nuevo `version.txt`; al fusionarla crea la etiqueta
  `<servicio>-vX.Y.Z` y la GitHub Release.
- **Trunk-based development**: ramas cortas contra `main`, sin ramas de release de larga
  duración. `main` siempre es desplegable.
- La imagen Docker de cada despliegue se etiqueta con la versión y con `sha-<commit>`, lo
  que permite el rollback inmediato a cualquier versión anterior.

## Consecuencias
Las versiones salen de los propios commits, sin coordinar números entre equipos, y la
caché de capas de Docker (`cache-from: gha`) acelera la construcción de cada versión.
