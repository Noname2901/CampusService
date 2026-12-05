#!/usr/bin/env python3
"""ЛЗ13: таза уақыт үнемін есептеу (тек нақты хронометраж бойынша).

Таза үнем = медиана(қолмен) − медиана(генерация + тексеру + түзету).
Өтелу мерзімі = әзірлеу минуты / апталық таза үнем.

Кіріс: pm/timing_log.csv (pm/timing_protocol.md бойынша толтырылады).
Қолмен кемінде 3 және автоматтандырумен кемінде 3 жазба болмаса, нәтиже — «не измерена».

    python3 pm/savings.py [--log pm/timing_log.csv] [--dev-minutes N] [--per-week 1]
"""
import argparse
import csv
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MIN_RUNS = 3


def load(path):
    with open(path, encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if (r.get("mode") or "").strip()]
    manual = [float(r["manual_min"]) for r in rows if r["mode"] == "manual" and r["manual_min"]]
    auto = []
    for r in rows:
        if r["mode"] == "auto" and r["generation_min"] and r["review_min"] and r["edit_min"]:
            auto.append(float(r["generation_min"]) + float(r["review_min"]) + float(r["edit_min"]))
    return manual, auto


def compute(manual, auto, dev_minutes=None, per_week=1.0):
    if len(manual) < MIN_RUNS or len(auto) < MIN_RUNS:
        return {"status": "не измерена", "manual_runs": len(manual), "auto_runs": len(auto),
                "reason": f"кемінде {MIN_RUNS} қолмен және {MIN_RUNS} автоматты өлшеу керек"}
    m, a = statistics.median(manual), statistics.median(auto)
    net = m - a
    result = {"status": "өлшенді", "manual_runs": len(manual), "auto_runs": len(auto), "manual_median_min": m,
              "auto_median_min": a, "net_min_per_report": round(net, 1),
              "net_min_per_week": round(net * per_week, 1)}
    if dev_minutes is not None:
        result["payback_weeks"] = round(dev_minutes / (net * per_week), 1) if net > 0 else None
        result["payback_note"] = "таза үнем жоқ — өтелмейді" if net <= 0 else ""
    return result


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--log", default=str(ROOT / "timing_log.csv"))
    p.add_argument("--dev-minutes", type=float, help="автоматтандыруды әзірлеуге кеткен минут (иесі толтырады)")
    p.add_argument("--per-week", type=float, default=1.0, help="аптасына есеп саны")
    args = p.parse_args(argv)
    manual, auto = load(args.log)
    for key, value in compute(manual, auto, args.dev_minutes, args.per_week).items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
