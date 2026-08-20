import json
import tempfile
import unittest
from pathlib import Path

from adapters.cdc_adapter import (
    ADAPTER,
    SOURCE_ID,
    build_source_note,
    compute_evidence_id,
    extract_records,
    parse_values,
    upsert_manifest,
    write_jsonl,
)


class TestCDCAdapter(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.input_path = Path(__file__).resolve().parents[1] / "Data" / "CDC - Older Persons Health.html"
        if not cls.input_path.exists():
            raise FileNotFoundError(f"Missing CDC fixture file: {cls.input_path}")
        cls.records, cls.manifest = extract_records(cls.input_path)

    def test_extract_records_gate_and_counts(self) -> None:
        self.assertTrue(self.manifest["gate"]["passed"])
        self.assertGreaterEqual(self.manifest["topic_blocks"], 8)
        self.assertGreaterEqual(self.manifest["stat_records"], 15)
        self.assertEqual(self.manifest["stat_records"], len(self.records))

    def test_record_shape_and_required_fields(self) -> None:
        required_keys = {
            "evidence_id",
            "source_id",
            "source_org",
            "source_title",
            "source_url",
            "kind",
            "locator",
            "locator_detail",
            "exact_text",
            "source_note",
            "values",
            "image_path",
            "retrieved_at",
            "content_hash",
            "adapter",
            "adapter_version",
        }

        for row in self.records:
            self.assertTrue(required_keys.issubset(row.keys()))
            self.assertEqual(row["source_id"], SOURCE_ID)
            self.assertEqual(row["kind"], "stat")
            self.assertIn("Older Adult Health -> ", row["locator"])
            self.assertTrue(row["exact_text"])
            self.assertTrue(row["source_note"].startswith("Source:"))

        evidence_ids = [row["evidence_id"] for row in self.records]
        self.assertEqual(len(evidence_ids), len(set(evidence_ids)), "evidence_id values must be unique")

    def test_expected_health_status_stat_exists(self) -> None:
        target = "Percent of noninstitutionalized adults age 65 and older in fair or poor health: 24.3% (2024)"
        matches = [r for r in self.records if r["exact_text"] == target]
        self.assertEqual(len(matches), 1)

        row = matches[0]
        self.assertEqual(row["locator"], "Older Adult Health -> Health status")
        self.assertIn("National Health Interview Survey", row["source_note"])
        self.assertEqual(row["values"], [{"value": 24.3, "unit": "percent", "year": 2024}])

    def test_parse_values_build_source_note_and_id_helpers(self) -> None:
        self.assertEqual(
            parse_values("Both sexes: 19.7 years"),
            [{"value": 19.7, "unit": "years"}],
        )
        self.assertEqual(
            parse_values("Adults age 65 and older: 24.3% (2024)"),
            [{"value": 24.3, "unit": "percent", "year": 2024}],
        )

        note = build_source_note("Example Source", "https://example.org")
        self.assertEqual(note, "Source: Example Source (https://example.org)")

        evidence_id = compute_evidence_id("s", "l", "t")
        self.assertEqual(len(evidence_id), 16)

    def test_write_jsonl_and_upsert_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            jsonl_path = tmp_path / "cdc.jsonl"
            manifest_path = tmp_path / "manifest.json"

            write_jsonl(jsonl_path, self.records[:2])
            lines = jsonl_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(json.loads(lines[0])["source_id"], SOURCE_ID)

            upsert_manifest(manifest_path, self.manifest)
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertIn(ADAPTER, data)
            self.assertEqual(data[ADAPTER]["stat_records"], self.manifest["stat_records"])


if __name__ == "__main__":
    unittest.main()
