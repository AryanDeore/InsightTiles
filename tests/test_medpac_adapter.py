import json
import tempfile
import unittest
from pathlib import Path

from adapters.medpac_adapter import (
    ADAPTER,
    SOURCE_ID,
    compute_evidence_id,
    extract_records,
    normalize_note,
    normalize_source,
    parse_values,
    upsert_manifest,
    write_jsonl,
)


class TestMedPACAdapter(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.input_path = Path(__file__).resolve().parents[1] / "Data" / "MedPAC_DataBook_SEC.pdf"
        if not cls.input_path.exists():
            raise FileNotFoundError(f"Missing MedPAC fixture file: {cls.input_path}")
        cls.records, cls.manifest = extract_records(cls.input_path, [1])

    def test_extract_records_gate_and_counts(self) -> None:
        self.assertTrue(self.manifest["gate"]["passed"])
        self.assertGreaterEqual(self.manifest["chart_pages_in_scope"], 10)
        self.assertGreaterEqual(self.manifest["chart_bullet_records"], 20)
        self.assertEqual(self.manifest["chart_bullet_records"], len(self.records))
        self.assertIn("chart_pages_with_no_bullets_list", self.manifest["skips"])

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
            "source",
            "note",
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
            self.assertEqual(row["kind"], "chart_bullet")
            self.assertTrue(row["locator"].startswith("Chart 1-"))
            self.assertTrue(row["exact_text"])
            self.assertTrue(row["source"])
            self.assertTrue(row["note"])

        evidence_ids = [row["evidence_id"] for row in self.records]
        self.assertEqual(len(evidence_ids), len(set(evidence_ids)), "evidence_id values must be unique")

    def test_expected_chart_1_3_bullet_exists(self) -> None:
        prefix = "In 2020, two factors caused total health care spending as a share of GDP to sharply increase"
        matches = [r for r in self.records if r["locator"] == "Chart 1-3" and r["exact_text"].startswith(prefix)]
        self.assertEqual(len(matches), 1)

        row = matches[0]
        self.assertEqual(row["locator"], "Chart 1-3")
        self.assertEqual(row["locator_detail"]["section"], 1)
        self.assertNotIn("Spending as a percentage of GDP", row["exact_text"])

    def test_helper_functions(self) -> None:
        self.assertEqual(
            parse_values("In 2020, spending reached 19.7% and $4.2 trillion."),
            [
                {"value": 19.7, "unit": "percent", "year": 2020},
                {"value": 4.2, "unit": "usd_trillion", "year": 2020},
            ],
        )

        self.assertEqual(normalize_source("  Example source  "), "Example source")
        self.assertEqual(normalize_note("  Example note  "), "Example note")

        evidence_id = compute_evidence_id("s", "l", "t")
        self.assertEqual(len(evidence_id), 16)

    def test_noisy_bullet_markers_not_present_in_section_1(self) -> None:
        noisy_markers = [
            "Spending as a percentage of GDP",
            "Historical Projected",
            "Percentage of national spending",
            "Percent of FFS beneficiaries",
            "0102030405",
        ]

        section_1_rows = [r for r in self.records if r["locator_detail"]["section"] == 1]
        for row in section_1_rows:
            for marker in noisy_markers:
                self.assertNotIn(marker, row["exact_text"], msg=f"marker={marker} locator={row['locator']}")

    def test_noisy_bullet_markers_not_present_in_full_run_sample(self) -> None:
        full_records, full_manifest = extract_records(self.input_path, [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11])
        self.assertTrue(full_manifest["gate"]["passed"])

        noisy_markers = [
            "Spending as a percentage of GDP",
            "Historical Projected",
            "Percentage of national spending",
            "Percent of FFS beneficiaries",
            "0102030405",
            "2006201020142018",
        ]

        for row in full_records:
            for marker in noisy_markers:
                self.assertNotIn(marker, row["exact_text"], msg=f"marker={marker} locator={row['locator']}")

    def test_write_jsonl_and_upsert_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            jsonl_path = tmp_path / "medpac.jsonl"
            manifest_path = tmp_path / "manifest.json"

            write_jsonl(jsonl_path, self.records[:2])
            lines = jsonl_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(json.loads(lines[0])["source_id"], SOURCE_ID)

            upsert_manifest(manifest_path, self.manifest)
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertIn(ADAPTER, data)
            self.assertEqual(data[ADAPTER]["chart_bullet_records"], self.manifest["chart_bullet_records"])


if __name__ == "__main__":
    unittest.main()
