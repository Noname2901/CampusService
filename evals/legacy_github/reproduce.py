"""Ескі прогонды (иесінің Word есебі, 02.12.2026) өзгеріссіз `archive/bagdar.py` арқылы қайта орындау.

`archive/bagdar.py` өз қасындағы `issues.json`-ды оқиды және `evaluation.json`, `examples.jsonl`-ды қайта жазады.
Сондықтан ол уақытша каталогта іске қосылады: `issues.json` = `archive/examples.jsonl` (екеуі архивте бірдей),
`archive/` ішіндегі файлдар өзгермейді.

Қолдану:
    python evals/legacy_github/reproduce.py                      # A ережелер, T TF-IDF (офлайн)
    python evals/legacy_github/reproduce.py --ollama --model qwen2.5-3b-instruct-q4km
    python evals/legacy_github/reproduce.py --newset                   # ескі A/T жаңа kk/ru/en жиынында
Нәтиже: results/evaluation_<атау>.json (+ Ollama болса, results/ollama_raw_<атау>.jsonl) және архивпен салыстыру.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE / "archive"
RESULTS = HERE / "results"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ollama", action="store_true")
    parser.add_argument("--model", default="qwen2.5:3b")
    parser.add_argument("--newset", action="store_true",
                        help="ескі A/T-ны өзгеріссіз жаңа kk/ru/en жиынында (evals/dataset.jsonl) іске қосу")
    args = parser.parse_args()
    RESULTS.mkdir(exist_ok=True)
    name = f"ollama_{args.model.replace(':', '_')}" if args.ollama else "offline"
    if args.newset:
        name = "newset_" + name
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        shutil.copy(ARCHIVE / "bagdar.py", tmp / "bagdar.py")
        source = HERE.parent / "dataset.jsonl" if args.newset else ARCHIVE / "examples.jsonl"
        rows = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines() if line]
        if args.newset:  # bagdar.py пішіміне: title = мәтін, url = id, group = эталон
            rows = [{"title": r["text"], "url": r["id"], "group": r["label"]} for r in rows]
        (tmp / "issues.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        cmd = [sys.executable, "bagdar.py"] + (["--ollama"] if args.ollama else [])
        subprocess.run(cmd, cwd=tmp, check=True, env=dict(os.environ, MODEL=args.model))
        new = json.loads((tmp / "evaluation.json").read_text())
        shutil.copy(tmp / "evaluation.json", RESULTS / f"evaluation_{name}.json")
        if args.ollama:
            shutil.copy(tmp / "ollama_raw.jsonl", RESULTS / f"ollama_raw_{name}.jsonl")
    old = json.loads((ARCHIVE / "evaluation.json").read_text())
    for key in ("A", "T") if not args.newset else ():
        same = new["pred"][key] == old["pred"][key] and new["metrics"][key] == old["metrics"][key]
        print(f"{key}: архивтегі evaluation.json-мен {'бірдей' if same else 'АЙЫРМАШЫЛЫҚ БАР'}")
    for key, m in new["metrics"].items():
        print(f"{key}: {m['correct']}/{len(new['pred'][key])}, accuracy {m['accuracy']:.4f}, macro-F1 {m['macro']:.4f}")


if __name__ == "__main__":
    main()
