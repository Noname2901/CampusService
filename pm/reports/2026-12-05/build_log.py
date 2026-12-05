"""inaccuracy_log.csv және inaccuracy_log.md жинау (журналдар + verify.py нәтижесі).

    python3 pm/reports/2026-12-05/build_log.py
"""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent.parent)]
import journal_archive  # noqa: E402
import journal_drafts  # noqa: E402
import verify  # noqa: E402


def load(rel):
    return json.loads((HERE / rel).read_text(encoding="utf-8"))


def main():
    rows, stats = [], []
    for i, (draft, written, actual, kind, fix) in enumerate(journal_drafts.ERRORS, 1):
        d = load(draft)
        model = "Qwen2.5-7B" if "7b" in d["model"] else "Qwen2.5-3B"
        rows.append([f"M{i:02d}", f"{draft} ({model}, {d['prompt_version']}, {d['window']})", written,
                     f"facts_{d['window']}.json", actual, "қате", kind, fix])
    per = defaultdict(lambda: defaultdict(int))
    for draft, claims, correct, usable, comment in journal_drafts.DRAFTS:
        d = load(draft)
        facts = load(f"facts_{d['window']}.json")
        auto = verify.check(facts, d["response"])
        meaning = sum(1 for e in journal_drafts.ERRORS if e[0] == draft and e[3] == "мағыналық")
        assert claims - correct == meaning, (draft, claims, correct, meaning)
        model = "Qwen2.5-7B" if "7b" in d["model"] else "Qwen2.5-3B"
        stats.append((draft, model, d["prompt_version"], d["window"], claims, meaning,
                      sum(1 for e in journal_drafts.ERRORS if e[0] == draft and e[3] != "мағыналық"),
                      len([a for a in auto if a[0] == "meaning"]), usable, d["wall_seconds"], comment))
        key = (model, d["prompt_version"])
        per[key]["claims"] += claims
        per[key]["meaning"] += meaning
        per[key]["other"] += stats[-1][6]
        per[key]["seconds"] += d["wall_seconds"]
    with open(HERE / "inaccuracy_log.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "artefact", "claim", "checked_against", "actual", "verdict", "error_type", "fix"])
        w.writerows(list(journal_archive.ROWS) + rows)

    md = ["# Тексеру журналы (ЛЗ13, 05.12.2026)", "",
          "Тексерген: Claude Code (сплошной, әр тұжырым). Жоба иесі әлі қарамаған. "
          "Машинаға арналған нұсқасы: [inaccuracy_log.csv](inaccuracy_log.csv). Қайта жинау: `python3 pm/reports/2026-12-05/build_log.py`.", "",
          "Қате түрлері: **мағыналық** — сан, күн, нөмір, себеп, келісім ойдан шығарылған немесе бұрмаланған; "
          "нақты дерек бар кезде «дерек жоқ». **Стилистикалық** — мағынасыз сөйлем, бағалау сөзі. **Формат** — құрылым, көлем, үзілу.", "",
          "## 1. Модель черновиктері: жиынтық", "",
          "| Модель | Промпт | Тұжырым | Мағыналық қате | Үлесі | Басқа қате | Генерация, с (3 черновик) |",
          "| --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for (model, ver), s in sorted(per.items()):
        md.append(f"| {model} | {ver} | {s['claims']} | {s['meaning']} | {s['meaning'] / s['claims']:.0%} | {s['other']} | {s['seconds']:.0f} |")
    md += ["", "Түзетусіз жіберуге болатын черновик: **0 / 12**.", "",
           "| Черновик | Модель | Промпт | Кезең | Тұжырым | Мағыналық | Басқа | verify.py (meaning) | Генерация, с | Түсініктеме |",
           "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |"]
    for s in stats:
        md.append(f"| [{Path(s[0]).name}]({s[0]}) | {s[1]} | {s[2]} | {s[3]} | {s[4]} | {s[5]} | {s[6]} | {s[7]} | {s[9]:.0f} | {s[10]} |")
    md += ["", "## 2. Табылған қателер", "", "| ID | Черновик | Модель жазды | Шын мәні | Түрі | Түзету |", "| --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        md.append(f"| {r[0]} | {r[1]} | {r[2]} | {r[4]} | {r[6]} | {r[7]} |")
    md += ["", "## 3. Архивтегі есептер және Word-есеп (ЛЗ13)", "",
           "Тексерілді: `pm/legacy/archive/status-*.txt`, `metrics.xlsx` және Word-есептің тұжырымдары — архивпен, GitHub API суретімен ([github_snapshot.json](github_snapshot.json)) және репозиторийдегі ЛЗ9 файлдарымен.", "",
           "| ID | Артефакт | Тұжырым | Нақтысы | Қорытынды | Түрі | Түзету |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in journal_archive.ROWS:
        md.append(f"| {r[0]} | {r[1]} | {r[2]} | {r[4]} | {r[5]} | {r[6]} | {r[7]} |")
    (HERE / "inaccuracy_log.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    for (model, ver), s in sorted(per.items()):
        print(model, ver, dict(s))


if __name__ == "__main__":
    main()
