import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

import duckdb
from demo import generate
from train import examples, fit, load


class ForecastTests(unittest.TestCase):
    def test_synthetic_pipeline_and_temporal_split(self):
        with tempfile.TemporaryDirectory() as tmp, duckdb.connect() as db:
            folder = Path(tmp) / "demo"
            generate(folder)
            end = load(db, folder)
            examples(db, end)
            model, metrics = fit(db, end)
            self.assertEqual(model["available_from"], end.isoformat())
            self.assertGreater(metrics["known"], 0)
            self.assertGreater(metrics["new_full"], 0)
            self.assertLess(metrics["model"], metrics["persistence"])
            self.assertTrue(all(abs(sum(p.values()) - 1) < 1e-8 for p in model["groups"].values()))
            cutoff = end - timedelta(days=7)
            expected = db.execute(
                "SELECT count(*) FROM samples WHERE t + INTERVAL '30 minutes' < ?", [cutoff]
            ).fetchone()[0]
            self.assertEqual(expected, metrics["train_windows"])

    def test_changed_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, duckdb.connect() as db:
            folder = Path(tmp) / "demo"
            generate(folder)
            (folder / "status.parquet").write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "Checksum mismatch"):
                load(db, folder)


if __name__ == "__main__":
    unittest.main()
