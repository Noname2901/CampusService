"""ЛЗ-12 eval үшін ортақ тұрақтылар мен көмекші функциялар (тек стандартты кітапхана)."""
import json
import re
from pathlib import Path

EVALS_DIR = Path(__file__).resolve().parent
DATASET = EVALS_DIR / "dataset.jsonl"  # отложенный eval-набор: тек бағалауға
TRAIN = EVALS_DIR / "train.jsonl"  # TF-IDF оқыту және few-shot мысалдары; eval-мен қиылыспайды

# CS-03 «ақау түрі» анықтамалығымен бірдей кодтар (src/campus/seed.py, CATEGORIES).
LABELS = ["computer", "projector", "network", "audio", "printer", "other"]
UNKNOWN = "unknown"  # ұсыныс берілмеді («белгісіз» / бас тарту / тізімнен тыс жауап)


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def normalize_text(text):
    """Утечканы тексеру үшін: кіші әріп, тыныс белгілерісіз, бір бос орын."""
    text = text.lower().replace("ё", "е")
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())


def parse_label(raw):
    """Модель жауабын санат кодына айналдырады. Қайтарады: (label, status).

    status: "ok" — дәл код; "unknown" — модель өзі бас тартты; "out_of_list" — тізімнен тыс жауап
    (план, 5-бөлім: «белгісіз» деп саналады және бөлек көрсетіледі).
    """
    cleaned = raw.strip().strip("`'\"«».:;!").strip().lower()
    if cleaned in LABELS:
        return cleaned, "ok"
    if cleaned in (UNKNOWN, "белгісіз", "неизвестно"):
        return UNKNOWN, "unknown"
    first = re.split(r"[\s,.;:!]+", cleaned, maxsplit=1)[0] if cleaned else ""
    if first in LABELS:
        return first, "ok"
    if first == UNKNOWN:
        return UNKNOWN, "unknown"
    return UNKNOWN, "out_of_list"
