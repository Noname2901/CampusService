"""ЛЗ-12 eval-құбырының тексерісі (evals/): жиын, утечка, метрикалар, сақталған нәтижелердің сәйкестігі.

evals/ production образына кірмейді, сондықтан контейнерде бұл тесттер өткізіліп жіберіледі (CI «Django тесттері»
қадамында орындалады). Ollama да, scikit-learn да қажет емес.
"""
import hashlib
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

EVALS = Path(__file__).resolve().parent.parent / "evals"
if EVALS.is_dir() and str(EVALS) not in sys.path:
    sys.path.insert(0, str(EVALS))


@unittest.skipUnless(EVALS.is_dir(), "evals/ жоқ (production образы)")
class BagdarEvalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import common

        cls.common = common
        cls.rows = common.load_jsonl(common.DATASET)
        cls.train = common.load_jsonl(common.TRAIN)

    def test_dataset_shape(self):
        labels = Counter(r["label"] for r in self.rows)
        self.assertGreaterEqual(len(self.rows), 30)
        self.assertEqual(set(labels), set(self.common.LABELS))
        self.assertIn(sum(r["hard"] for r in self.rows), (5, 6))
        self.assertEqual(len({r["id"] for r in self.rows}), len(self.rows))
        for row in self.rows:
            self.assertEqual(set(row) >= {"id", "text", "lang", "label", "hard", "hard_type", "source", "label_status"}, True)
            self.assertEqual(row["hard"], row["hard_type"] is not None)
            self.assertNotRegex(row["text"], r"@|\+7\d{9,}")  # email мен телефон жоқ

    def test_no_leakage_into_training_or_fewshot(self):
        import leakage

        problems, _ = leakage.check()
        self.assertEqual(problems, [])
        problems, _ = leakage.check(self.rows, self.train + [dict(self.rows[0], id="t99")])
        self.assertTrue(any("бірдей" in p for p in problems))

    def test_parse_label(self):
        parse = self.common.parse_label
        self.assertEqual(parse(" Projector.\n"), ("projector", "ok"))
        self.assertEqual(parse("unknown"), ("unknown", "unknown"))
        self.assertEqual(parse("Label: audio"), ("unknown", "out_of_list"))
        self.assertEqual(parse("network — because Wi-Fi"), ("network", "ok"))

    def test_metrics_by_hand(self):
        from metrics import acceptance, summarize

        y_true = ["computer", "computer", "network", "audio", "printer", "other", "projector", "projector"]
        y_pred = ["computer", "network", "network", "audio", "unknown", "other", "projector", "computer"]
        s = summarize(y_true, y_pred)
        self.assertAlmostEqual(s["accuracy"], 5 / 8)
        self.assertAlmostEqual(s["coverage"], 7 / 8)
        self.assertAlmostEqual(s["suggestion_precision"], 5 / 7)
        # computer: P=1/2, R=1/2; network: P=1/2, R=1; printer: 0; projector: P=1, R=1/2
        self.assertAlmostEqual(s["per_class"]["network"]["f1"], 2 / 3)
        self.assertAlmostEqual(s["macro_f1"], (0.5 + 2 / 3 + 2 / 3 + 1 + 0 + 1) / 6)
        self.assertEqual(s["confusion"]["printer"]["unknown"], 1)
        verdict = acceptance(s, summarize(y_true, y_true))
        self.assertFalse(verdict["accepted"])
        self.assertIn("printer", verdict["classes_worse_than_rules"])

    def test_committed_metrics_match_predictions(self):
        from metrics import summarize

        for run_dir in sorted((EVALS / "results").glob("*/")):
            data = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
            for name, stored in data["approaches"].items():
                with self.subTest(run=run_dir.name, approach=name):
                    preds = [json.loads(line) for line in (run_dir / f"predictions_{name}.jsonl").read_text(encoding="utf-8").splitlines()]
                    self.assertEqual([p["id"] for p in preds], [r["id"] for r in self.rows])
                    again = summarize([p["label"] for p in preds], [p["pred"] for p in preds])
                    self.assertAlmostEqual(again["macro_f1"], stored["macro_f1"])
                    self.assertAlmostEqual(again["accuracy"], stored["accuracy"])

    def test_legacy_archive_unchanged(self):
        archive = EVALS / "legacy_github" / "archive"
        for line in (archive / "SHA256SUMS").read_text().splitlines():
            digest, name = line.split()
            with self.subTest(file=name):
                self.assertEqual(hashlib.sha256((archive / name).read_bytes()).hexdigest(), digest)
