#!/usr/bin/env python3
"""ЛЗ14: WSJF кестесі (pm/portfolio/initiatives.json → docs/pm/wsjf.md, docs/pm/wsjf.csv).

WSJF = CoD / көлем, CoD = пайдаланушы құндылығы + шұғылдық + тәуекелді азайту (Фибоначчи шкаласы).
Бағалар — сараптамалық допущение; скрипт тек арифметика мен сұрыптауды жасайды.

    python3 pm/wsjf.py          # файлдарды қайта жасау
    python3 pm/wsjf.py --check  # репозиторийдегі файлдар сәйкес пе
"""
import argparse
import csv
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "pm" / "portfolio" / "initiatives.json"
OUT_MD = ROOT / "docs" / "pm" / "wsjf.md"
OUT_CSV = ROOT / "docs" / "pm" / "wsjf.csv"
FIB = {1, 2, 3, 5, 8, 13}


def score(s):
    for key in ("value", "urgency", "risk", "size"):
        if s[key] not in FIB:
            raise ValueError(f"{key}={s[key]} Фибоначчи шкаласында жоқ")
    cod = s["value"] + s["urgency"] + s["risk"]
    return cod, round(cod / s["size"], 2)


def ranked(items, key):
    rows = []
    for it in items:
        if it[key] is None:
            continue
        cod, wsjf = score(it[key])
        rows.append((it, cod, wsjf))
    rows.sort(key=lambda r: (-r[2], -r[1], r[0]["id"]))
    return [(i + 1, *r) for i, r in enumerate(rows)]


def link(target):
    if target.startswith("http"):
        num = target.rstrip("/").split("/")[-1]
        return f"[#{num}]({target})"
    path, _, anchor = target.partition("#")
    return f"[{Path(path).name}](../../{path}{'#' + anchor if anchor else ''})"


def fmt(x):
    return f"{x:.2f}".replace(".", ",")


def build(data):
    now = ranked(data["initiatives"], "now")
    word = {it["id"]: (it["word"]["rank"], *score(it["word"])) for it in data["initiatives"] if it["word"]}
    wip = data["wip_limit"]
    md = [
        "# WSJF: CampusService портфелі",
        "",
        f"Күйі: {data['as_of']}. Жасаған: `python3 pm/wsjf.py` (дереккөз: [initiatives.json](../../pm/portfolio/initiatives.json)).",
        "",
        f"**Шкала мен бағалар:** {data['scale']}",
        "",
        "WSJF = CoD / көлем; CoD = құндылық + шұғылдық + тәуекелді азайту.",
        "",
        "| Ранг | Бастама | Құнд. | Шұғ. | Тәуек. | CoD | Көлем | WSJF | Word-есеп (02.12): ранг / WSJF | Күйі |",
        "| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |",
    ]
    for rank, it, cod, w in now:
        s = it["now"]
        old = word.get(it["id"])
        old_txt = f"{old[0]} / {fmt(old[2])}" if old else "жоқ (жаңа)"
        mark = " **(іске алынады)**" if rank <= wip else ""
        md.append(f"| {rank} | {it['name']}{mark} | {s['value']} | {s['urgency']} | {s['risk']} | {cod} | {s['size']} | {fmt(w)} | {old_txt} | "
                  + it["status"] + " " + ", ".join(link(e) for e in it["evidence"]) + " |")
    md += ["", f"**Портфельдік WIP лимиті: {wip}.** {data['wip_reason']}", "",
           "## Бағалардың түсіндірмесі", ""]
    for rank, it, cod, w in now:
        line = f"- **{it['id']} {it['name']}** — {it['why']}"
        if it["changed"]:
            line += f" _02.12-ден бері өзгергені:_ {it['changed']}"
        md.append(line)
    md += ["", "Word-есептегі «Телефондағы өтінім формасы» мен «Маманға кезек сүзгісі» орындалғандықтан тізімнен шықты; "
           "олардың орнына ашық backlog-тағы CS-16 (#28) және CS-15 (#27) қосылды. Бұрынғы бағалар өзгертілген жерде себебі — "
           "02.12-ден кейінгі нақты күй, қалаған нәтижеге жету емес.", ""]
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["rank", "id", "initiative", "value", "urgency", "risk_reduction", "cod", "size", "wsjf",
                "word_rank", "word_value", "word_urgency", "word_risk", "word_size"])
    for rank, it, cod, wsjf in now:
        s, o = it["now"], it["word"] or {}
        w.writerow([rank, it["id"], it["name"], s["value"], s["urgency"], s["risk"], cod, s["size"], wsjf,
                    o.get("rank", ""), o.get("value", ""), o.get("urgency", ""), o.get("risk", ""), o.get("size", "")])
    return "\n".join(md), buf.getvalue()


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    args = p.parse_args(argv)
    md, csv_text = build(json.loads(SRC.read_text(encoding="utf-8")))
    if args.check:
        ok = OUT_MD.read_text(encoding="utf-8") == md and OUT_CSV.read_text(encoding="utf-8") == csv_text
        print("сәйкес" if ok else "сәйкес емес: python3 pm/wsjf.py іске қосыңыз")
        return 0 if ok else 1
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text(md, encoding="utf-8")
    OUT_CSV.write_text(csv_text, encoding="utf-8")
    print(OUT_MD, OUT_CSV)
    return 0


if __name__ == "__main__":
    sys.exit(main())
