import json
import tempfile
import unittest
from pathlib import Path

from adapters.kff_adapter import (
    ADAPTER,
    SOURCE_ID,
    compute_evidence_id,
    extract_records,
    parse_values,
    upsert_manifest,
    write_jsonl,
)


class TestKFFAdapter(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.input_path = (
            Path(__file__).resolve().parents[1]
            / "Data"
            / "kff"
            / "key-facts-about-health-care-affordability-for-people-with-medicare.html"
        )
        if not cls.input_path.exists():
            raise FileNotFoundError(f"Missing KFF fixture file: {cls.input_path}")
        cls.records, cls.manifest = extract_records(cls.input_path)

    def test_extract_records_gate_and_counts(self) -> None:
        self.assertTrue(self.manifest["gate"]["passed"])
        self.assertGreaterEqual(self.manifest["section_heading_count"], 4)
        self.assertGreaterEqual(self.manifest["prose_records"], 12)
        self.assertGreaterEqual(self.manifest["chart_title_records"], 8)
        self.assertEqual(self.manifest["record_count"], len(self.records))
        self.assertEqual(len(self.manifest["skips"]["unresolved_figures"]), 0)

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
            self.assertIn(row["kind"], {"prose", "chart_title"})
            self.assertTrue(row["exact_text"])

        evidence_ids = [row["evidence_id"] for row in self.records]
        self.assertEqual(len(evidence_ids), len(set(evidence_ids)), "evidence_id values must be unique")

    def test_no_placeholder_figure_titles(self) -> None:
        for row in self.records:
            self.assertFalse(row["exact_text"].strip().lower().startswith("figure "))

    def test_expected_figure_2_title_exists(self) -> None:
        target = (
            "Nearly a Quarter of Medicare Beneficiaries Receiving Social Security Benefits "
            "Relied on Social Security Income for 90% or More of Their Income in 2025"
        )
        matches = [r for r in self.records if r["kind"] == "chart_title" and r["exact_text"] == target]
        self.assertEqual(len(matches), 1)

        row = matches[0]
        self.assertEqual(row["locator"], "Figure 2")
        self.assertEqual(row["locator_detail"]["provider"], "flourish")
        self.assertEqual(row["locator_detail"]["chart_id"], "28159697")

    def test_figure_reference_linkage(self) -> None:
        figure_locators = {r["locator"] for r in self.records if r["kind"] == "chart_title"}

        bullet_prefix = "One in four Medicare beneficiaries (16.5 million people) had income below $24,600 per person in 2024"
        bullet_matches = [
            r
            for r in self.records
            if r["kind"] == "prose" and r["exact_text"].startswith(bullet_prefix)
        ]
        self.assertEqual(len(bullet_matches), 1)

        bullet = bullet_matches[0]
        refs = bullet["locator_detail"].get("figure_refs", [])
        self.assertEqual(refs, ["Figure 1"])
        self.assertIn("Figure 1", figure_locators)

        figure_links = self.manifest["figure_links"]
        self.assertEqual(figure_links["unresolved_unique"], 0)
        self.assertEqual(figure_links["unresolved_unique_list"], [])
        self.assertEqual(
            sorted(figure_links["mentions_unique_list"]),
            sorted(figure_links["figures_available_list"]),
        )

    def test_helpers(self) -> None:
        self.assertEqual(
            parse_values("In 2025, 23% had income below $24,600 and about 6 million people."),
            [
                {"value": 23.0, "unit": "percent", "year": 2025},
                {"value": 24600.0, "unit": "usd", "year": 2025},
                {"value": 6.0, "unit": "million", "year": 2025},
            ],
        )

        evidence_id = compute_evidence_id("s", "l", "t")
        self.assertEqual(len(evidence_id), 16)

    def test_write_jsonl_and_upsert_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            jsonl_path = tmp_path / "kff.jsonl"
            manifest_path = tmp_path / "manifest.json"

            write_jsonl(jsonl_path, self.records[:2])
            lines = jsonl_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(json.loads(lines[0])["source_id"], SOURCE_ID)

            upsert_manifest(manifest_path, self.manifest)
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertIn(ADAPTER, data)
            self.assertEqual(data[ADAPTER]["record_count"], self.manifest["record_count"])


if __name__ == "__main__":
    unittest.main()
