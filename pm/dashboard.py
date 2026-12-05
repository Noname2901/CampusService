#!/usr/bin/env python3
"""ЛЗ14: жоба дашборды (docs/pm/dashboard.md) — алты панель, адресаттары бөлек.

Дереккөздер:
- GitHub REST API суреті (`collect`): issue, PR, `main` коммиттері (pm/status_report.py collect),
  `main`-дағы CI run-дар және тегтер. Сандарды осы скрипт есептейді.
- pm/portfolio/dashboard_inputs.json: вехалар, DORA (ЛЗ10), бюджет (ЛЗ8, ЛЗ3), RAID, тәуелділіктер —
  әр жолда дереккөз сілтемесі бар.

    python3 pm/dashboard.py collect --out pm/dashboard/<күн>/github.json   # GH_TOKEN қажет
    python3 pm/dashboard.py build --data pm/dashboard/<күн>/github.json      # → docs/pm/dashboard.md
    python3 pm/dashboard.py build --data … --check
"""
import argparse
import json
import statistics
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pm"))
import status_report  # noqa: E402

INPUTS = ROOT / "pm" / "portfolio" / "dashboard_inputs.json"
OUT = ROOT / "docs" / "pm" / "dashboard.md"
TZ = timezone(timedelta(hours=5))
STATUS = {"done": "орындалды", "partial": "ішінара", "waiting": "күтуде", "confirmed": "расталды"}


def collect_runs(repo):
    items, page = [], 1
    while True:
        status, data = status_report.gh_get(f"/repos/{repo}/actions/runs",
                                            {"branch": "main", "event": "push", "per_page": 100, "page": page})
        if status != 200:
            raise SystemExit(f"actions/runs: HTTP {status}")
        chunk = data["workflow_runs"]
        items += [{"id": r["id"], "name": r["name"], "sha": r["head_sha"][:7], "created_at": r["created_at"],
                   "conclusion": r["conclusion"], "status": r["status"]} for r in chunk]
        if len(chunk) < 100:
            return items
        page += 1


def _ts(v):
    return datetime.fromisoformat(v.replace("Z", "+00:00"))


def pct(values, q):
    if not values:
        return None
    s = sorted(values)
    k = (len(s) - 1) * q
    f = int(k)
    return s[f] + (s[min(f + 1, len(s) - 1)] - s[f]) * (k - f)


def fmt(x, digits=1):
    return "—" if x is None else f"{x:.{digits}f}".replace(".", ",")


def build(data, inputs):
    snap = data["snapshot"]
    as_of = _ts(snap["fetched_at"])
    merged = [p for p in snap["pulls"] if p.get("merged_at")]
    by_week = Counter()
    for p in merged:
        d = _ts(p["merged_at"]).astimezone(TZ).date()
        monday = d - timedelta(days=d.weekday())
        by_week[monday] += 1
    week_start = (as_of.astimezone(TZ).date() - timedelta(days=6))
    recent = [p for p in merged if _ts(p["merged_at"]).astimezone(TZ).date() >= week_start]
    cycle_h = [(_ts(p["merged_at"]) - _ts(p["created_at"])).total_seconds() / 3600 for p in recent]
    issues = snap["issues"]
    open_issues = [i for i in issues if i["state"] == "open"]
    stories_open = [i for i in open_issues if "type:user-story" in i["labels"] or i["title"].startswith("[CS-")]
    runs = [r for r in data["runs"] if r["name"] == "CI" and r["status"] == "completed"]
    runs_recent = [r for r in runs if _ts(r["created_at"]).astimezone(TZ).date() >= week_start]
    ok = lambda rs: sum(r["conclusion"] == "success" for r in rs)  # noqa: E731
    tags = data["tags"]

    md = [
        "# CampusService дашборды",
        "",
        f"Күйі: {as_of.astimezone(TZ):%d.%m.%Y %H:%M} (UTC+5). Жасаған: `python3 pm/dashboard.py build` — қолмен өзгертпеңіз.",
        "GitHub сандары — REST API суретінен ([github.json](../../" + data["path"] + ")); қалғаны — әр жолда көрсетілген файлдардан.",
        "",
        "| Панель | Адресат |",
        "| --- | --- |",
        "| 1. Вехалар | Демеуші |",
        "| 2. Ағын | Команда |",
        "| 3. Сенімділік және DORA | Команда, оқытушы |",
        "| 4. Бюджет: жоспар / факт | Демеуші |",
        "| 5. Топ-5 тәуекел | Демеуші |",
        "| 6. Тәуелділіктер | Демеуші, тапсырыс беруші |",
        "",
        "## 1. Вехалар — демеушіге",
        "",
        "| Веха | Күйі | Дәлел | Дереккөз |",
        "| --- | --- | --- | --- |",
    ]
    for m in inputs["milestones"]:
        md.append(f"| {m['name']} | {STATUS[m['status']]} | {m['evidence'].replace('{tags}', str(len(tags)))} | {_src(m['source'])} |")
    done = sum(m["status"] == "done" for m in inputs["milestones"])
    md += ["", f"Толық орындалған веха: **{done} / {len(inputs['milestones'])}**.", "",
           "## 2. Ағын — командаға", "",
           "| Көрсеткіш | Мәні | Есептеу |", "| --- | --- | --- |",
           f"| Біріктірілген PR, соңғы 7 күн ({week_start:%d.%m}–{as_of.astimezone(TZ):%d.%m}) | **{len(recent)}** | `merged_at` |",
           f"| PR циклі (ашылды → біріктірілді), соңғы 7 күн | медиана **{fmt(statistics.median(cycle_h) if cycle_h else None)} сағ**, p85 {fmt(pct(cycle_h, 0.85))} сағ | `merged_at − created_at` |",
           f"| Ашық issue | **{len(open_issues)}** (оның ішінде User Story: {len(stories_open)}) | `state=open` |",
           f"| Барлық біріктірілген PR | {len(merged)} | — |",
           "", "Апталар бойынша біріктірілген PR (дүйсенбіден, UTC+5):", "",
           "| Апта | PR | |", "| --- | ---: | --- |"]
    for monday in sorted(by_week):
        md.append(f"| {monday:%d.%m.%Y} | {by_week[monday]} | {'█' * by_week[monday]} |")
    md += ["",
           "ЛЗ9 спринттерінің (14–27.10) ағын метрикалары симуляция кестесінен алынған, GitHub-пен расталмайды; "
           "ЛЗ13 тексеруі бойынша Sprint 2 циклі 3,2 күн (2,8 емес), WIP CFD-ге қайшы — "
           "[журнал](../../pm/reports/2026-12-05/inaccuracy_log.md). Сондықтан бұл панельде тек GitHub деректері.", "",
           "## 3. Сенімділік және DORA — командаға", "",
           "| Көрсеткіш | Мәні | Дереккөз |", "| --- | --- | --- |",
           f"| `main`-дағы CI, соңғы 7 күн | **{ok(runs_recent)} / {len(runs_recent)}** сәтті | GitHub Actions API |",
           f"| `main`-дағы CI, барлығы ({min(_ts(r['created_at']) for r in runs).astimezone(TZ):%d.%m}-ден) | {ok(runs)} / {len(runs)} сәтті | GitHub Actions API |"]
    d = inputs["dora"]
    for label, key in (("Deployment frequency", "deployment_frequency"), ("Lead time for changes", "lead_time"),
                       ("Change failure rate", "change_failure_rate"), ("MTTR", "mttr")):
        md.append(f"| {label} ({d['period']}) | {d[key]} | {_src(d['source'])} |")
    b = inputs["budget"]
    md += ["", "## 4. Бюджет: жоспар / факт — демеушіге", "",
           "| Көрсеткіш | Мәні | Дереккөз |", "| --- | --- | --- |",
           f"| 12 айлық жоспар | {b['plan_12m_kzt']:,} ₸".replace(",", " ") + f" | {_src(b['plan_source'])} |",
           f"| Хостинг жоспары | {b['hosting_plan']} | {_src(b['hosting_source'])} |",
           f"| Факт | **дерек жоқ** | {b['fact_reason']} |",
           f"| Кешігу құны (CoD) | {b['cod_month_kzt']:,} ₸/ай".replace(",", " ") + f" — **сценарийлік допущение** | {b['cod_source']} |",
           "", "## 5. Топ-5 тәуекел — демеушіге", "",
           "| ID | Тәуекел | Балл | Иесі | Соңғы өзгеріс | Дереккөз |", "| --- | --- | --- | --- | --- | --- |"]
    for r in inputs["risks"]:
        md.append(f"| {r['id']} | {r['text']} | {r['score']} | {r['owner']} | {r['trend']} | {_src(r['source'])} |")
    md += ["", "## 6. Тәуелділіктер — демеушіге және тапсырыс берушіге", "",
           "| Тәуелділік | Күйі | Түсініктеме | Дереккөз |", "| --- | --- | --- | --- |"]
    for x in inputs["dependencies"]:
        md.append(f"| {x['name']} | {STATUS[x['status']]} | {x['note']} | {_src(x['source'])} |")
    md.append("")
    return "\n".join(md)


def _src(path):
    if path.startswith("docs/finmodel.ods"):
        return "[finmodel.ods](../finmodel.ods)"
    p, _, anchor = path.partition("#")
    return f"[{Path(p).name}](../../{p}{'#' + anchor if anchor else ''})"


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--repo", default=status_report.DEFAULT_REPO)
    c.add_argument("--out", required=True)
    b = sub.add_parser("build")
    b.add_argument("--data", required=True)
    b.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "collect":
        snap = status_report.collect(args.repo)
        _, tags = status_report.gh_get(f"/repos/{args.repo}/tags", {"per_page": 100})
        data = {"snapshot": snap, "runs": collect_runs(args.repo), "tags": [t["name"] for t in tags or []]}
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(args.out, len(data["runs"]), "run")
        return 0
    data = json.loads(Path(args.data).read_text(encoding="utf-8"))
    data["path"] = Path(args.data).resolve().relative_to(ROOT).as_posix()
    md = build(data, json.loads(INPUTS.read_text(encoding="utf-8")))
    if args.check:
        same = OUT.read_text(encoding="utf-8") == md
        print("сәйкес" if same else "сәйкес емес")
        return 0 if same else 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(md, encoding="utf-8")
    print(OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
