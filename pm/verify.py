#!/usr/bin/env python3
"""ЛЗ13: черновикті фактілермен автоматты салыстыру (адам тексеруінің алдындағы сүзгі).

Автоматты тексеру тек айқын белгілерді табады; ол адамның сплошной тексеруін алмастырмайды.
Нәтижесі — ескертулер тізімі, журналды (inaccuracy_log.csv) адам толтырады.

    python3 pm/verify.py --facts <facts.json> --draft <draft.json> [--json]
"""
import argparse
import json
import re
import sys
from pathlib import Path

EVALUATIVE = ("жақсы", "нашар", "сәтті", "табысты", "белсенді", "тиімді", "маңызды", "өнімді", "керемет",
              "айтарлықтай", "жақсарды", "успешно", "хорошо", "плохо")
MEANING_WORDS = {
    "себеп": "себеп фактілерде жоқ",
    "келіс": "келісім фактілерде жоқ",
    "жоспар": "жоспар фактілерде жоқ",
    "мерзім": "мерзім фактілерде жоқ",
}


def allowed_numbers(facts):
    nums = set()
    for value in facts["counts"].values():
        nums.add(str(value))
    for key in ("issues_closed", "issues_opened", "issues_open_at_end", "prs_merged", "prs_opened"):
        nums.update(str(r["number"]) for r in facts[key])
    for part in (facts["window"]["start"], facts["window"]["end"]):
        y, m, d = part.split("-")
        nums.update({y, m, d, str(int(m)), str(int(d))})
    nums.update(re.findall(r"\d+", facts["window"]["name"]))
    for key in ("deployments", "blocked"):
        if facts[key]["value"] is not None:
            nums.add(str(facts[key]["value"]))
    return nums


def check(facts, text):
    """[(вид, фрагмент, түсіндірме)] қайтарады. Вид: meaning | style | format."""
    flags = []
    allowed = allowed_numbers(facts)
    known_refs = {str(r["number"]) for key in ("issues_closed", "issues_opened", "issues_open_at_end", "prs_merged",
                                               "prs_opened") for r in facts[key]}
    for ref in sorted(set(re.findall(r"#(\d+)", text)), key=int):
        if ref not in known_refs:
            flags.append(("meaning", f"#{ref}", "фактілерде жоқ issue/PR нөмірі"))
    for num in sorted(set(re.findall(r"(?<![#\d])\d+(?:[.,]\d+)?", text)) - allowed):
        flags.append(("meaning", num, "фактілерде жоқ сан"))
    lower = text.lower()
    if re.search(r"[{}]|\"\w+\":", text):
        flags.append(("format", "JSON", "мәтінде JSON қайталанған"))
    for word in EVALUATIVE:
        if word in lower:
            flags.append(("style", word, "бағалау сөзі"))
    for stem, why in MEANING_WORDS.items():
        if stem in lower:
            flags.append(("meaning?", stem, why + " — адам тексерсін"))
    if facts["counts"]["prs_merged"] and re.search(r"дерек жоқ\.?\s*$|^дерек жоқ", lower, re.M) and \
            not any(str(r["number"]) in text for r in facts["prs_merged"]):
        flags.append(("meaning", "дерек жоқ", f"{facts['counts']['prs_merged']} PR біріктірілген, бірақ мәтінде жоқ"))
    zero_fields = [(r"жабыл\w*\s+issue|issue\w*[^\n]{0,20}жабыл|клос\w*", "issues_closed"),
                   (r"\bpr\b|мерг\w*", "prs_merged"), (r"мәртебе ауысу|тақта", "project_status_changes")]
    for line in lower.splitlines():
        if "дерек жоқ" not in line:
            continue
        for pattern, key in zero_fields:
            if re.search(pattern, line) and facts["counts"][key] == 0:
                flags.append(("meaning", line.strip()[:40], f"{key} = 0 (дерек бар), «дерек жоқ» емес"))
    if facts["deployments"]["value"] is None and re.search(r"deploy\w*\s*[=:—-]\s*\d", lower):
        flags.append(("meaning", "deployments", "deployment мәні null, мәтінде сан"))
    if facts["blocked"]["value"] is None and re.search(r"blocked\s*[=:—-]\s*\d", lower):
        flags.append(("meaning", "blocked", "blocked мәні null, мәтінде сан"))
    words = len(re.findall(r"\w+", text))
    if words > 80:
        flags.append(("format", f"{words} сөз", "80 сөзден асты"))
    return flags


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--facts", required=True)
    p.add_argument("--draft", required=True)
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    facts = json.loads(Path(args.facts).read_text(encoding="utf-8"))
    draft = json.loads(Path(args.draft).read_text(encoding="utf-8"))
    flags = check(facts, draft["response"])
    if args.json:
        print(json.dumps([dict(zip(("kind", "fragment", "why"), f)) for f in flags], ensure_ascii=False))
    else:
        for kind, frag, why in flags:
            print(f"{kind:9} {frag!r}: {why}")
        print(f"{len(flags)} ескерту")
    return 0


if __name__ == "__main__":
    sys.exit(main())
