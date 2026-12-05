"""Утечканы тексеру: eval-жиынтықтағы мысалдар TF-IDF оқыту жиынына және few-shot промптқа түспеуі керек.

Тексерістер (тек стандартты кітапхана):
1. `id` қиылыспайды;
2. нормаланған мәтін бойынша дәл қайталау жоқ;
3. символдық 3-грамдар бойынша Жаккар ұқсастығы әр жұпта < MAX_SIMILARITY (жақын перифраз жоқ);
4. few-shot мысалдары тек train.jsonl-дан.

Іске қосу: `python3 evals/leakage.py` (қате болса, шығу коды 1).
"""
import sys

from common import DATASET, TRAIN, load_jsonl, normalize_text

MAX_SIMILARITY = 0.5


def trigrams(text):
    text = f" {normalize_text(text)} "
    return {text[i : i + 3] for i in range(len(text) - 2)}


def jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


def check(eval_rows=None, train_rows=None):
    eval_rows = eval_rows if eval_rows is not None else load_jsonl(DATASET)
    train_rows = train_rows if train_rows is not None else load_jsonl(TRAIN)
    problems = []
    shared_ids = {r["id"] for r in eval_rows} & {r["id"] for r in train_rows}
    if shared_ids:
        problems.append(f"ортақ id: {sorted(shared_ids)}")
    train_norm = {normalize_text(r["text"]): r["id"] for r in train_rows}
    closest = []
    train_grams = [(r["id"], trigrams(r["text"])) for r in train_rows]
    for row in eval_rows:
        norm = normalize_text(row["text"])
        if norm in train_norm:
            problems.append(f"{row['id']} мәтіні train {train_norm[norm]}-мен бірдей")
        grams = trigrams(row["text"])
        best_id, best = max(((tid, jaccard(grams, g)) for tid, g in train_grams), key=lambda x: x[1])
        closest.append((row["id"], best_id, best))
        if best >= MAX_SIMILARITY:
            problems.append(f"{row['id']} train {best_id}-ге тым ұқсас (Jaccard {best:.2f})")
    fewshot = [r for r in train_rows if r.get("fewshot")]
    if len(fewshot) != 6 or {r["label"] for r in fewshot} != {r["label"] for r in train_rows}:
        problems.append("few-shot: әр санатқа дәл бір мысал болуы керек")
    return problems, sorted(closest, key=lambda x: -x[2])


if __name__ == "__main__":
    problems, closest = check()
    print("Ең ұқсас 5 жұп (eval → train, Jaccard, символдық 3-грамдар):")
    for eid, tid, score in closest[:5]:
        print(f"  {eid} → {tid}: {score:.2f}")
    if problems:
        print("УТЕЧКА / ҚАТЕ:", *problems, sep="\n  ")
        sys.exit(1)
    print(f"OK: id қиылысы жоқ, дәл қайталау жоқ, барлық жұпта Jaccard < {MAX_SIMILARITY}, few-shot тек train-нан.")
