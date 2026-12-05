"""ЛЗ13: PM статус-есебі (pm/): фактілер, автоматты тексеру, үнем есебі, сақталған нәтижелер.

pm/ production образына кірмейді, сондықтан контейнерде өткізіліп жіберіледі (CI «Django тесттері»
қадамында орындалады). Желі, GitHub токені, Ollama қажет емес.
"""
import hashlib
import json
import sys
import unittest
from argparse import Namespace
from pathlib import Path

PM = Path(__file__).resolve().parent.parent / "pm"
if PM.is_dir() and str(PM) not in sys.path:
    sys.path.insert(0, str(PM))


def issue(number, created, closed=None, events=None, labels=()):
    return {"number": number, "title": f"T{number}", "url": f"https://x/{number}", "state": "closed" if closed else "open",
            "created_at": created, "closed_at": closed, "labels": list(labels), "events": events or []}


SNAPSHOT = {
    "repo": "o/r", "fetched_at": "2026-12-05T00:00:00+00:00", "endpoints": [],
    "issues": [
        issue(1, "2026-10-01T00:00:00Z", "2026-10-15T10:00:00Z", [{"event": "closed", "at": "2026-10-15T10:00:00Z"}]),
        # 20.10 23:30 UTC+5 = 18:30 UTC — кезеңнің ішінде; 21.10 00:30 UTC+5 = 20.10 19:30 UTC — сыртында
        issue(2, "2026-10-01T00:00:00Z", "2026-10-20T18:30:00Z", [{"event": "closed", "at": "2026-10-20T18:30:00Z"}]),
        issue(3, "2026-10-01T00:00:00Z", "2026-10-20T19:30:00Z", [{"event": "closed", "at": "2026-10-20T19:30:00Z"}]),
        issue(4, "2026-10-16T00:00:00Z", None, [
            {"event": "closed", "at": "2026-10-17T00:00:00Z"}, {"event": "reopened", "at": "2026-10-18T00:00:00Z"},
            {"event": "project_v2_item_status_changed", "at": "2026-10-18T01:00:00Z"}]),
        issue(5, "2026-11-01T00:00:00Z"),
    ],
    "pulls": [{"number": 9, "title": "PR", "url": "https://x/pull/9", "state": "closed", "created_at": "2026-10-14T01:00:00Z",
               "closed_at": "2026-10-14T02:00:00Z", "merged_at": "2026-10-14T02:00:00Z", "labels": []}],
    "commits_main": [{"sha": "abcdef123", "date": "2026-10-14T02:00:00Z", "message": "m"}],
    "deployments": {"http_status": 403, "items": []},
}


@unittest.skipUnless(PM.is_dir(), "pm/ жоқ (production образы)")
class PmStatusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import savings
        import status_report
        import verify

        cls.sr, cls.verify, cls.savings = status_report, verify, savings

    def facts(self, sprint="sprint-1"):
        window, start, end = self.sr.window_for(Namespace(sprint=sprint, last_days=None, until=None))
        return self.sr.build_facts(SNAPSHOT, window, start, end)

    def test_window_and_counts(self):
        f = self.facts()
        self.assertEqual(f["window"]["start_utc"], "2026-10-13T19:00:00+00:00")
        self.assertEqual([r["number"] for r in f["issues_closed"]], [1, 2])
        self.assertEqual([r["number"] for r in f["issues_opened"]], [4])
        # #3 кезең соңында әлі ашық, #4 қайта ашылған, #5 кейін құрылған
        self.assertEqual([r["number"] for r in f["issues_open_at_end"]], [3, 4])
        self.assertEqual(f["counts"]["prs_merged"], 1)
        self.assertEqual(f["counts"]["commits_main"], 1)
        self.assertEqual(f["counts"]["project_status_changes"], 1)
        self.assertIsNone(f["deployments"]["value"])
        self.assertIsNone(f["blocked"]["value"])

    def test_model_facts_minimal(self):
        mf = json.dumps(self.sr.model_facts(self.facts()), ensure_ascii=False)
        self.assertNotIn("https://", mf)
        self.assertNotIn("abcdef", mf)
        self.assertIn('"#2"', mf)

    def test_verify_flags(self):
        f = self.facts()
        flags = self.verify.check(f, "Кезең: Sprint 1. Жабылған issue 2 (#1, #2). PR 7, #42. Жұмыс сәтті. blocked = 0.")
        kinds = {(k, frag) for k, frag, _ in flags}
        self.assertIn(("meaning", "7"), kinds)
        self.assertIn(("meaning", "#42"), kinds)
        self.assertIn(("style", "сәтті"), kinds)
        self.assertIn(("meaning", "blocked"), kinds)
        self.assertNotIn(("meaning", "2"), kinds)
        self.assertEqual(self.verify.check(f, "Кезең: Sprint 1, 2026-10-14 — 2026-10-20. Жабылған issue 2 (#1, #2)."), [])

    def test_savings(self):
        self.assertEqual(self.savings.compute([30, 31], [10, 11, 12])["status"], "не измерена")
        r = self.savings.compute([30, 28, 35], [12, 14, 20], dev_minutes=160)
        self.assertEqual(r["net_min_per_report"], 16.0)
        self.assertEqual(r["payback_weeks"], 10.0)
        self.assertIsNone(self.savings.compute([10, 10, 10], [12, 12, 12], dev_minutes=60)["payback_weeks"])
        manual, auto = self.savings.load(PM / "timing_log.csv")
        self.assertEqual(self.savings.compute(manual, auto)["status"], "не измерена")

    def test_committed_facts_match_snapshot(self):
        for run in sorted((PM / "reports").glob("*/github_snapshot.json")):
            snap = json.loads(run.read_text(encoding="utf-8"))
            for path in sorted(run.parent.glob("facts_sprint-*.json")):
                with self.subTest(facts=str(path.relative_to(PM))):
                    stored = json.loads(path.read_text(encoding="utf-8"))
                    window, start, end = self.sr.window_for(Namespace(sprint=stored["window"]["id"], last_days=None, until=None))
                    self.assertEqual(self.sr.build_facts(snap, window, start, end), stored)

    def test_legacy_archive_unchanged(self):
        archive = PM / "legacy" / "archive"
        for line in (archive / "SHA256SUMS").read_text().splitlines():
            digest, name = line.split()
            with self.subTest(file=name):
                self.assertEqual(hashlib.sha256((archive / name).read_bytes()).hexdigest(), digest)


@unittest.skipUnless(PM.is_dir(), "pm/ жоқ (production образы)")
class PortfolioTests(unittest.TestCase):
    """ЛЗ14: WSJF және дашборд репозиторийдегі деректерден қайта жасалады."""

    def test_wsjf_scores_and_generated_files(self):
        import wsjf

        data = json.loads(wsjf.SRC.read_text(encoding="utf-8"))
        self.assertEqual(len(data["initiatives"]), 10)
        self.assertEqual(wsjf.score({"value": 5, "urgency": 13, "risk": 13, "size": 2}), (31, 15.5))
        with self.assertRaises(ValueError):
            wsjf.score({"value": 4, "urgency": 1, "risk": 1, "size": 1})
        ranks = [r[0] for r in wsjf.ranked(data["initiatives"], "now")]
        self.assertEqual(ranks, list(range(1, 11)))
        md, csv_text = wsjf.build(data)
        self.assertEqual(wsjf.OUT_MD.read_text(encoding="utf-8"), md)
        self.assertEqual(wsjf.OUT_CSV.read_text(encoding="utf-8"), csv_text)

    def test_dashboard_matches_snapshot(self):
        import dashboard

        for path in sorted((PM / "dashboard").glob("*/github.json")):
            with self.subTest(data=str(path.relative_to(PM))):
                self.assertEqual(dashboard.main(["build", "--data", str(path), "--check"]), 0)
