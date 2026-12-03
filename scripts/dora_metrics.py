#!/usr/bin/env python3
"""CampusService DORA метрикалары (ЛЗ10) — қайталанатын есеп.

Деректер:
- docs/dora/data/render_events_2026-12-02_03.csv — Render Events скриншоттарынан көшірілген оқиғалар
  (уақыт UTC+5, минутқа дейінгі дәлдік; скриншоттар docs/dora/screenshots/).
- docs/dora/data/github_merges.json — GitHub API суреті: PR нөмірі, merge SHA, merge уақыты,
  main-дағы CI run және оның аяқталу уақыты. Жаңарту: --refresh-github (gh CLI қажет).

Шығыс (тек осы скрипт жазады):
- docs/dora/dashboard.md, docs/dora/lead_time.svg, docs/dora/data/lead_time.csv.

Қолдану:
    python3 scripts/dora_metrics.py                 # есепті қайта жасау
    python3 scripts/dora_metrics.py --check         # жасалған файлдар репозиторийдегімен сәйкес пе
    python3 scripts/dora_metrics.py --refresh-github # GitHub API суретін жаңарту (gh auth қажет)

Lead time бұл есепте: PR merge уақыты (GitHub API, merged_at) → сол merge коммитінің Render-дегі
бірінші «Deploy live» оқиғасы. Render уақыты минутқа дейін берілгендіктен, дәлдік ±1 минут.
"""
import argparse
import csv
import io
import json
import statistics
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DORA = ROOT / "docs" / "dora"
EVENTS = DORA / "data" / "render_events_2026-12-02_03.csv"
MERGES = DORA / "data" / "github_merges.json"
REPO = "Noname2901/CampusService"
UTC5 = timezone(timedelta(hours=5))
PERIOD = ("2026-12-02", "2026-12-03")
TRIGGERS = {
    "first_deploy": "Бірінші deploy (Blueprint)",
    "auto_new_commit": "Auto-Deploy, жаңа коммит",
    "environment_updated": "Environment updated (баптау)",
    "not_shown": "Себебі скриншотта көрсетілмеген",
    "canceled_by_owner": "Иесі тоқтатқан",
}


# ---------- Деректер ----------


def load_events(path=EVENTS):
    rows = []
    with open(path, encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            row["at"] = datetime.strptime(f"{row['date']} {row['time_utc5']}", "%Y-%m-%d %H:%M").replace(tzinfo=UTC5)
            rows.append(row)
    return rows


def load_merges(path=MERGES):
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    for item in data["merges"]:
        item["merged"] = datetime.fromisoformat(item["merged_at"].replace("Z", "+00:00"))
        item["ci_done"] = datetime.fromisoformat(item["ci_completed_at"].replace("Z", "+00:00")) if item.get("ci_completed_at") else None
    return data


def refresh_github(events):
    """GitHub API-дан merge SHA, merge уақыты және main-дағы CI аяқталу уақыты."""
    def gh(path):
        return json.loads(subprocess.check_output(["gh", "api", path], text=True))

    shas = {row["sha"] for row in events}
    pulls = gh(f"repos/{REPO}/pulls?state=closed&per_page=100")
    runs = gh(f"repos/{REPO}/actions/runs?branch=main&event=push&per_page=100")["workflow_runs"]
    merges = []
    for pr in pulls:
        sha = (pr.get("merge_commit_sha") or "")[:7]
        if pr.get("merged_at") and sha in shas:
            run = next((r for r in runs if r["head_sha"].startswith(sha) and r["status"] == "completed"), None)
            merges.append({
                "pr": pr["number"], "sha": sha, "merged_at": pr["merged_at"], "title": pr["title"],
                "ci_run_id": run["id"] if run else None,
                "ci_conclusion": run["conclusion"] if run else None,
                "ci_completed_at": run["updated_at"] if run else None,
            })
    merges.sort(key=lambda m: m["merged_at"])
    MERGES.write_text(json.dumps({
        "source": f"GitHub REST API: repos/{REPO}/pulls, repos/{REPO}/actions/runs (branch=main, event=push)",
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "merges": merges,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---------- Есептеу ----------

CI_ORDER = {
    "after": "CI-дан кейін",
    "before": "CI аяқталмай",
    "same_minute": "сол минутта, реті белгісіз",
    "no_ci": "CI жоқ",
}


def ci_order(start, ci_done):
    """Deploy басталуын (Render, минут) main-дағы CI аяқталуымен (GitHub, секунд) салыстыру.

    Render уақыты минутқа дейін болғандықтан, екеуі бір минутқа түссе, реті анықталмайды.
    """
    if ci_done is None:
        return "no_ci"
    ci_minute = ci_done.astimezone(UTC5).replace(second=0, microsecond=0)
    if start > ci_minute:
        return "after"
    if start < ci_minute:
        return "before"
    return "same_minute"


def period_days():
    """Таңдалған кезеңнің барлық күнтізбелік күндері (deploy болмаған күндер де)."""
    first = datetime.strptime(PERIOD[0], "%Y-%m-%d")
    last = datetime.strptime(PERIOD[1], "%Y-%m-%d")
    return (last - first).days + 1


def compute(events, merges):
    live = [e for e in events if e["event"] == "live" and PERIOD[0] <= e["date"] <= PERIOD[1]]
    canceled = [e for e in events if e["event"] == "canceled"]
    first_live, first_start = {}, {}
    for e in sorted(events, key=lambda e: e["at"]):
        if e["event"] == "live":
            first_live.setdefault(e["sha"], e)
        if e["event"] == "started":
            first_start.setdefault(e["sha"], e)
    rows = []
    for m in merges["merges"]:
        live_event = first_live.get(m["sha"])
        if not live_event:
            continue
        lead = (live_event["at"] - m["merged"]).total_seconds() / 60
        start = first_start[m["sha"]]
        gated = ci_order(start["at"], m["ci_done"])
        rows.append({
            "pr": m["pr"], "sha": m["sha"],
            "merged": m["merged"].astimezone(UTC5), "ci_done": m["ci_done"].astimezone(UTC5) if m["ci_done"] else None,
            "first_start": start["at"], "first_start_trigger": start["trigger"], "first_live": live_event["at"],
            "lead_min": lead, "ci_order": gated, "ci_run_id": m["ci_run_id"],
        })
    rows.sort(key=lambda r: r["first_live"])
    days = period_days()
    leads = [r["lead_min"] for r in rows]
    steady = [r["lead_min"] for r in rows if r["first_start_trigger"] != "first_deploy"]
    by_trigger = {}
    for e in live:
        by_trigger[e["trigger"]] = by_trigger.get(e["trigger"], 0) + 1
    return {
        "live": live, "canceled": canceled, "rows": rows, "days": days,
        "unique_shas": len(rows),
        "deploys_per_day": len(rows) / days,
        "live_per_day": len(live) / days,
        "lead_median": statistics.median(leads),
        "lead_median_steady": statistics.median(steady),
        "lead_max_steady": max(steady),
        "lead_min_steady": min(steady),
        "by_trigger": by_trigger,
        "ci_counts": {key: sum(1 for r in rows if r["ci_order"] == key) for key in CI_ORDER},
        "env_live": by_trigger.get("environment_updated", 0),
        "env_started": sum(1 for e in events if e["event"] == "started" and e["trigger"] == "environment_updated"),
    }


# ---------- Шығыс ----------


def fmt(dt):
    return dt.strftime("%d.%m %H:%M") if dt else "—"


def render_dashboard(m, merges):
    r = m["rows"]
    out = io.StringIO()
    w = out.write
    w("# DORA дашборды — CampusService (ЛЗ10)\n\n")
    w("> Бұл файлды `scripts/dora_metrics.py` жасайды; қолмен өзгертпеңіз. Қайта есептеу: `python3 scripts/dora_metrics.py`.\n\n")
    w(f"Кезең: **{PERIOD[0]} – {PERIOD[1]}** (уақыт UTC+5 / Asia/Almaty). Дерек көздері: Render Events скриншоттары "
      f"([screenshots/](screenshots/), [CSV](data/render_events_2026-12-02_03.csv)) және GitHub API "
      f"([github_merges.json](data/github_merges.json), алынған {merges['fetched_at']}).\n\n")
    w("**Lead time өлшеу тәсілі бұл есепте: PR merge (GitHub `merged_at`) → сол merge коммитінің Render-дегі бірінші «Deploy live» оқиғасы.** "
      "Render уақыты минутқа дейін, сондықтан дәлдік ±1 минут. Коммит жасалған уақыттан бастап өлшенбейді.\n\n")
    w("## Төрт метрика\n\n")
    w("| Метрика | Мәні | Қалай есептелді |\n| --- | --- | --- |\n")
    w(f"| Deployment frequency | **{m['deploys_per_day']:.1f} / күн** ({m['unique_shas']} бірегей SHA / {m['days']} күнтізбелік күн) | Production-ға шыққан әр бірегей merge коммиті — бір deploy. Бөлгіш — кезеңнің барлық күнтізбелік күндері, deploy болмаған күндер де. Барлық Live оқиғалары: {len(m['live'])} ({m['live_per_day']:.0f} / күн), оның ішінде қайта deploy және баптау өзгерістері |\n")
    w(f"| Lead time for changes | **медиана {m['lead_median_steady']:.1f} мин** (диапазон {m['lead_min_steady']:.0f}–{m['lead_max_steady']:.0f} мин, бірінші deploy-сыз); барлық {m['unique_shas']} SHA медианасы {m['lead_median']:.1f} мин | merge → бірінші Live, ±1 мин. #38 (66c9608) — Render сервисінің алғашқы deploy-ы, сондықтан бөлек көрсетілді |\n")
    w("| Change failure rate | **N/D** | Инциденттер мен сәтсіз deploy туралы расталған дерек жоқ: скриншоттарда «failed» не «Rollback орындалды» оқиғасы жоқ, инцидент журналы жүргізілмеген. Иесінің 2 тоқтатуы (төменде) сәтсіздік ретінде саналмайды |\n")
    w("| Time to restore service (MTTR) | **N/D** | Қызмет тоқтауы мен қалпына келу уақыттары тіркелмеген |\n\n")
    w(f"## Бірегей SHA: {m['unique_shas']}\n\n")
    w("| PR | Merge SHA | Merge | main-дағы CI аяқталды | Бірінші deploy басталды (себебі) | Бірінші Live | Lead time, мин | Deploy басталуы main-дағы CI-мен салыстырғанда |\n")
    w("| --- | --- | --- | --- | --- | --- | --- | --- |\n")
    for x in r:
        w(f"| #{x['pr']} | `{x['sha']}` | {fmt(x['merged'])} | {fmt(x['ci_done'])} | {fmt(x['first_start'])} ({TRIGGERS[x['first_start_trigger']]}) "
          f"| {fmt(x['first_live'])} | {x['lead_min']:.0f} | {CI_ORDER[x['ci_order']] if x['ci_order'] != 'before' else '**' + CI_ORDER['before'] + '**'} |\n")
    c = m["ci_counts"]
    w(f"\nБірінші deploy-дың басталуы main-дағы CI аяқталуымен салыстырғанда ({m['unique_shas']} SHA): "
      f"**{c['after']} — CI-дан кейін**, **{c['before']} — CI аяқталмай**, **{c['same_minute']} — сол минутта, реті белгісіз**. "
      "Render уақыты минутқа дейін, CI уақыты секундқа дейін, сондықтан бір минутқа түскен жағдайда қайсысы бірінші екенін анықтау мүмкін емес. "
      "«CI аяқталмай» басталған deploy-лардың себебі скриншотта көрсетілмеген (Auto-Deploy жазуы жоқ).\n\n")
    w(f"![Lead time](lead_time.svg)\n\n")
    w(f"## Live оқиғалары: {len(m['live'])}\n\n")
    w("| # | Күні | Уақыты | SHA | Себебі |\n| --- | --- | --- | --- | --- |\n")
    for i, e in enumerate(sorted(m["live"], key=lambda e: e["at"]), 1):
        w(f"| {i} | {e['date']} | {e['time_utc5']} | `{e['sha']}` | {TRIGGERS[e['trigger']]} |\n")
    w("\nСебептер бойынша: " + ", ".join(f"{TRIGGERS[k]} — {v}" for k, v in sorted(m["by_trigger"].items(), key=lambda kv: -kv[1])) + ".\n\n")
    w("## Иесі тоқтатқан deploy-лар (PR #41, `5e0c0f2`)\n\n")
    w("| Күні | Уақыты | SHA | Оқиға |\n| --- | --- | --- | --- |\n")
    for e in m["canceled"]:
        w(f"| {e['date']} | {e['time_utc5']} | `{e['sha']}` | Deploy canceled — «Canceled by you» (Environment updated кезіндегі deploy) |\n")
    w("\nБұл — қолмен тоқтату, сәтсіз deploy емес; CFR-ге кірмейді.\n\n")
    w("## Жақсартулар (өлшенетін)\n\n")
    w("| # | Жақсарту | Базалық мән (02–03.12) | Мақсат | Қайта есептеу күні |\n| --- | --- | --- | --- | --- |\n")
    w(f"| 1 | Production-ға тек CI сәтті өткеннен кейін шығару: қолмен «Deploy latest commit» merge-ден кейін CI аяқталғанша жасалмайды, тек Auto-Deploy (`checksPass`); реті дәлелденуі үшін deploy басталуы секундқа дейін тіркеледі (Render Deploys беті / Logs) | {m['ci_counts']['after']} кейін, {m['ci_counts']['before']} бұрын, {m['ci_counts']['same_minute']} реті белгісіз ({m['unique_shas']} SHA) | 0 бұрын, 0 реті белгісіз | **17.12.2026** |\n")
    w(f"| 2 | Баптау өзгерістерін топтау: Environment айнымалыларын бір рет «Save, rebuild and deploy» арқылы сақтау | {m['env_started']} баптау deploy-ы ({m['env_live']} Live + 2 тоқтатылған) / {m['unique_shas']} релиз = {m['env_started'] / m['unique_shas']:.2f} | ≤ 0.20 бір релизге | **17.12.2026** |\n")
    w("\nCFR мен MTTR өлшенуі үшін алғышарт: [инциденттер журналы](../release/rollback-checklist.md#инцидентті-тіркеу) — әр инциденттің басталуы, анықталуы және қалпына келуі уақыты.\n")
    return out.getvalue()


def render_svg(m):
    rows = m["rows"]
    width, bar_h, gap, left = 640, 22, 8, 150
    height = 92 + len(rows) * (bar_h + gap)
    scale = (width - left - 60) / max(x["lead_min"] for x in rows)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="sans-serif" font-size="12">',
             f'<title>Lead time: merge → бірінші Live, минут</title>',
             f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
             f'<text x="10" y="20" font-weight="bold" fill="#111a2e">Lead time: merge → бірінші Live (мин, ±1)</text>']
    for i, x in enumerate(rows):
        y = 34 + i * (bar_h + gap)
        color = {"after": "#1f4fd8", "before": "#e0b84a", "same_minute": "#8e99b2", "no_ci": "#cccccc"}[x["ci_order"]]
        star = "*" if x["first_start_trigger"] == "first_deploy" else ""
        parts.append(f'<text x="10" y="{y + 15}" fill="#111a2e">#{x["pr"]} {x["sha"]}{star}</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{max(2, x["lead_min"] * scale):.1f}" height="{bar_h}" fill="{color}"/>')
        parts.append(f'<text x="{left + max(2, x["lead_min"] * scale) + 6:.1f}" y="{y + 15}" fill="#111a2e">{x["lead_min"]:.0f}</text>')
    legend_y = 44 + len(rows) * (bar_h + gap)
    legend = (("#1f4fd8", "CI-дан кейін"), ("#e0b84a", "CI аяқталмай"), ("#8e99b2", "сол минутта, реті белгісіз"))
    parts.append(f'<text x="10" y="{legend_y + 30}" fill="#111a2e">* бірінші deploy (Render сервисі жасалғанда)</text>')
    for j, (color, label) in enumerate(legend):
        x0 = 10 + j * 190
        parts.append(f'<rect x="{x0}" y="{legend_y}" width="12" height="12" fill="{color}"/>')
        parts.append(f'<text x="{x0 + 18}" y="{legend_y + 11}" fill="#111a2e">{label}</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_csv(m):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["pr", "sha", "merged_utc5", "ci_completed_utc5", "first_start_utc5", "first_start_trigger", "first_live_utc5", "lead_time_min", "deploy_vs_ci"])
    for x in m["rows"]:
        writer.writerow([x["pr"], x["sha"], x["merged"].strftime("%Y-%m-%d %H:%M:%S"), x["ci_done"].strftime("%Y-%m-%d %H:%M:%S") if x["ci_done"] else "",
                         x["first_start"].strftime("%Y-%m-%d %H:%M"), x["first_start_trigger"], x["first_live"].strftime("%Y-%m-%d %H:%M"),
                         f"{x['lead_min']:.1f}", x["ci_order"]])
    return out.getvalue()


def outputs():
    events = load_events()
    merges = load_merges()
    metrics = compute(events, merges)
    return metrics, {
        DORA / "dashboard.md": render_dashboard(metrics, merges),
        DORA / "lead_time.svg": render_svg(metrics),
        DORA / "data" / "lead_time.csv": render_csv(metrics),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="жасалған файлдар репозиторийдегімен сәйкес пе")
    parser.add_argument("--refresh-github", action="store_true", help="GitHub API суретін жаңарту (gh CLI)")
    args = parser.parse_args(argv)
    if args.refresh_github:
        refresh_github(load_events())
    metrics, files = outputs()
    if args.check:
        stale = [str(p.relative_to(ROOT)) for p, text in files.items() if not p.exists() or p.read_text(encoding="utf-8") != text]
        if stale:
            print("Ескірген: " + ", ".join(stale) + " — `python3 scripts/dora_metrics.py` іске қосыңыз.")
            return 1
        print("OK: DORA есебі деректермен сәйкес.")
        return 0
    for path, text in files.items():
        path.write_text(text, encoding="utf-8")
    print(f"Бірегей SHA: {metrics['unique_shas']}, Live: {len(metrics['live'])}, "
          f"deploy/күн: {metrics['deploys_per_day']:.1f}, lead time медианасы: {metrics['lead_median_steady']:.1f} мин "
          f"(бірінші deploy-сыз), CFR: N/D, MTTR: N/D")
    return 0


if __name__ == "__main__":
    sys.exit(main())
