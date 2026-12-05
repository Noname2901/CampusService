#!/usr/bin/env python3
"""ЛЗ13: GitHub деректерінен статус-есеп жасау (тек оқу).

Принцип: барлық санды скрипт есептейді; модель тек дайын фактілердің айналасына мәтін жазады,
содан кейін адам әр тұжырымды фактілермен салыстырады (pm/verify.py + журнал).

Қадамдар:
    # 1. GitHub API суреті (GH_TOKEN немесе GITHUB_TOKEN қажет, репозиторий жеке)
    python3 pm/status_report.py collect --out pm/reports/<күн>/github_snapshot.json

    # 2. Спринт фактілері (желісіз, тек суреттен)
    python3 pm/status_report.py facts --snapshot <сурет> --sprint sprint-1 --out <dir>
    python3 pm/status_report.py facts --snapshot <сурет> --last-days 7 --out <dir>

    # 3. Модель жазған черновик (жергілікті Ollama, міндетті емес)
    python3 pm/status_report.py draft --facts <dir>/facts_sprint-1.json --prompt pm/prompts/v2.txt --out <dir>

    # 4. Markdown есеп: фактілер кестесі + мәтін (черновик немесе тексерілген нұсқа)
    python3 pm/status_report.py render --facts <dir>/facts_sprint-1.json [--text файл --verified "..."] --out <файл.md>

Тек стандартты кітапхана қолданылады (GitHub Actions-та pip қажет емес).
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
API = "https://api.github.com"
DEFAULT_REPO = "Noname2901/CampusService"
SNAPSHOT_FORMAT = 1


# ---------- GitHub API ----------

def _token():
    return os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")


def gh_get(path, params=None):
    """Бір бетті алу. (status, json | None) қайтарады; 4xx қатесін лақтырмайды."""
    query = "&".join(f"{k}={v}" for k, v in (params or {}).items())
    url = f"{API}{path}" + (f"?{query}" if query else "")
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "CampusService-pm-status",
               "X-GitHub-Api-Version": "2022-11-28"}
    if _token():
        headers["Authorization"] = "Bearer " + _token()
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as resp:
                return resp.status, json.load(resp)
        except urllib.error.HTTPError as err:
            if err.code in (403, 404, 410, 422) or attempt == 3:
                return err.code, None
        except urllib.error.URLError:
            if attempt == 3:
                raise
        time.sleep(2 ** attempt)
    return None, None


def gh_all(path, params=None):
    items, page = [], 1
    while True:
        status, chunk = gh_get(path, dict(params or {}, per_page=100, page=page))
        if status != 200:
            raise SystemExit(f"GitHub API {path}: HTTP {status}")
        items.extend(chunk)
        if len(chunk) < 100:
            return items
        page += 1


def collect(repo):
    issues_raw = gh_all(f"/repos/{repo}/issues", {"state": "all", "sort": "created", "direction": "asc"})
    issues, prs = [], []
    for it in issues_raw:
        row = {"number": it["number"], "title": it["title"], "url": it["html_url"], "state": it["state"],
               "created_at": it["created_at"], "closed_at": it["closed_at"],
               "labels": sorted(label["name"] for label in it["labels"])}
        if "pull_request" in it:
            row["merged_at"] = it["pull_request"].get("merged_at")
            prs.append(row)
        else:
            timeline = gh_all(f"/repos/{repo}/issues/{it['number']}/timeline")
            row["events"] = [{"event": ev["event"], "at": ev.get("created_at")} for ev in timeline
                             if ev.get("event") in ("closed", "reopened", "project_v2_item_status_changed",
                                                    "added_to_project_v2", "labeled", "unlabeled")]
            issues.append(row)
    commits = [{"sha": c["sha"], "date": c["commit"]["committer"]["date"],
                "message": c["commit"]["message"].splitlines()[0]}
               for c in gh_all(f"/repos/{repo}/commits", {"sha": "main"})]
    dep_status, deployments = gh_get(f"/repos/{repo}/deployments", {"per_page": 100})
    return {
        "format": SNAPSHOT_FORMAT,
        "repo": repo,
        "fetched_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "endpoints": [f"GET /repos/{repo}/issues?state=all", f"GET /repos/{repo}/issues/{{n}}/timeline",
                      f"GET /repos/{repo}/commits?sha=main", f"GET /repos/{repo}/deployments"],
        "issues": issues,
        "pulls": prs,
        "commits_main": commits,
        "deployments": {"http_status": dep_status,
                        "items": [{"id": d["id"], "created_at": d["created_at"], "environment": d["environment"],
                                   "sha": d["sha"]} for d in (deployments or [])]},
    }


# ---------- Фактілер ----------

def _ts(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def window_for(args):
    cfg = json.loads((ROOT / "sprints.json").read_text(encoding="utf-8"))
    tz = timezone(timedelta(hours=int(cfg["tz"][:3]), minutes=int(cfg["tz"][4:])))
    if args.sprint:
        sp = next((s for s in cfg["sprints"] if s["id"] == args.sprint), None)
        if sp is None:
            raise SystemExit(f"{args.sprint} pm/sprints.json-та жоқ")
        start_d, end_d, wid, name = date.fromisoformat(sp["start"]), date.fromisoformat(sp["end"]), sp["id"], sp["name"]
        source = cfg["source"]
    else:
        end_d = date.fromisoformat(args.until) if args.until else datetime.now(tz).date()
        start_d = end_d - timedelta(days=args.last_days - 1)
        wid, name, source = f"week-{end_d.isoformat()}", f"{args.last_days} күн", "Соңғы күндер (--last-days)"
    start = datetime.combine(start_d, datetime.min.time(), tz)
    end = datetime.combine(end_d + timedelta(days=1), datetime.min.time(), tz)
    return {"id": wid, "name": name, "start": start_d.isoformat(), "end": end_d.isoformat(), "tz": cfg["tz"],
            "start_utc": start.astimezone(timezone.utc).isoformat(), "end_utc": end.astimezone(timezone.utc).isoformat(),
            "source": source}, start, end


def build_facts(snap, window, start, end):
    inside = lambda v: v is not None and start <= _ts(v) < end  # noqa: E731
    ref = lambda r, key: {"number": r["number"], "title": r["title"], "url": r["url"], "at": r[key]}  # noqa: E731
    issues, pulls = snap["issues"], snap["pulls"]

    def open_at_end(r):
        if _ts(r["created_at"]) >= end:
            return False
        closes = [_ts(e["at"]) for e in r.get("events", []) if e["event"] == "closed"]
        reopens = [_ts(e["at"]) for e in r.get("events", []) if e["event"] == "reopened"]
        last_close = max([c for c in closes if c < end], default=None)
        last_reopen = max([o for o in reopens if o < end], default=None)
        return last_close is None or (last_reopen is not None and last_reopen > last_close)

    status_changes = sorted(
        ({"number": r["number"], "url": r["url"], "at": e["at"]} for r in issues for e in r.get("events", [])
         if e["event"] == "project_v2_item_status_changed" and inside(e["at"])), key=lambda x: (x["at"], x["number"]))
    labels_all = {label for r in issues + pulls for label in r["labels"]}
    blocked_labels = sorted(label for label in labels_all if "block" in label.lower())
    dep = snap["deployments"]
    if dep["http_status"] != 200:
        deployments = {"value": None, "reason": f"GitHub deployments API HTTP {dep['http_status']}: рұқсат жоқ"}
    else:
        items = [d for d in dep["items"] if inside(d["created_at"])]
        deployments = {"value": len(items), "reason": None} if dep["items"] else {
            "value": None, "reason": "GitHub-та deployment жазбасы жоқ (Render deploy-ы GitHub-қа жазылмайды)"}
    if blocked_labels:
        blocked_list = [ref(r, "created_at") for r in issues if open_at_end(r) and set(r["labels"]) & set(blocked_labels)]
        blocked = {"value": len(blocked_list), "items": blocked_list, "reason": None}
    else:
        blocked = {"value": None, "items": [], "reason": "репозиторийде «blocked» белгісі жоқ"}

    facts = {
        "repo": snap["repo"],
        "window": window,
        "snapshot": {"fetched_at": snap["fetched_at"], "endpoints": snap["endpoints"]},
        "issues_closed": sorted((ref(r, "closed_at") for r in issues if inside(r["closed_at"])), key=lambda x: x["number"]),
        "issues_opened": sorted((ref(r, "created_at") for r in issues if inside(r["created_at"])), key=lambda x: x["number"]),
        "issues_open_at_end": [ref(r, "created_at") for r in sorted(issues, key=lambda x: x["number"]) if open_at_end(r)],
        "prs_merged": sorted((ref(r, "merged_at") for r in pulls if inside(r.get("merged_at"))), key=lambda x: x["number"]),
        "prs_opened": sorted((ref(r, "created_at") for r in pulls if inside(r["created_at"])), key=lambda x: x["number"]),
        "commits_main": [{"sha": c["sha"][:7], "at": c["date"]} for c in snap["commits_main"] if inside(c["date"])],
        "project_status_changes": status_changes,
        "deployments": deployments,
        "blocked": blocked,
    }
    facts["counts"] = {k: len(facts[k]) for k in ("issues_closed", "issues_opened", "issues_open_at_end", "prs_merged",
                                                  "prs_opened", "commits_main", "project_status_changes")}
    return facts


def model_facts(facts):
    """Модельге берілетін минимум: сандар, issue/PR нөмірі мен тақырыбы. URL, логин, уақыт белгілері жоқ."""
    short = lambda rows: [{"id": f"#{r['number']}", "title": r["title"]} for r in rows]  # noqa: E731
    return {
        "period": f"{facts['window']['name']}: {facts['window']['start']} — {facts['window']['end']}",
        "issues_closed": short(facts["issues_closed"]),
        "issues_opened": short(facts["issues_opened"]),
        "issues_open_at_end_count": facts["counts"]["issues_open_at_end"],
        "prs_merged": short(facts["prs_merged"]),
        "commits_to_main": facts["counts"]["commits_main"],
        "board_status_changes": facts["counts"]["project_status_changes"],
        "deployments": facts["deployments"]["value"],
        "blocked": facts["blocked"]["value"],
    }


# ---------- Модель ----------

def ollama(prompt, model, url, options):
    body = json.dumps({"model": model, "prompt": prompt, "stream": False, "options": options}).encode()
    req = urllib.request.Request(url.rstrip("/") + "/api/generate", body, {"Content-Type": "application/json"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=600) as resp:
        data = json.load(resp)
    data["wall_seconds"] = round(time.perf_counter() - t0, 3)
    return data


def model_digest(model, url):
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/tags", timeout=10) as resp:
            for m in json.load(resp)["models"]:
                if m["name"] in (model, model + ":latest"):
                    return m["digest"]
    except (urllib.error.URLError, KeyError):
        pass
    return None


# ---------- Markdown ----------

def _links(rows, kind="issues"):
    if not rows:
        return "жоқ"
    return ", ".join(f"[#{r['number']}]({r['url']}) {r['title']}" for r in rows)


def render(facts, text, text_status, disclosure):
    w, c = facts["window"], facts["counts"]
    dep, blk = facts["deployments"], facts["blocked"]
    lines = [
        f"# CampusService статус-есебі: {w['name']} ({w['start']} — {w['end']})",
        "",
        f"- **Кезең:** {w['start']} 00:00 — {w['end']} 23:59 (UTC{w['tz']}). {w['source']}",
        f"- **Дереккөз:** GitHub REST API, `{facts['repo']}`, сурет {facts['snapshot']['fetched_at']} (UTC).",
        "- **Сандарды кім есептеді:** `pm/status_report.py` (модель емес).",
        "",
        "## Фактілер (скрипт)",
        "",
        "| Көрсеткіш | Мәні | Тізім |",
        "| --- | --- | --- |",
        f"| Жабылған issue | {c['issues_closed']} | {_links(facts['issues_closed'])} |",
        f"| Ашылған issue | {c['issues_opened']} | {_links(facts['issues_opened'])} |",
        f"| Кезең соңында ашық issue | {c['issues_open_at_end']} | {_links(facts['issues_open_at_end'])} |",
        f"| Біріктірілген PR | {c['prs_merged']} | {_links(facts['prs_merged'])} |",
        f"| Ашылған PR | {c['prs_opened']} | {_links(facts['prs_opened'])} |",
        f"| `main`-ға коммит | {c['commits_main']} | "
        + (", ".join(f"`{x['sha']}`" for x in facts["commits_main"][:10]) or "жоқ")
        + (f" және тағы {c['commits_main'] - 10}" if c["commits_main"] > 10 else "") + " |",
        f"| Тақтадағы мәртебе ауысуы (Projects) | {c['project_status_changes']} | "
        + (", ".join(f"[#{x['number']}]({x['url']})" for x in facts["project_status_changes"]) or "жоқ") + " |",
        f"| Deployment | {'дерек жоқ' if dep['value'] is None else dep['value']} | {dep['reason'] or ''} |",
        f"| Бұғатталған (blocked) | {'дерек жоқ' if blk['value'] is None else blk['value']} | {blk['reason'] or _links(blk['items'])} |",
        "",
        "REST API тақтадағы мәртебенің мәнін (қай бағаннан қайда) бермейді: тек ауысу болған уақыт белгілі.",
        "",
        "## Түйін",
        "",
        f"_{text_status}_",
        "",
        text.strip(),
        "",
        "## ЖИ қолдануы туралы",
        "",
        disclosure,
        "",
    ]
    return "\n".join(lines)


# ---------- CLI ----------

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", DEFAULT_REPO))
    c.add_argument("--out", required=True)
    f = sub.add_parser("facts")
    f.add_argument("--snapshot", required=True)
    g = f.add_mutually_exclusive_group(required=True)
    g.add_argument("--sprint")
    g.add_argument("--last-days", type=int)
    f.add_argument("--until", help="--last-days үшін соңғы күн (YYYY-MM-DD)")
    f.add_argument("--out", required=True)
    d = sub.add_parser("draft")
    d.add_argument("--facts", required=True)
    d.add_argument("--prompt", required=True)
    d.add_argument("--model", default=os.environ.get("PM_MODEL", "qwen2.5-3b-instruct-q4km"))
    d.add_argument("--ollama", default=os.environ.get("OLLAMA_URL", "http://localhost:11434"))
    d.add_argument("--out", required=True)
    r = sub.add_parser("render")
    r.add_argument("--facts", required=True)
    r.add_argument("--draft", help="draft командасының JSON нәтижесі")
    r.add_argument("--text", help="тексерілген мәтін файлы")
    r.add_argument("--verified", default="", help="тексеруші және күні, мысалы «жоба иесі, 05.12.2026»")
    r.add_argument("--out", required=True)
    args = p.parse_args(argv)

    if args.cmd == "collect":
        snap = collect(args.repo)
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(snap, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"{args.out}: {len(snap['issues'])} issue, {len(snap['pulls'])} PR, {len(snap['commits_main'])} коммит")
    elif args.cmd == "facts":
        snap = json.loads(Path(args.snapshot).read_text(encoding="utf-8"))
        window, start, end = window_for(args)
        facts = build_facts(snap, window, start, end)
        out = Path(args.out) / f"facts_{window['id']}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(facts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(out, json.dumps(facts["counts"]))
    elif args.cmd == "draft":
        facts = json.loads(Path(args.facts).read_text(encoding="utf-8"))
        template = Path(args.prompt).read_text(encoding="utf-8")
        prompt = template.replace("{facts}", json.dumps(model_facts(facts), ensure_ascii=False, indent=1))
        options = {"temperature": 0, "seed": 42, "num_predict": 400, "num_ctx": 4096}
        data = ollama(prompt, args.model, args.ollama, options)
        version = Path(args.prompt).stem
        record = {
            "window": facts["window"]["id"], "prompt_version": version,
            "prompt_sha256": hashlib.sha256(template.encode()).hexdigest(),
            "model": args.model, "model_digest": model_digest(args.model, args.ollama),
            "ollama_version": None, "options": options, "prompt": prompt, "response": data["response"],
            "wall_seconds": data["wall_seconds"], "eval_count": data.get("eval_count"),
            "prompt_eval_count": data.get("prompt_eval_count"),
            "created_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        }
        try:
            with urllib.request.urlopen(args.ollama.rstrip("/") + "/api/version", timeout=10) as resp:
                record["ollama_version"] = json.load(resp).get("version")
        except urllib.error.URLError:
            pass
        out = Path(args.out) / f"draft_{facts['window']['id']}_{version}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(out, f"{record['wall_seconds']} с")
        print(record["response"])
    elif args.cmd == "render":
        facts = json.loads(Path(args.facts).read_text(encoding="utf-8"))
        if args.text:
            text = Path(args.text).read_text(encoding="utf-8")
            model = "жергілікті модель (Ollama)"
            if args.draft:
                dr = json.loads(Path(args.draft).read_text(encoding="utf-8"))
                model = f"{dr['model']} (Ollama {dr['ollama_version']}, промпт {dr['prompt_version']})"
            status = (f"Черновикті {model} жазды; әр тұжырым фактілермен тексеріліп, мәтін түзетілді. "
                      f"Тексерген: {args.verified or 'көрсетілмеген'}.")
            disclosure = (f"ЖИ құралы: {model}, тек түйін мәтінінің черновигі үшін. Сандар, тізімдер және сілтемелер — "
                          f"`pm/status_report.py` скриптінен. Фактілерді тексерген: {args.verified or 'көрсетілмеген'}. "
                          "Тексеру журналы: `inaccuracy_log.md`.")
        elif args.draft:
            dr = json.loads(Path(args.draft).read_text(encoding="utf-8"))
            text = dr["response"]
            status = "ЧЕРНОВИК: модель жазды, адам әлі тексермеген. Жіберуге болмайды."
            disclosure = (f"Түйінді жергілікті модель жазды: {dr['model']} (Ollama {dr['ollama_version']}), "
                          f"промпт {dr['prompt_version']}. Сандар мен тізімдер — скрипттен. Фактілер әлі тексерілмеген.")
        else:
            text = "Модель қосылмаған: тек фактілер кестесі."
            status = "Модельсіз нұсқа."
            disclosure = "ЖИ қолданылған жоқ: барлық мәтін мен сандар скрипттен."
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render(facts, text, status, disclosure), encoding="utf-8")
        print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
