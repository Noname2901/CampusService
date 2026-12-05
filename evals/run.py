"""ЛЗ-12 прогоны: A ережелер → TF-IDF → (әр модель үшін) B zero-shot, C few-shot, D few-shot + бас тарту.

Қолдану (README, «ЛЗ-12 бағалауын іске қосу»):
    python evals/run.py --out evals/results/<күні> --models qwen2.5-3b-instruct-q4km qwen2.5-7b-instruct-q4km

Модель жауаптары evals/raw/<модель>/<тәсіл>/<id>.json файлына өзгеріссіз сақталады (сұраныс + Ollama жауабы).
Ollama қолжетімсіз болса, модель тәсілдері «не замерено» деп белгіленіп, себебі metrics.json-ға жазылады.
"""
import argparse
import json
import platform
import statistics
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from common import DATASET, EVALS_DIR, LABELS, TRAIN, UNKNOWN, load_jsonl, parse_label
from metrics import acceptance, summarize
import leakage
import rules

PROMPT_VERSION = "v1"
OPTIONS = {"temperature": 0, "seed": 42, "num_predict": 8, "num_ctx": 4096}
PROMPTS = EVALS_DIR / "prompts"
TFIDF_PARAMS = {
    "vectorizer": {"analyzer": "char_wb", "ngram_range": [2, 5], "sublinear_tf": True, "lowercase": True},
    "classifier": {"type": "LogisticRegression", "C": 10.0, "max_iter": 2000, "random_state": 42},
}


def system_prompt(abstain):
    text = (PROMPTS / f"{PROMPT_VERSION}_system.txt").read_text(encoding="utf-8").strip()
    if abstain:
        text += "\n" + (PROMPTS / f"{PROMPT_VERSION}_abstain_rule.txt").read_text(encoding="utf-8").strip()
    return text


def build_messages(text, mode, fewshot):
    messages = [{"role": "system", "content": system_prompt(abstain=mode == "few_shot_abstain")}]
    if mode in ("few_shot", "few_shot_abstain"):
        for example in fewshot:
            messages += [{"role": "user", "content": example["text"]}, {"role": "assistant", "content": example["label"]}]
    messages.append({"role": "user", "content": text})
    return messages


def http_json(url, payload=None, timeout=600):
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read())


def timed(predict, rows):
    preds, latencies = [], []
    for row in rows:
        start = time.perf_counter()
        preds.append(predict(row["text"]))
        latencies.append(time.perf_counter() - start)
    return preds, latencies


def latency_stats(values):
    ordered = sorted(values)
    return {
        "mean_s": statistics.mean(values),
        "p50_s": statistics.median(values),
        "p95_s": ordered[max(0, round(0.95 * len(ordered)) - 1)],
        "max_s": ordered[-1],
    }


def run_tfidf(train_rows, rows):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import StratifiedKFold, cross_val_score
    from sklearn.pipeline import make_pipeline

    vec = dict(TFIDF_PARAMS["vectorizer"], ngram_range=tuple(TFIDF_PARAMS["vectorizer"]["ngram_range"]))
    clf = {k: v for k, v in TFIDF_PARAMS["classifier"].items() if k != "type"}
    texts, labels = [r["text"] for r in train_rows], [r["label"] for r in train_rows]
    cv = cross_val_score(
        make_pipeline(TfidfVectorizer(**vec), LogisticRegression(**clf)),
        texts, labels, cv=StratifiedKFold(5, shuffle=True, random_state=42), scoring="f1_macro",
    )
    model = make_pipeline(TfidfVectorizer(**vec), LogisticRegression(**clf)).fit(texts, labels)
    preds, latencies = timed(lambda t: model.predict([t])[0], rows)
    return preds, latencies, {"train_size": len(texts), "train_cv5_macro_f1_mean": float(cv.mean())}


def run_llm(base, model, mode, rows, fewshot, raw_dir):
    out_dir = raw_dir / model / mode
    out_dir.mkdir(parents=True, exist_ok=True)
    preds, latencies, statuses, tokens = [], [], {}, []
    for row in rows:
        payload = {"model": model, "messages": build_messages(row["text"], mode, fewshot), "stream": False,
                   "options": OPTIONS, "keep_alive": "30m"}
        start = time.perf_counter()
        response = http_json(f"{base}/api/chat", payload)
        elapsed = time.perf_counter() - start
        label, status = parse_label(response["message"]["content"])
        (out_dir / f"{row['id']}.json").write_text(
            json.dumps({"id": row["id"], "request": payload, "response": response, "wall_s": elapsed,
                        "parsed": label, "parse_status": status}, ensure_ascii=False, indent=1),
            encoding="utf-8")
        preds.append(label)
        latencies.append(elapsed)
        statuses[row["id"]] = status
        tokens.append((response.get("prompt_eval_count", 0), response.get("eval_count", 0)))
    extra = {
        "parse_status_counts": {s: list(statuses.values()).count(s) for s in ("ok", "unknown", "out_of_list")},
        "out_of_list_ids": [i for i, s in statuses.items() if s == "out_of_list"],
        "mean_input_tokens": statistics.mean(t[0] for t in tokens),
        "mean_output_tokens": statistics.mean(t[1] for t in tokens),
    }
    return preds, latencies, extra


def sklearn_crosscheck(y_true, y_pred, summary):
    try:
        from sklearn.metrics import accuracy_score, f1_score
    except ImportError:
        return "sklearn жоқ — салыстыру өткізілмеді"
    acc = accuracy_score(y_true, y_pred)
    mf1 = f1_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0)
    assert abs(acc - summary["accuracy"]) < 1e-9 and abs(mf1 - summary["macro_f1"]) < 1e-9, (acc, mf1)
    return "ok"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--models", nargs="*", default=["qwen2.5-3b-instruct-q4km"])
    parser.add_argument("--ollama", default="http://localhost:11434")
    args = parser.parse_args()

    problems, _ = leakage.check()
    if problems:
        sys.exit("Утечка табылды, прогон тоқтатылды: " + "; ".join(problems))

    out = (EVALS_DIR.parent / args.out).resolve() if not args.out.startswith("/") else __import__("pathlib").Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rows, train_rows = load_jsonl(DATASET), load_jsonl(TRAIN)
    fewshot = [r for r in train_rows if r.get("fewshot")]
    y_true = [r["label"] for r in rows]
    info = {
        "started_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dataset": {"file": "evals/dataset.jsonl", "n": len(rows), "hard": sum(r["hard"] for r in rows)},
        "train": {"file": "evals/train.jsonl", "n": len(train_rows), "fewshot_ids": [r["id"] for r in fewshot]},
        "host": {"platform": platform.platform(), "python": platform.python_version()},
        "rules_version": rules.RULES_VERSION, "prompt_version": PROMPT_VERSION, "options": OPTIONS,
        "tfidf": TFIDF_PARAMS, "models": {}, "not_measured": {},
    }
    approaches = {}

    def record(name, preds, latencies, extra=None):
        summary = summarize(y_true, preds)
        summary["latency"] = latency_stats(latencies)
        summary["sklearn_crosscheck"] = sklearn_crosscheck(y_true, preds, summary)
        summary.update(extra or {})
        approaches[name] = summary
        with open(out / f"predictions_{name}.jsonl", "w", encoding="utf-8") as f:
            for row, pred, lat in zip(rows, preds, latencies):
                f.write(json.dumps({"id": row["id"], "label": row["label"], "pred": pred, "latency_s": lat},
                                   ensure_ascii=False) + "\n")
        print(f"{name}: accuracy {summary['accuracy']:.3f}, macro-F1 {summary['macro_f1']:.3f}, "
              f"coverage {summary['coverage']:.2f}, mean {summary['latency']['mean_s']:.3f} s", flush=True)

    record("A_rules", *timed(rules.predict, rows))  # 1. Базалық шешім — бірінші

    try:
        import sklearn

        info["tfidf"]["sklearn_version"] = sklearn.__version__
        preds, lat, extra = run_tfidf(train_rows, rows)
        record("tfidf", preds, lat, extra)
    except ImportError as error:
        info["not_measured"]["tfidf"] = f"scikit-learn орнатылмаған: {error}"

    try:
        version = http_json(f"{args.ollama}/api/version")["version"]
        tags = {m["name"]: m for m in http_json(f"{args.ollama}/api/tags")["models"]}
        info["ollama_version"] = version
    except (urllib.error.URLError, OSError) as error:
        for model in args.models:
            info["not_measured"][model] = f"Ollama қолжетімсіз ({args.ollama}): {error}"
        tags = {}
    for model in args.models:
        meta = tags.get(model) or tags.get(f"{model}:latest")
        if not meta:
            info["not_measured"].setdefault(model, "модель Ollama-да жоқ")
            continue
        show = http_json(f"{args.ollama}/api/show", {"model": model})
        warm = http_json(f"{args.ollama}/api/chat", {"model": model, "stream": False, "keep_alive": "30m",
                         "messages": [{"role": "user", "content": "ok"}], "options": OPTIONS})
        info["models"][model] = {"digest": meta["digest"], "size": meta["size"], "details": show.get("details"),
                                 "modelfile_from": show.get("modelfile", "").split("\n")[0:0] or None,
                                 "warmup_load_s": warm.get("load_duration", 0) / 1e9}
        for mode, code in (("zero_shot", "B"), ("few_shot", "C"), ("few_shot_abstain", "D")):
            preds, lat, extra = run_llm(args.ollama, model, mode, rows, fewshot, EVALS_DIR / "raw")
            record(f"{code}_{mode}__{model}", preds, lat, extra)

    for name, summary in approaches.items():
        if name not in ("A_rules", "tfidf"):
            summary["acceptance_vs_rules"] = acceptance(summary, approaches["A_rules"])
    info["finished_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (out / "metrics.json").write_text(json.dumps({"run": info, "approaches": approaches}, ensure_ascii=False, indent=1),
                                      encoding="utf-8")
    import report

    report.write(out)


if __name__ == "__main__":
    main()
