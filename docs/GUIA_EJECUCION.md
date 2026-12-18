# Práctica final GPI-II · Guía de ejecución paso a paso

Sigue los pasos en orden. Cada 📸 es una captura para el PDF: en las capturas del
laboratorio tiene que verse **el prompt con tu identificador de alumno**.

Tiempo estimado: 1,5–2 horas (la mayor parte es esperar a GitHub Actions).

---

## 0. Antes de empezar (5 min)

1. **Fork del repositorio** en GitHub: abre `https://github.com/famel/WorkSpaceManager`,
   pulsa **Fork** y déjalo **público** (Code scanning y Actions son gratis en repos públicos).
2. En tu fork:
   - **Actions** → pulsa *"I understand my workflows, go ahead and enable them"*.
   - **Settings → General → Features** → marca **Issues** (en los forks vienen desactivadas).
   - **Settings → Actions → General → Workflow permissions** → *Read and write permissions*
     y marca *Allow GitHub Actions to create and approve pull requests*.
3. **Token para el laboratorio**: GitHub → Settings → Developer settings → Personal access
   tokens → *Tokens (classic)* → *Generate new token* con los permisos **repo** y
   **workflow** (sin `workflow` GitHub rechaza el push de los pipelines). Guárdalo.

## 1. Preparar el laboratorio (10 min)

```bash
# Comprueba qué tienes instalado
git --version; python3 --version; curl --version | head -1
dotnet --version 2>/dev/null || echo "sin dotnet"
docker --version 2>/dev/null || echo "sin docker"
gh --version 2>/dev/null || echo "sin gh"

# Identidad de git (usa tu nombre y el email de GitHub)
git config --global user.name "Tu Nombre"
git config --global user.email "tu-email@ejemplo.com"

# (Opcional, recomendable) SDK de .NET 8 sin permisos de administrador
curl -sSL https://dot.net/v1/dotnet-install.sh | bash -s -- --channel 8.0
export PATH="$HOME/.dotnet:$PATH"

# (Opcional) gh CLI: si no está, todos los pasos con gh tienen alternativa en la web
```

Copia el kit al laboratorio (`kit-practica-final.zip`) y descomprímelo:

```bash
unzip kit-practica-final.zip -d ~/kit
git clone https://TU_USUARIO:TU_TOKEN@github.com/TU_USUARIO/WorkSpaceManager.git
cd WorkSpaceManager
```

## 2. Estado inicial: evidencias del «antes» (5 min)

```bash
tree -L 3 -d WorkSpaceManager_FullStack | head -30     # o: find WorkSpaceManager_FullStack -maxdepth 3 -type d
grep -n "HeadlessDMS\|src/Tests" .github/workflows/ci.yml   # pipeline copiado de otro proyecto
grep -rn "Password=\|\"Secret\"" WorkSpaceManager_FullStack/src/Services/*/appsettings.json
```
📸 **Captura 1** — estructura original y pipeline que apunta a un proyecto que no existe.
📸 **Captura 2** — secretos en claro en los `appsettings.json`.

## 3. Reorganizar el repositorio (5 min) · Pregunta 1

```bash
bash ~/kit/reorganize.sh
```
El script mueve cada servicio a `services/<servicio>`, las librerías a `shared/`, el frontend
a `frontend/`, Keycloak y SQL a `infra/`, la documentación a `docs/`; corrige las referencias
entre proyectos, quita los secretos del código, añade pipelines, tests, Dockerfiles y scripts,
genera el baseline de gitleaks y hace el commit.

📸 **Captura 3** — salida del script (pasos 1/7 a 7/7, «Secretos en el historial: 32» y
«Secretos en los ficheros actuales: 0»).

```bash
find services shared -maxdepth 3 -not -path "*/bin*" -not -path "*/obj*" | sort | head -60
```
📸 **Captura 4** — nueva estructura.

## 4. CI local en el contenedor (10 min) · Pregunta 2

```bash
bash scripts/install-tools.sh          # gitleaks y syft en ./.tools
bash scripts/ci-local.sh booking       # mismas etapas que el pipeline
```
📸 **Captura 5** — revisión de secretos (`no leaks found`) y pruebas (si tienes dotnet:
`Superado: 9` en unitarias y `3` en integración).
📸 **Captura 6** — code churn y SBOM de booking, y el **Resumen** final con todas las etapas.

Si no tienes .NET, las etapas de compilación y pruebas salen como «OMITIDO»: no pasa nada,
se ejecutan en GitHub Actions (paso 5). Explícalo en el PDF.

## 5. Subir y abrir la PR de la reorganización (20 min de espera)

```bash
git push -u origin chore/reorganizar-monorepo
```
Abre la PR en la web **contra TU fork**: en *base repository* elige
`TU_USUARIO/WorkSpaceManager`, no `famel/WorkSpaceManager`.

Con gh:
```bash
bash scripts/setup-github.sh TU_USUARIO/WorkSpaceManager   # etiquetas, permisos, CODEOWNERS
git commit -am "chore: CODEOWNERS con el usuario del repositorio" && git push
gh pr create --repo TU_USUARIO/WorkSpaceManager --base main --fill
```
Sin gh: crea a mano en **Issues → Labels** las etiquetas `incident`, `severity:critical`,
`auto-detected`, `hotfix`, `dora-report`, `service:booking`, `service:identity`,
`service:audit`, `service:space-management` y `service:api-gateway`.

En la PR se ejecuta **CI** para los 5 servicios (cambian todos):

📸 **Captura 7** — grafo del workflow: *Detectar cambios*, *Revisión de secretos*,
*Revisión de dependencias* y, por servicio, build → pruebas unitarias / integración →
calidad, SAST, code churn y SBOM en paralelo.
📸 **Captura 8** — resumen (Summary) de booking: pruebas, cobertura, SAST, clean code, churn, SBOM.
📸 **Captura 9** — avisos «Sin pruebas unitarias» de los otros servicios (hallazgo a comentar).

> Si algún job falla (por ejemplo, la compilación de un servicio del repo original), copia el
> log y analiza la causa en el PDF: la guía de la asignatura valora el análisis de errores.

## 6. Fusionar la PR → primer despliegue (15 min)

Pulsa **Merge pull request**. En `main` se ejecuta CI + **CD** y `Release`:

📸 **Captura 10** — jobs *CD* de cada servicio (despliegue registrado, imagen publicada,
smoke test).
📸 **Captura 11** — **Code → Environments** (`production-booking`…) y **Packages**
(`wsm-booking`…).
📸 **Captura 12** — PR de release abierta por release-please (`booking 1.1.0`…).

## 7. Prueba de integración: añadir una dependencia (20 min)

```bash
git switch main && git pull
bash scripts/demo-add-dependency.sh            # añade Serilog.AspNetCore 8.0.2 a booking y abre la PR
```
Sin gh: edita `services/booking/src/BookingService.csproj`, añade
`<PackageReference Include="Serilog.AspNetCore" Version="8.0.2" />`, haz commit
`deps(booking): añadir Serilog.AspNetCore 8.0.2`, push y abre la PR en la web.

📸 **Captura 13** — terminal con el `git diff` de la dependencia y el push.
📸 **Captura 14** — la PR: **solo** se ejecuta la CI de `booking` (detección de cambios).
📸 **Captura 15** — *Cambios de dependencias (SBOM)*: `➕ Serilog.AspNetCore 8.0.2` y sus
transitivas, y el comentario de *Dependency review* en la PR.

Fusiona la PR → se despliega solo `booking`.
📸 **Captura 16** — despliegue de `booking` con la nueva versión.

## 8. Incidente, rollback y recuperación (15 min) · CFR y MTTR

1. **Actions → Monitor de producción → Run workflow** → servicio `booking`,
   marca *Simular una caída*.
   📸 **Captura 17** — incidencia abierta automáticamente en **Issues**
   (`[INCIDENTE] booking no responde en producción`, con `deployment-id`).
2. Espera unos minutos (para que el MTTR no sea cero).
3. Busca la etiqueta de la imagen anterior: **Packages → wsm-booking** (por ejemplo
   `sha-abc1234` del primer despliegue).
4. **Actions → Rollback → Run workflow** → `booking` y esa etiqueta.
   📸 **Captura 18** — rollback correcto e incidencia cerrada con el comentario
   «Servicio restaurado mediante rollback…».

## 9. Métricas DORA (10 min) · Pregunta 3

En GitHub: **Actions → Métricas DORA → Run workflow** (días: 7).
📸 **Captura 19** — tabla de métricas en el Summary.
📸 **Captura 20** — incidencia «📊 Informe DORA» con el comentario del informe.

En el laboratorio (misma lógica, desde el contenedor):
```bash
export GITHUB_TOKEN=TU_TOKEN
python3 scripts/dora_metrics.py --repo TU_USUARIO/WorkSpaceManager --days 7 --json dora.json
```
📸 **Captura 21** — informe DORA en la terminal con tu prompt.

Resultado esperado aproximado: ~7 despliegues correctos (5 iniciales + booking + rollback),
lead time de horas, **CFR = 1/6 ≈ 16,7 %** (el despliegue de Serilog acabó en rollback) y
**MTTR = los minutos** entre que abriste y cerró la incidencia.

## 10. (Opcional) SonarCloud

Crea una organización en sonarcloud.io con tu cuenta de GitHub, un proyecto por servicio
con clave `TU_ORG_wsm-booking`, desactiva *Automatic analysis* y añade en tu repo el
secreto `SONAR_TOKEN` y la variable `SONAR_ORGANIZATION`. El job de calidad lo usará solo.

---

### Checklist del PDF
- [ ] Respuestas 1a, 1b, 2a, 2b, 3a–3d (ya redactadas en el documento de la práctica)
- [ ] Capturas 1–21 con explicación debajo de cada una
- [ ] ADR (docs/adr) referenciados
- [ ] Fuentes consultadas y uso de IA generativa
