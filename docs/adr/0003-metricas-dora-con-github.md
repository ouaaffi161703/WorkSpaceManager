# ADR 0003 · Métricas DORA con GitHub Deployments e Issues

- **Estado:** aceptada

## Contexto
Las métricas DORA necesitan tres fuentes: despliegues, commits e incidentes. Se busca no
añadir más herramientas de las necesarias en la POC.

## Decisión
| Fuente | Servicio | Cómo se registra |
|---|---|---|
| Despliegues | GitHub Deployments API | `_deploy.yml` crea un despliegue en `production-<servicio>` con payload `{service, type, version}` y su estado final |
| Commits | Git / Compare API | primer commit de la PR de cada cambio desplegado |
| Incidentes (ticketing) | GitHub Issues | etiqueta `incident` + `service:<servicio>`; los abre el monitor o una persona con la plantilla |
| Correcciones | Deployments `type=rollback/hotfix` | workflow `Rollback` o PR con etiqueta `hotfix` |

`scripts/dora_metrics.py` calcula las cuatro métricas y el workflow `Métricas DORA` las
publica cada semana (y tras cada despliegue) en el resumen y en la incidencia «Informe DORA».

## Consecuencias
Todo queda trazado en el mismo repositorio. En un entorno real el monitor sintético se
sustituiría por alertas de Azure Monitor/Prometheus que abran la incidencia por webhook, y
la «producción» por el clúster real; el cálculo de las métricas no cambia.
