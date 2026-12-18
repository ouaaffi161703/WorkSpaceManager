#!/usr/bin/env python3
"""Calcula las cuatro métricas DORA del repositorio a partir de la API de GitHub.

Fuentes de datos (todo en GitHub, sin herramientas externas):
  * Despliegues: Deployments API, entornos "production-<servicio>". Los crea el
    workflow _deploy.yml con payload {service, type: deploy|hotfix|rollback, version}.
  * Commits: Compare API + PRs asociadas (para encontrar el primer commit de cada cambio).
  * Incidentes (ticketing): Issues con la etiqueta "incident" y "service:<servicio>".

Métricas:
  1. Frecuencia de despliegue  = despliegues correctos en producción / semana.
  2. Lead time for changes     = fin del despliegue − primer commit de cada cambio desplegado (mediana).
  3. Change failure rate (CFR) = despliegues que causaron un incidente o que hubo que
                                 corregir con hotfix/rollback / despliegues correctos.
  4. MTTR                      = cierre − apertura de cada incidencia (mediana).

Uso:
  GITHUB_TOKEN=xxx python3 scripts/dora_metrics.py --repo usuario/WorkSpaceManager --days 30 \
      [--service booking] [--markdown dora.md] [--json dora.json]
Solo usa la biblioteca estándar de Python (funciona en el contenedor sin instalar nada).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

API = os.environ.get("GITHUB_API_URL", "https://api.github.com")
PROD_PREFIX = "production-"


# --------------------------------------------------------------------------- API
class GitHub:
    def __init__(self, repo: str, token: str | None):
        self.repo = repo
        self.token = token
        self.calls = 0

    def get(self, path: str, params: dict | None = None, paginate: bool = False):
        url = f"{API}/repos/{self.repo}{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        results = []
        while url:
            req = urllib.request.Request(url, headers={
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "dora-metrics-gpi2",
                **({"Authorization": f"Bearer {self.token}"} if self.token else {}),
            })
            self.calls += 1
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = json.loads(resp.read().decode())
                    link = resp.headers.get("Link", "")
            except urllib.error.HTTPError as exc:
                raise SystemExit(f"Error {exc.code} en {url}: {exc.read().decode()[:300]}") from exc
            if not paginate:
                return data
            results.extend(data)
            url = next((p.split(";")[0].strip(" <>") for p in link.split(",") if 'rel="next"' in p), None)
        return results


def parse_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


# ----------------------------------------------------------------------- modelos
@dataclass
class Deployment:
    id: int
    sha: str
    service: str
    type: str
    version: str
    created_at: datetime
    finished_at: datetime | None = None
    state: str = "pending"
    lead_time_h: float | None = None
    first_commit: datetime | None = None
    failed_change: bool = False
    failure_reason: str = ""


@dataclass
class Incident:
    number: int
    title: str
    service: str
    created_at: datetime
    closed_at: datetime | None
    deployment_ref: str = ""

    @property
    def recovery_h(self) -> float | None:
        if not self.closed_at:
            return None
        return (self.closed_at - self.created_at).total_seconds() / 3600


@dataclass
class Report:
    repo: str
    since: datetime
    until: datetime
    service: str | None
    deployments: list = field(default_factory=list)
    incidents: list = field(default_factory=list)


# --------------------------------------------------------------------- recogida
def load_deployments(gh: GitHub, since: datetime, service: str | None) -> list[Deployment]:
    deployments = []
    for raw in gh.get("/deployments", {"per_page": 100}, paginate=True):
        env = raw.get("environment", "")
        if not env.startswith(PROD_PREFIX):
            continue
        payload = raw.get("payload") or {}
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except ValueError:
                payload = {}
        svc = payload.get("service") or env[len(PROD_PREFIX):]
        if service and svc != service:
            continue
        created = parse_ts(raw["created_at"])
        if created < since:
            continue
        dep = Deployment(id=raw["id"], sha=raw["sha"], service=svc,
                         type=payload.get("type", "deploy"), version=str(payload.get("version", "")),
                         created_at=created)
        statuses = gh.get(f"/deployments/{dep.id}/statuses", {"per_page": 100})
        final = [s for s in statuses if s["state"] in ("success", "failure", "error")]
        if final:
            last = max(final, key=lambda s: s["created_at"])
            dep.state = last["state"]
            dep.finished_at = parse_ts(last["created_at"])
        deployments.append(dep)
    deployments.sort(key=lambda d: d.created_at)
    return deployments


def first_commit_of_change(gh: GitHub, sha: str, cache: dict) -> datetime | None:
    """Fecha del primer commit de la PR que introdujo `sha` (o la del propio commit)."""
    if sha in cache:
        return cache[sha]
    first = None
    pulls = gh.get(f"/commits/{sha}/pulls")
    for pr in pulls:
        commits = gh.get(f"/pulls/{pr['number']}/commits", {"per_page": 100}, paginate=True)
        dates = [parse_ts(c["commit"]["author"]["date"]) for c in commits]
        if dates:
            first = min(dates) if first is None else min(first, min(dates))
    if first is None:
        commit = gh.get(f"/commits/{sha}")
        first = parse_ts(commit["commit"]["author"]["date"])
    cache[sha] = first
    return first


def compute_lead_times(gh: GitHub, deployments: list[Deployment]) -> None:
    cache: dict = {}
    last_ok: dict[str, Deployment] = {}
    for dep in deployments:
        if dep.state != "success" or dep.type == "rollback":
            continue
        prev = last_ok.get(dep.service)
        if prev and prev.sha != dep.sha:
            # commits que entran en este despliegue y no estaban en el anterior
            cmp = gh.get(f"/compare/{prev.sha}...{dep.sha}")
            shas = [c["sha"] for c in cmp.get("commits", [])]
        else:
            shas = [dep.sha]
        firsts = [f for f in (first_commit_of_change(gh, s, cache) for s in shas) if f]
        if firsts:
            dep.first_commit = min(firsts)
            dep.lead_time_h = (dep.finished_at - dep.first_commit).total_seconds() / 3600
        last_ok[dep.service] = dep


def load_incidents(gh: GitHub, since: datetime, service: str | None) -> list[Incident]:
    incidents = []
    issues = gh.get("/issues", {"labels": "incident", "state": "all", "since": since.isoformat(),
                                "per_page": 100}, paginate=True)
    for raw in issues:
        if "pull_request" in raw:
            continue
        labels = [lbl["name"] for lbl in raw.get("labels", [])]
        svc = next((lbl.split(":", 1)[1] for lbl in labels if lbl.startswith("service:")), "")
        if service and svc and svc != service:
            continue
        created = parse_ts(raw["created_at"])
        if created < since:
            continue
        body = raw.get("body") or ""
        ref = ""
        for line in body.splitlines():
            if "deployment-id:" in line or "deployment-sha:" in line:
                ref += line.strip() + " "
        incidents.append(Incident(number=raw["number"], title=raw["title"], service=svc,
                                  created_at=created, closed_at=parse_ts(raw.get("closed_at")),
                                  deployment_ref=ref))
    return incidents


def mark_failed_changes(deployments: list[Deployment], incidents: list[Incident]) -> None:
    ok = [d for d in deployments if d.state == "success"]
    by_service: dict[str, list[Deployment]] = {}
    for d in ok:
        by_service.setdefault(d.service, []).append(d)

    for svc, deps in by_service.items():
        for i, dep in enumerate(deps):
            if dep.type == "rollback":
                continue  # un rollback restaura, no es un cambio nuevo
            nxt = deps[i + 1] if i + 1 < len(deps) else None
            # a) el siguiente despliegue del servicio es un rollback o un hotfix
            if nxt and nxt.type in ("rollback", "hotfix"):
                dep.failed_change = True
                dep.failure_reason = f"seguido de {nxt.type} (despliegue {nxt.id})"
                continue
            # b) un incidente referencia este despliegue o se abrió mientras estaba activo
            window_end = nxt.finished_at if nxt else datetime.now(timezone.utc)
            for inc in incidents:
                if inc.service and inc.service != svc:
                    continue
                ref_ids = re.findall(r"deployment-id:\s*(\d+)", inc.deployment_ref)
                ref_shas = re.findall(r"deployment-sha:\s*([0-9a-f]{7,40})", inc.deployment_ref)
                explicit = str(dep.id) in ref_ids or any(dep.sha.startswith(x) for x in ref_shas)
                in_window = dep.finished_at and dep.finished_at <= inc.created_at <= window_end
                if explicit or (not inc.deployment_ref and in_window):
                    dep.failed_change = True
                    dep.failure_reason = f"incidente #{inc.number}"
                    break


# --------------------------------------------------------------- clasificación
def classify(metric: str, value: float | None) -> str:
    """Niveles aproximados de los informes State of DevOps (DORA)."""
    if value is None:
        return "sin datos"
    if metric == "df":       # despliegues por semana
        return "Elite" if value >= 7 else "High" if value >= 1 else "Medium" if value >= 0.25 else "Low"
    if metric == "lt":       # horas
        return "Elite" if value < 24 else "High" if value < 168 else "Medium" if value < 720 else "Low"
    if metric == "cfr":      # porcentaje
        return "Elite" if value <= 5 else "High" if value <= 10 else "Medium" if value <= 15 else "Low"
    if metric == "mttr":     # horas
        return "Elite" if value < 1 else "High" if value < 24 else "Medium" if value < 168 else "Low"
    return "?"


def fmt_h(hours: float | None) -> str:
    if hours is None:
        return "—"
    if hours < 1:
        return f"{hours * 60:.0f} min"
    if hours < 48:
        return f"{hours:.1f} h"
    return f"{hours / 24:.1f} días"


def summarize(rep: Report) -> dict:
    ok = [d for d in rep.deployments if d.state == "success"]
    changes = [d for d in ok if d.type != "rollback"]
    weeks = max((rep.until - rep.since).days / 7, 1 / 7)
    df = len(ok) / weeks
    lts = [d.lead_time_h for d in changes if d.lead_time_h is not None]
    lt = statistics.median(lts) if lts else None
    failed = [d for d in changes if d.failed_change]
    cfr = 100 * len(failed) / len(changes) if changes else None
    recs = [i.recovery_h for i in rep.incidents if i.recovery_h is not None]
    mttr = statistics.median(recs) if recs else None
    return {
        "repo": rep.repo, "service": rep.service or "todos",
        "period": {"since": rep.since.isoformat(), "until": rep.until.isoformat(), "weeks": round(weeks, 2)},
        "deployment_frequency": {"successful_deployments": len(ok), "per_week": round(df, 2),
                                 "failed_pipeline_deployments": len([d for d in rep.deployments if d.state != "success"]),
                                 "level": classify("df", df)},
        "lead_time_for_changes": {"median_hours": None if lt is None else round(lt, 2),
                                  "samples": len(lts), "level": classify("lt", lt)},
        "change_failure_rate": {"percent": None if cfr is None else round(cfr, 1),
                                "failed_changes": len(failed), "changes": len(changes),
                                "level": classify("cfr", cfr)},
        "mttr": {"median_hours": None if mttr is None else round(mttr, 2), "incidents_closed": len(recs),
                 "incidents_open": len([i for i in rep.incidents if i.closed_at is None]),
                 "level": classify("mttr", mttr)},
    }


def to_markdown(rep: Report, s: dict) -> str:
    lines = [f"## 📊 Métricas DORA — `{s['repo']}` ({s['service']})", "",
             f"Periodo: {rep.since:%Y-%m-%d} → {rep.until:%Y-%m-%d} ({s['period']['weeks']} semanas)", "",
             "| Métrica | Valor | Detalle | Nivel DORA |", "|---|---|---|---|"]
    df, lt, cfr, mt = (s["deployment_frequency"], s["lead_time_for_changes"],
                       s["change_failure_rate"], s["mttr"])
    lines.append(f"| Frecuencia de despliegue | **{df['per_week']} / semana** | "
                 f"{df['successful_deployments']} despliegues correctos, {df['failed_pipeline_deployments']} fallidos en el pipeline | {df['level']} |")
    lines.append(f"| Lead time for changes | **{fmt_h(lt['median_hours'])}** | mediana de {lt['samples']} despliegues | {lt['level']} |")
    cfr_txt = "—" if cfr["percent"] is None else f"{cfr['percent']} %"
    lines.append(f"| Change failure rate | **{cfr_txt}** | {cfr['failed_changes']} de {cfr['changes']} cambios | {cfr['level']} |")
    lines.append(f"| MTTR | **{fmt_h(mt['median_hours'])}** | {mt['incidents_closed']} incidentes cerrados, {mt['incidents_open']} abiertos | {mt['level']} |")
    lines += ["", "### Despliegues en producción", "",
              "| ID | Servicio | Tipo | Versión | SHA | Fin | Estado | Lead time | ¿Fallo? |",
              "|---|---|---|---|---|---|---|---|---|"]
    for d in rep.deployments:
        fin = f"{d.finished_at:%Y-%m-%d %H:%M}" if d.finished_at else "—"
        fail = f"❌ {d.failure_reason}" if d.failed_change else ""
        lines.append(f"| {d.id} | {d.service} | {d.type} | {d.version} | `{d.sha[:7]}` | {fin} | {d.state} | {fmt_h(d.lead_time_h)} | {fail} |")
    lines += ["", "### Incidentes (ticketing: GitHub Issues)", "",
              "| Issue | Servicio | Abierta | Cerrada | Tiempo de recuperación |", "|---|---|---|---|---|"]
    for i in rep.incidents:
        closed = f"{i.closed_at:%Y-%m-%d %H:%M}" if i.closed_at else "abierta"
        lines.append(f"| #{i.number} {i.title} | {i.service or '—'} | {i.created_at:%Y-%m-%d %H:%M} | {closed} | {fmt_h(i.recovery_h)} |")
    return "\n".join(lines) + "\n"


def build_report(gh: GitHub, days: int, service: str | None, now: datetime | None = None) -> Report:
    until = now or datetime.now(timezone.utc)
    since = until - timedelta(days=days)
    rep = Report(repo=gh.repo, since=since, until=until, service=service)
    rep.deployments = load_deployments(gh, since, service)
    compute_lead_times(gh, rep.deployments)
    rep.incidents = load_incidents(gh, since, service)
    mark_failed_changes(rep.deployments, rep.incidents)
    return rep


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY"), help="usuario/repositorio")
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--service", help="limitar a un servicio (booking, identity...)")
    ap.add_argument("--markdown", help="fichero Markdown de salida")
    ap.add_argument("--json", help="fichero JSON de salida")
    args = ap.parse_args()
    if not args.repo:
        ap.error("indica --repo usuario/repositorio")
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    gh = GitHub(args.repo, token)
    rep = build_report(gh, args.days, args.service)
    summary = summarize(rep)
    md = to_markdown(rep, summary)
    print(md)
    print(f"(llamadas a la API de GitHub: {gh.calls})", file=sys.stderr)
    if args.markdown:
        with open(args.markdown, "w", encoding="utf-8") as fh:
            fh.write(md)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(summary, fh, indent=2, ensure_ascii=False)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
            fh.write(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
