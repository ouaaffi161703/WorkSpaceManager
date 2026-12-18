# ADR 0001 · Monorepo organizado por servicios con pipelines independientes

- **Estado:** aceptada
- **Fecha:** 2026-12

## Contexto
El repositorio original mezcla en `WorkSpaceManager_FullStack/src` cinco microservicios,
tres librerías compartidas, dos frontends y la configuración de Keycloak; la documentación
está duplicada en la raíz y en `docs/`. Hay una única solución (.sln) y un único pipeline
(copiado de otro proyecto) que compila y prueba todo a la vez: cualquier cambio en un
servicio obliga a validar y desplegar todos.

## Opciones
1. **Polyrepo**: un repositorio por microservicio y otro para las librerías (paquete NuGet).
   Máximo aislamiento, pero obliga a versionar y publicar `shared` antes de cada cambio
   transversal, y multiplica la configuración (secretos, permisos, pipelines).
2. **Monorepo reorganizado**: un directorio por entregable (`services/<servicio>`) y un
   pipeline reutilizable que solo se ejecuta para los servicios afectados (*path filters*).
3. Mantener la estructura actual.

## Decisión
Opción 2. Cada servicio tiene `src/`, `tests/`, `Dockerfile`, `service.json` y
`version.txt`; el orquestador `ci.yml` detecta los servicios cambiados y lanza
`_service-ci.yml` para cada uno. `CODEOWNERS` asigna un equipo por carpeta.

## Consecuencias
- Los equipos trabajan en paralelo sin bloquearse: una PR de `booking` solo ejecuta la CI
  de `booking` y solo despliega `booking`.
- Un cambio en `shared/` sigue afectando a varios servicios (lo refleja el filtro). El
  siguiente paso para desacoplarlos es publicar `shared` como paquete NuGet versionado en
  GitHub Packages y que cada servicio fije su versión; entonces el monorepo se podría
  dividir en polyrepo sin cambiar los pipelines.
