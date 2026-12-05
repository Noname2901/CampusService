"""Екі адамның тәуелсіз белгілеуін салыстыру (план, 4-бөлім).

labels_a.csv және labels_b.csv: `label` бағанына алты кодтың бірі (computer, projector, network, audio, printer,
other). Белгілеушілер бір-бірінің файлын және dataset.jsonl-дағы `label`-ді көрмейді.

Қолдану: python evals/agreement.py  → сәйкестік саны, Коэн каппасы, даулы жолдар (оларды IT маманы шешеді).
"""
import csv
import sys

from common import EVALS_DIR, LABELS


def read(name):
    with open(EVALS_DIR / name, encoding="utf-8") as f:
        return {row["id"]: row["label"].strip() for row in csv.DictReader(f)}


def kappa(a, b):
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b)) / n
    expected = sum((a.count(c) / n) * (b.count(c) / n) for c in LABELS)
    return (observed - expected) / (1 - expected) if expected < 1 else 1.0


def main():
    a, b = read("labels_a.csv"), read("labels_b.csv")
    filled = [i for i in a if a[i] and b.get(i)]
    if not filled:
        print("Белгілеу әлі жүргізілмеген: labels_a.csv және labels_b.csv бос.")
        return 0
    bad = [i for i in filled if a[i] not in LABELS or b[i] not in LABELS]
    if bad:
        print("Белгісіз код:", bad)
        return 1
    la, lb = [a[i] for i in filled], [b[i] for i in filled]
    same = sum(x == y for x, y in zip(la, lb))
    print(f"Белгіленген: {len(filled)}/{len(a)}; сәйкес: {same}; Коэн каппасы: {kappa(la, lb):.2f}")
    for i in filled:
        if a[i] != b[i]:
            print(f"  даулы {i}: A={a[i]}, B={b[i]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
