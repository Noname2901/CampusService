"""A тәсілі: AI-сыз базалық шешім — кілт сөздер ережелері (kk/ru/en), нұсқа v1.

Ережелер 3-бөлімдегі санат анықтамалары бойынша жазылды (docs/ai/bagdar-lz12-plan.md) және бірінші прогонға
дейін бекітілді; прогон нәтижесі бойынша өзгертілмейді. Өзгертілсе — RULES_VERSION көтеріліп, барлық тәсіл қайта
прогондалады. Ескерту: ережелер мен eval-жиынтықты бір автор жазды, сондықтан ережелердің eval-ға бейімделу қаупі бар.

Алгоритм: әр санат бойынша сәйкес келген ережелер саналады; ең көп ұпай жинаған санат таңдалады; тең болса —
PRIORITY ретімен; сәйкестік жоқ болса — "unknown".
"""
import re

from common import LABELS, UNKNOWN

RULES_VERSION = "v1"

# (санат, регулярлы өрнек) — 19 ереже.
RULES = [
    ("printer", r"принтер|printer|\bмфу\b|копир|copier"),
    ("printer", r"сканер|scanner"),
    ("printer", r"тонер|toner|картридж|cartridge|paper jam|қағаз кептел|басып шығар|печат"),
    ("projector", r"проектор|projector"),
    ("projector", r"интерактив|interactive|whiteboard|\bтақта"),
    ("projector", r"\bhdmi\b|vga"),
    ("audio", r"микрофон|microphone|\bmic\b"),
    ("audio", r"колонк|speaker|акустик|күшейткіш|усилител|микшер"),
    ("audio", r"дыбыс|\bзвук|\bsound"),
    ("network", r"wi-?fi|вай-?фай|eduroam"),
    ("network", r"интернет|internet|\bvpn\b|роутер|router"),
    ("network", r"\bжелі|\bсеть|\bсети\b|сетев|network"),
    ("computer", r"компьютер|computer|\bкомп\b|\bпк\b|\bpc\b|ноутбук|laptop|системный блок"),
    ("computer", r"монитор|monitor|тышқан|\bмыш|mouse|пернетақта|клавиатур|keyboard"),
    ("computer", r"windows|word|excel|бағдарлама|программ|software|установ|орнат|blue screen"),
    ("other", r"розетк|socket|удлинител"),
    ("other", r"жарық|\bсвет|лампа|light"),
    ("other", r"кондиционер|air condition|жылыту|отоплен|heating"),
    ("other", r"есік|двер|door|терезе|\bокн|window|стул|орындық|парта|chair|потол"),
]
PRIORITY = ["printer", "projector", "audio", "network", "other", "computer"]
_COMPILED = [(label, re.compile(pattern, re.IGNORECASE)) for label, pattern in RULES]
assert {label for label, _ in RULES} == set(LABELS)


def predict(text):
    scores = {label: 0 for label in LABELS}
    for label, pattern in _COMPILED:
        if pattern.search(text):
            scores[label] += 1
    best = max(scores.values())
    if best == 0:
        return UNKNOWN
    return next(label for label in PRIORITY if scores[label] == best)
