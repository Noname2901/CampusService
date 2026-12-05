"""Метрикалар (тек стандартты кітапхана, CI-да тексеріледі; run.py scikit-learn-мен салыстырады).

Ережелер (docs/ai/bagdar-lz12-plan.md, 5-бөлім):
- «unknown» (ұсыныс жоқ) дұрыс емес деп саналады: accuracy-ді және тиісті санаттың recall-ын төмендетеді;
- macro-F1 — алты санат бойынша F1-дің арифметикалық ортасы (unknown санат ретінде есептелмейді);
- precision санат бойынша: осы санатты ұсынған жағдайлардың ішінде дұрысының үлесі (unknown ұсыныс емес);
- қамту (coverage) — ұсыныс берілген мысалдардың үлесі; ұсыныс дәлдігі — дұрыс ұсыныстар / берілген ұсыныстар.
"""
from common import LABELS, UNKNOWN


def _div(a, b):
    return a / b if b else 0.0


def per_class(y_true, y_pred, labels=LABELS):
    rows = {}
    for label in labels:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == label and p == label)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != label and p == label)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == label and p != label)
        precision, recall = _div(tp, tp + fp), _div(tp, tp + fn)
        f1 = _div(2 * precision * recall, precision + recall)
        rows[label] = {"precision": precision, "recall": recall, "f1": f1, "support": tp + fn}
    return rows


def confusion(y_true, y_pred, labels=LABELS):
    """Жолдар — эталон, бағандар — болжам (+ unknown)."""
    columns = list(labels) + [UNKNOWN]
    matrix = {t: {p: 0 for p in columns} for t in labels}
    for t, p in zip(y_true, y_pred):
        matrix[t][p if p in columns else UNKNOWN] += 1
    return matrix


def summarize(y_true, y_pred, labels=LABELS):
    assert len(y_true) == len(y_pred) and y_true
    n = len(y_true)
    correct = sum(1 for t, p in zip(y_true, y_pred) if t == p)
    issued = sum(1 for p in y_pred if p != UNKNOWN)
    classes = per_class(y_true, y_pred, labels)
    return {
        "n": n,
        "accuracy": correct / n,
        "macro_f1": sum(c["f1"] for c in classes.values()) / len(labels),
        "coverage": issued / n,
        "suggestion_precision": _div(correct, issued),
        "issued": issued,
        "correct": correct,
        "per_class": classes,
        "confusion": confusion(y_true, y_pred, labels),
    }


def acceptance(model_summary, baseline_summary, threshold=0.80):
    """Қабылдау критерийі (план, 1-бөлім): macro-F1 ≥ 0,80 ЖӘНЕ әр санатта F1 ≥ ережелер F1."""
    worse = [
        label
        for label in LABELS
        if model_summary["per_class"][label]["f1"] < baseline_summary["per_class"][label]["f1"] - 1e-9
    ]
    return {
        "macro_f1_ok": model_summary["macro_f1"] >= threshold,
        "classes_worse_than_rules": worse,
        "accepted": model_summary["macro_f1"] >= threshold and not worse,
    }
