"""metrics.json → metrics.md (автоматты кестелер). Талдау мәтіні — evals/results.md, қолмен."""
import json
import sys
from pathlib import Path

from common import DATASET, LABELS, UNKNOWN, load_jsonl

NAMES = {
    "A_rules": "A. Кілт сөздер ережелері",
    "tfidf": "TF-IDF + логистикалық регрессия",
    "B_zero_shot": "B. Zero-shot",
    "C_few_shot": "C. Few-shot",
    "D_few_shot_abstain": "D. Few-shot + бас тарту",
}


def title(name):
    base, _, model = name.partition("__")
    return NAMES.get(base, base) + (f" — `{model}`" if model else "")


def pct(x):
    return f"{100 * x:.1f}%"


def num(x):
    return f"{x:.2f}"


def write(out):
    out = Path(out)
    data = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
    run, approaches = data["run"], data["approaches"]
    texts = {r["id"]: r for r in load_jsonl(DATASET)}
    lines = [f"# Метрикалар: {run['started_utc']} (UTC)", "",
             "Автоматты түрде `evals/report.py` жасады. Талдау және түсіндірме: [../../results.md](../../results.md).", "",
             f"Eval: {run['dataset']['n']} мысал (күрделі: {run['dataset']['hard']}); TF-IDF оқыту: "
             f"{run['train']['n']} мысал; few-shot: {', '.join(run['train']['fewshot_ids'])}.", "",
             "## Жиынтық", "",
             "| Тәсіл | Accuracy | Macro-F1 | Ұсыныс үлесі (coverage) | Ұсыныс дәлдігі | Уақыт: орташа / p95 | Қабылдау критерийі |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for name, s in approaches.items():
        acc = s.get("acceptance_vs_rules")
        verdict = "—" if acc is None else ("**өтті**" if acc["accepted"] else "өтпеді: " + "; ".join(
            filter(None, ["macro-F1 < 0,80" if not acc["macro_f1_ok"] else "",
                          ("ережелерден төмен: " + ", ".join(acc["classes_worse_than_rules"])) if acc["classes_worse_than_rules"] else ""])))
        lat = s["latency"]
        speed = f"{lat['mean_s'] * 1000:.2f} мс / {lat['p95_s'] * 1000:.2f} мс" if lat["mean_s"] < 0.1 else f"{lat['mean_s']:.2f} с / {lat['p95_s']:.2f} с"
        lines.append(f"| {title(name)} | {pct(s['accuracy'])} ({s['correct']}/{s['n']}) | {num(s['macro_f1'])} | "
                     f"{pct(s['coverage'])} | {pct(s['suggestion_precision'])} | {speed} | {verdict} |")
    if run.get("not_measured"):
        lines += ["", "**Не замерено:**", ""] + [f"- `{k}`: {v}" for k, v in run["not_measured"].items()]

    lines += ["", "## Санаттар бойынша F1", "", "| Тәсіл | " + " | ".join(LABELS) + " |",
              "| --- |" + " --- |" * len(LABELS)]
    for name, s in approaches.items():
        lines.append(f"| {title(name)} | " + " | ".join(num(s["per_class"][l]["f1"]) for l in LABELS) + " |")

    for name, s in approaches.items():
        lines += ["", f"## {title(name)}", "", "| Санат | Precision | Recall | F1 | Мысал саны |", "| --- | --- | --- | --- | --- |"]
        for label in LABELS:
            c = s["per_class"][label]
            lines.append(f"| {label} | {num(c['precision'])} | {num(c['recall'])} | {num(c['f1'])} | {c['support']} |")
        cols = LABELS + [UNKNOWN]
        lines += ["", "Confusion matrix (жол — эталон, баған — болжам):", "",
                  "| эталон \\ болжам | " + " | ".join(cols) + " |", "| --- |" + " --- |" * len(cols)]
        for t in LABELS:
            lines.append(f"| **{t}** | " + " | ".join(str(s["confusion"][t][p]) or "" for p in cols) + " |")
        extra = [f"{k}: `{s[k]}`" for k in ("parse_status_counts", "out_of_list_ids", "train_cv5_macro_f1_mean",
                                           "mean_input_tokens", "mean_output_tokens") if k in s]
        if extra:
            lines += ["", "Қосымша: " + "; ".join(extra)]
        preds = [json.loads(l) for l in (out / f"predictions_{name}.jsonl").read_text(encoding="utf-8").splitlines()]
        wrong = [p for p in preds if p["pred"] != p["label"]]
        lines += ["", f"Қателер ({len(wrong)}):", ""]
        if wrong:
            lines += ["| id | Мәтін | Эталон | Болжам | Күрделі |", "| --- | --- | --- | --- | --- |"]
            for p in wrong:
                r = texts[p["id"]]
                lines.append(f"| {p['id']} | {r['text']} | {p['label']} | {p['pred']} | {r['hard_type'] or ''} |")
    (out / "metrics.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"→ {out / 'metrics.md'}")


if __name__ == "__main__":
    write(sys.argv[1])
