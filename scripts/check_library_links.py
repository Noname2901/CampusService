"""«Кітапхана» CSV сілтемелерін тексеру: әр жол HTTPS арқылы ашылатынын және соңғы адресті көрсетеді.

    python scripts/check_library_links.py [src/library/data/catalog.csv] [--json нәтиже.json]

Тек оқиды, дерекқорға тимейді. TLS тексеруі өшірілмейді; прокси болса, ортадағы HTTPS_PROXY қолданылады,
ал CA жинағы SSL_CERT_FILE арқылы беріледі. Қате немесе 200-ден басқа жауап болса, шығу коды 1.
"""
import argparse
import concurrent.futures as cf
import csv
import json
import ssl
import sys
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[1] / "src" / "library" / "data" / "catalog.csv"


def check(row):
    url = row["read_url"]
    result = {"title": row["title"], "url": url}
    if not url.startswith("https://"):
        return {**result, "ok": False, "error": "not https"}
    request = urllib.request.Request(urllib.parse.quote(url, safe=":/?=&%#()_,.~-"),
                                     headers={"User-Agent": "Mozilla/5.0 CampusService-linkcheck"})
    for attempt in range(2):
        try:
            with urllib.request.urlopen(request, timeout=25, context=ssl.create_default_context()) as resp:
                final = resp.geturl()
                return {**result, "ok": resp.status == 200 and final.startswith("https://"),
                        "status": resp.status, "final": final}
        except Exception as exc:  # тораптағы бір реттік үзілісті бір рет қайталаймыз
            error = f"{type(exc).__name__}: {exc}"[:200]
    return {**result, "ok": False, "error": error}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("csv_path", nargs="?", default=str(DEFAULT))
    parser.add_argument("--json", dest="json_path")
    args = parser.parse_args()
    with open(args.csv_path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    with cf.ThreadPoolExecutor(12) as pool:
        results = list(pool.map(check, rows))
    for r in results:
        print(("OK  " if r["ok"] else "FAIL"), r.get("status", "-"), r["url"], r.get("error", ""))
    bad = [r for r in results if not r["ok"]]
    print(f"Checked {len(results)} links: {len(results) - len(bad)} OK, {len(bad)} failed.")
    if args.json_path:
        Path(args.json_path).write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
