"""Пайдалану құны (қағаз жүзінде): API x1 / x10, self-hosted, бұрылу нүктесі. Ешбір ақылы қызмет шақырылмайды.

Токендер:
- коммерциялық модель (OpenAI): `tiktoken` o200k_base — D тәсілінің нақты хабарламалары бойынша (жүйелік промпт +
  6 few-shot + өтінім мәтіні), әр хабарламаға +3 және жауапқа +3 токен (OpenAI chat пішімінің жуық үстемесі);
- Qwen: Ollama есептеген `prompt_eval_count` / `eval_count` (модельдің өз токенизаторы), raw/ жауаптарынан.

Қолдану: python evals/cost.py evals/results/<күні>   → <күні>/cost.json және cost.md
"""
import json
import statistics
import sys
from pathlib import Path

from common import DATASET, EVALS_DIR, TRAIN, load_jsonl
from run import build_messages

PRICES_DATE = "05.12.2026"
# Ресми прайстан, USD / 1M токен (стандартты тариф, кэшсіз). Беттер 05.12.2026 тексерілді.
API_PRICES = {
    "gpt-4.1-mini": {"input": 0.40, "output": 1.60,
                     "url": "https://developers.openai.com/api/docs/models/gpt-4.1-mini",
                     "note": "Иесінің есебіндегі модель; бетте «Deprecated» белгісі бар"},
    "gpt-5-mini": {"input": 0.25, "output": 2.00,
                   "url": "https://developers.openai.com/api/docs/models/gpt-5-mini",
                   "note": "Reasoning-модель: ойлау токендері шығыс ретінде төленеді, сондықтан шығыс бағасы — төменгі шек"},
}
# Self-hosted: ресми прайс, USD / ай. 730 сағ = 24 × 365 / 12.
HOURS_PER_MONTH = 730
SELF_HOSTED = {
    "HF Spaces, Nvidia T4 small (4 vCPU, 15 GB, 16 GB VRAM)": {
        "monthly": 0.40 * HOURS_PER_MONTH, "url": "https://huggingface.co/docs/hub/spaces-gpus",
        "basis": "$0.40/сағ × 730 сағ (үздіксіз)"},
    "Render web 2c-4g (2 CPU, 4 GB) — 3B Q4, GPU-сыз": {
        "monthly": 85.0, "url": "https://render.com/pricing", "basis": "$85/ай; жауап уақыты 2 CPU-да өлшенбеген"},
    "Render web 2c-8g (2 CPU, 8 GB) — 7B Q4, GPU-сыз": {
        "monthly": 135.0, "url": "https://render.com/pricing", "basis": "$135/ай; жауап уақыты 2 CPU-да өлшенбеген"},
}
VOLUMES = {"Ағымдағы (SoW 8: 1 000 өтінім/ай, 1 өтінім = 1 сұрау)": 1_000, "10 есе өсу": 10_000}
OUTPUT_TOKENS_OPENAI = 2  # санат коды (мысалы «projector») ≈ 1–2 токен; жоғарғы шек ретінде 2


def openai_tokens(messages):
    import tiktoken

    enc = tiktoken.get_encoding("o200k_base")
    return sum(len(enc.encode(m["content"])) + 3 for m in messages) + 3


def main(out):
    out = Path(out)
    rows, fewshot = load_jsonl(DATASET), [r for r in load_jsonl(TRAIN) if r.get("fewshot")]
    openai_in = statistics.mean(openai_tokens(build_messages(r["text"], "few_shot_abstain", fewshot)) for r in rows)
    qwen = {}
    for model_dir in sorted((EVALS_DIR / "raw").glob("*/few_shot_abstain")):
        raws = [json.loads(p.read_text(encoding="utf-8")) for p in model_dir.glob("*.json")]
        qwen[model_dir.parent.name] = {
            "input": statistics.mean(r["response"]["prompt_eval_count"] for r in raws),
            "output": statistics.mean(r["response"]["eval_count"] for r in raws),
        }
    table = []
    for name, price in API_PRICES.items():
        per_request = (openai_in * price["input"] + OUTPUT_TOKENS_OPENAI * price["output"]) / 1e6
        for label, volume in VOLUMES.items():
            table.append({"model": name, "volume_label": label, "requests": volume,
                          "input_tokens": round(openai_in * volume), "output_tokens": OUTPUT_TOKENS_OPENAI * volume,
                          "usd_month": per_request * volume})
        price["per_request_usd"] = per_request
    breakeven = {host: {name: spec["monthly"] / p["per_request_usd"] for name, p in API_PRICES.items()}
                 for host, spec in SELF_HOSTED.items()}
    result = {"prices_date": PRICES_DATE, "openai_mean_input_tokens": openai_in,
              "openai_output_tokens": OUTPUT_TOKENS_OPENAI, "qwen_measured_tokens": qwen,
              "api_prices": API_PRICES, "self_hosted": SELF_HOSTED, "api_cost": table, "breakeven_requests": breakeven}
    (out / "cost.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")

    lines = [f"# Пайдалану құны (тарифтер {PRICES_DATE})", "",
             "Автоматты түрде `evals/cost.py` жасады. Ешбір ақылы қызмет шақырылмады.", "",
             f"Бір сұрау (D: few-shot + бас тарту): кіріс **{openai_in:.0f}** токен (o200k_base, tiktoken), "
             f"шығыс ≤ **{OUTPUT_TOKENS_OPENAI}** токен. Qwen токенизаторымен өлшенгені: "
             + "; ".join(f"`{m}` — кіріс {v['input']:.0f}, шығыс {v['output']:.1f}" for m, v in qwen.items()) + ".", "",
             "## API", "", "| Модель | Жүктеме | Сұрау/ай | Кіріс токен/ай | Шығыс токен/ай | USD/ай |",
             "| --- | --- | --- | --- | --- | --- |"]
    for row in table:
        sp = lambda n: f"{n:,}".replace(",", " ")
        lines.append(f"| {row['model']} | {row['volume_label']} | {sp(row['requests'])} | {sp(row['input_tokens'])} | "
                     f"{sp(row['output_tokens'])} | ${row['usd_month']:.3f} |")
    lines += ["", "| Модель | Кіріс, $/1M | Шығыс, $/1M | Бір сұрау | Дереккөз | Ескерту |", "| --- | --- | --- | --- | --- | --- |"]
    for name, p in API_PRICES.items():
        lines.append(f"| {name} | ${p['input']:.2f} | ${p['output']:.2f} | ${p['per_request_usd']:.7f} | {p['url']} | {p['note']} |")
    lines += ["", "## Self-hosted және бұрылу нүктесі", "",
              "Бұрылу нүктесі = self-hosted айлық бағасы / бір API сұрауының бағасы (сұрау/ай).", "",
              "| Нұсқа | USD/ай | Негізі | " + " | ".join(f"Бұрылу нүктесі vs {n}" for n in API_PRICES) + " |",
              "| --- | --- | --- | " + " --- |" * len(API_PRICES)]
    for host, spec in SELF_HOSTED.items():
        lines.append(f"| {host} | ${spec['monthly']:.0f} | {spec['basis']}, {spec['url']} | "
                     + " | ".join(f"{breakeven[host][n]:,.0f}".replace(",", " ") for n in API_PRICES) + " |")
    (out / "cost.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"→ {out / 'cost.md'}")


if __name__ == "__main__":
    main(sys.argv[1])
