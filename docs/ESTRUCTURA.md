## Estructura del monorepo

```
services/                  Un directorio por entregable desplegable
  api-gateway/             src/ · Dockerfile · service.json · version.txt
  booking/                 src/ · tests/{Booking.UnitTests,Booking.IntegrationTests} · Dockerfile
  space-management/
  identity/
  audit/
shared/                    Librerías comunes (Models, DTOs, Common) con versión propia
frontend/                  web (React) y mobile (React Native)
infra/                     keycloak y scripts de base de datos
docs/                      documentación, ADR (docs/adr) y guía de ejecución
scripts/                   CI local, code churn, SBOM, métricas DORA
.github/workflows/         ci.yml (orquestador), _service-ci.yml, _deploy.yml,
                           rollback.yml, monitor.yml, dora-metrics.yml, release-please.yml
```

- Cada servicio se compila, prueba, versiona (`<servicio>-vX.Y.Z`) y despliega por separado.
- Un cambio en `services/booking/**` solo lanza la CI y el despliegue de `booking`;
  un cambio en `shared/**` lanza la de todos los servicios que la usan.
- Los secretos no se guardan en el repositorio: se pasan por variables de entorno
  (`ConnectionStrings__DefaultConnection`, `Jwt__Secret`...) o GitHub Secrets.
