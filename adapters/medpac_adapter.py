from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from pypdf import PdfReader
except ModuleNotFoundError as exc:  # pragma: no cover - import guard
    raise ModuleNotFoundError(
        "pypdf is required for medpac_adapter. Install with: python3 -m pip install pypdf cryptography"
    ) from exc

try:
    import pdfplumber
except ModuleNotFoundError:  # pragma: no cover - optional path used for section 1
    pdfplumber = None


SOURCE_ID = "medpac-databook-2026"
SOURCE_ORG = "MedPAC"
SOURCE_TITLE = "Health Care Spending and the Medicare Program, July 2026"
SOURCE_URL = "https://www.medpac.gov/wp-content/uploads/2026/07/July2026_MedPAC_DataBook_SEC.pdf"
ADAPTER = "medpac"
ADAPTER_VERSION = 1

CHART_HEADER_RE = re.compile(r"(^|\n)\s*Chart\s+(\d+)-(\d+)\b", flags=re.IGNORECASE)


def clean_text(text: str) -> str:
    """Collapse whitespace and trim text."""
    return re.sub(r"\s+", " ", text).strip()


def parse_sections(sections_csv: str) -> list[int]:
    """Parse CLI section list like '1,2,3'."""
    parts = [p.strip() for p in sections_csv.split(",") if p.strip()]
    sections = sorted({int(p) for p in parts})
    if not sections:
        raise ValueError("At least one section is required")
    return sections


def compute_evidence_id(source_id: str, locator: str, exact_text: str) -> str:
    """Create a stable short identifier for an evidence row."""
    payload = f"{source_id}|{locator}|{exact_text}".encode()
    return hashlib.sha1(payload).hexdigest()[:16]


def parse_values(text: str) -> list[dict[str, Any]]:
    """Extract obvious percentages, dollar amounts, and years from a bullet."""
    values: list[dict[str, Any]] = []

    years = re.findall(r"\b(19\d{2}|20\d{2})\b", text)
    year = int(years[-1]) if len(set(years)) == 1 and years else None

    for match in re.finditer(r"(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s*%", text):
        value = float(match.group(1).replace(",", ""))
        row: dict[str, Any] = {"value": value, "unit": "percent"}
        if year is not None:
            row["year"] = year
        values.append(row)

    for match in re.finditer(r"\$(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s*(trillion|billion|million)?", text, flags=re.IGNORECASE):
        value = float(match.group(1).replace(",", ""))
        unit_suffix = (match.group(2) or "usd").lower()
        row = {"value": value, "unit": f"usd_{unit_suffix}" if unit_suffix != "usd" else "usd"}
        if year is not None:
            row["year"] = year
        values.append(row)

    for match in re.finditer(r"\b(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s+(years|workers|beneficiaries)\b", text, flags=re.IGNORECASE):
        value = float(match.group(1).replace(",", ""))
        row = {"value": value, "unit": match.group(2).lower()}
        if year is not None:
            row["year"] = year
        values.append(row)

    return values


def extract_chart_header(page_text: str) -> tuple[int, int] | None:
    """Return section and chart number when page contains a chart header."""
    match = CHART_HEADER_RE.search(page_text)
    if not match:
        return None
    return int(match.group(2)), int(match.group(3))


def extract_title(page_text: str, section: int, chart: int) -> str:
    """Extract a compact chart title from page text."""
    for raw_line in page_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if re.search(rf"\bChart\s+{section}-{chart}\b", line, flags=re.IGNORECASE):
            tail = re.sub(rf".*\bChart\s+{section}-{chart}\b\s*", "", line, flags=re.IGNORECASE)
            tail = re.split(r"\b(Note:|Source:)\b", tail, maxsplit=1)[0]
            return clean_text(tail)
    return ""


def extract_note_and_source(page_text: str) -> tuple[str, str]:
    """Extract Note and Source text blocks from a chart page."""
    note_match = re.search(r"\bNote:\s*(.+?)(?=\s+Source:\s|\s*>\s|$)", page_text, flags=re.IGNORECASE | re.DOTALL)
    source_match = re.search(r"\bSource:\s*(.+?)(?=\s*>\s|$)", page_text, flags=re.IGNORECASE | re.DOTALL)

    note_text = clean_text(note_match.group(1)) if note_match else ""
    source_text = clean_text(source_match.group(1)) if source_match else ""
    return note_text, source_text


def normalize_source(text: str) -> str:
    """Normalize extracted Source text."""
    return clean_text(text)


def normalize_note(text: str) -> str:
    """Normalize extracted Note text."""
    return clean_text(text)


def strip_chart_artifacts(text: str) -> str:
    """Trim obvious axis and legend spillover appended to bullet text."""
    cut_markers = [
        " Spending as a percentage of GDP ",
        " Medicare spending as a percentage of GDP",
        " Percentage of national spending ",
        " Workers per Medicare beneficiary Historical Projected",
        " Percent of FFS beneficiaries",
        " Percentage of GDP Total Medicare spending",
    ]

    for marker in cut_markers:
        idx = text.find(marker)
        if idx > 0:
            return text[:idx].rstrip(" .;") + "."

    num_spill = re.search(r"\.\s+(?:\d{2,}\s*)+.*$", text)
    if num_spill:
        text = text[:num_spill.start() + 1].rstrip()

    for pattern in [
        r"\s+0%\s+5%\s+10%.*$",
        r"\s+0\.0%\s+1\.0%\s+2\.0%.*$",
        r"\s+0102030405\d+.*$",
        r"\s+2006201020142018.*$",
    ]:
        cleaned = re.sub(pattern, "", text)
        if cleaned != text:
            return cleaned.rstrip(" .;") + "."

    return text


def extract_bullets_with_coordinates(pdfplumber_page: Any) -> list[str]:
    """Extract bullets from a page using line coordinates."""
    lines = pdfplumber_page.extract_text_lines(layout=False, strip=True) or []

    bullets: list[str] = []
    i = 0
    while i < len(lines):
        text = lines[i]["text"].strip()
        if not text.startswith(">"):
            i += 1
            continue

        first_line = re.sub(r"^>\s*", "", text)
        chunk_parts = [first_line]
        base_x0 = float(lines[i]["x0"])
        prev_top = float(lines[i]["top"])

        j = i + 1
        while j < len(lines):
            next_text = lines[j]["text"].strip()
            if next_text.startswith(">") or next_text.startswith("Note:") or next_text.startswith("Source:"):
                break

            next_x0 = float(lines[j]["x0"])
            next_top = float(lines[j]["top"])
            top_gap = next_top - prev_top

            if top_gap > 20:
                break
            if abs(next_x0 - base_x0) > 3:
                break

            chunk_parts.append(next_text)
            prev_top = next_top
            j += 1

        bullet = clean_text(" ".join(chunk_parts))
        if bullet and not bullet.lower().startswith("in chart "):
            bullet = strip_chart_artifacts(bullet)
            bullets.append(bullet)

        i = j

    return bullets


def extract_bullets(page_text: str) -> list[str]:
    """Extract chart bullets marked with '>' from raw extracted page text."""
    normalized = re.sub(r"\s+>\s+", "\n> ", page_text)
    matches = re.findall(r">\s*(.+?)(?=\n>\s|$)", normalized, flags=re.DOTALL)

    bullets: list[str] = []
    for chunk in matches:
        text = clean_text(chunk)
        if not text:
            continue
        if text.lower().startswith("in chart "):
            continue
        text = strip_chart_artifacts(text)
        bullets.append(text)

    return bullets


def extract_records(input_pdf_path: Path, sections: list[int]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Parse MedPAC PDF into evidence records and a run manifest."""
    file_bytes = input_pdf_path.read_bytes()
    content_hash = hashlib.sha256(file_bytes).hexdigest()
    retrieved_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    reader = PdfReader(str(input_pdf_path))
    if reader.is_encrypted:
        reader.decrypt("")

    records: list[dict[str, Any]] = []

    chart_pages_total = 0
    chart_pages_in_scope = 0
    skipped_non_chart_pages = 0
    skipped_out_of_scope_chart_pages = 0
    skipped_no_bullets = 0
    skipped_no_bullets_pages: list[dict[str, Any]] = []

    pdfplumber_doc = pdfplumber.open(str(input_pdf_path)) if pdfplumber is not None else None

    for page_num, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text() or ""
        header = extract_chart_header(page_text)

        if not header:
            skipped_non_chart_pages += 1
            continue

        chart_pages_total += 1
        section, chart = header

        if section not in sections:
            skipped_out_of_scope_chart_pages += 1
            continue

        chart_pages_in_scope += 1

        title = extract_title(page_text, section, chart)
        note_raw, source_raw = extract_note_and_source(page_text)
        note = normalize_note(note_raw)
        source = normalize_source(source_raw)

        locator = f"Chart {section}-{chart}"
        locator_detail = {"section": section, "chart": chart, "page": page_num, "title": title}

        if pdfplumber_doc is not None:
            bullets = extract_bullets_with_coordinates(pdfplumber_doc.pages[page_num - 1])
        else:
            bullets = extract_bullets(page_text)
        if not bullets:
            skipped_no_bullets += 1
            skipped_no_bullets_pages.append({"locator": locator, "page": page_num})
            continue

        for bullet in bullets:
            record = {
                "evidence_id": compute_evidence_id(SOURCE_ID, locator, bullet),
                "source_id": SOURCE_ID,
                "source_org": SOURCE_ORG,
                "source_title": SOURCE_TITLE,
                "source_url": SOURCE_URL,
                "kind": "chart_bullet",
                "locator": locator,
                "locator_detail": locator_detail,
                "exact_text": bullet,
                "source": source,
                "note": note,
                "values": parse_values(bullet),
                "image_path": None,
                "retrieved_at": retrieved_at,
                "content_hash": content_hash,
                "adapter": ADAPTER,
                "adapter_version": ADAPTER_VERSION,
            }
            records.append(record)

    if pdfplumber_doc is not None:
        pdfplumber_doc.close()

    manifest = {
        "adapter": ADAPTER,
        "adapter_version": ADAPTER_VERSION,
        "input_path": str(input_pdf_path),
        "source_url": SOURCE_URL,
        "sections": sections,
        "chart_pages_total": chart_pages_total,
        "chart_pages_in_scope": chart_pages_in_scope,
        "chart_bullet_records": len(records),
        "skips": {
            "non_chart_pages": skipped_non_chart_pages,
            "out_of_scope_chart_pages": skipped_out_of_scope_chart_pages,
            "chart_pages_with_no_bullets": skipped_no_bullets,
            "chart_pages_with_no_bullets_list": skipped_no_bullets_pages,
        },
        "gate": {
            "min_chart_pages_in_scope": 10 if sections == [1] else 50,
            "min_chart_bullet_records": 20 if sections == [1] else 120,
            "passed": (chart_pages_in_scope >= (10 if sections == [1] else 50) and len(records) >= (20 if sections == [1] else 120)),
        },
        "generated_at": retrieved_at,
    }

    return records, manifest


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    """Write JSON rows to a newline-delimited JSON file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def upsert_manifest(path: Path, adapter_manifest: dict[str, Any]) -> None:
    """Insert or replace the MedPAC section inside shared manifest file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}
    else:
        data = {}

    data[ADAPTER] = adapter_manifest
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    """CLI entrypoint for MedPAC extraction from local PDF to evidence JSONL."""
    parser = argparse.ArgumentParser(description="Extract MedPAC Data Book chart bullets into evidence JSONL")
    parser.add_argument(
        "--input",
        default="/Users/aryan/Documents/GitHub/InsightTiles/Data/MedPAC_DataBook_SEC.pdf",
        help="Path to frozen MedPAC PDF",
    )
    parser.add_argument("--output", default="evidence/medpac.jsonl", help="Output JSONL path")
    parser.add_argument("--manifest", default="evidence/manifest.json", help="Manifest path")
    parser.add_argument(
        "--sections",
        default="1",
        help="Comma-separated MedPAC section numbers to process (default: 1 for verification)",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    sections = parse_sections(args.sections)
    records, adapter_manifest = extract_records(input_path, sections)

    if not adapter_manifest["gate"]["passed"]:
        raise RuntimeError(
            "MedPAC adapter gate failed "
            f"(chart_pages_in_scope={adapter_manifest['chart_pages_in_scope']}, "
            f"chart_bullet_records={adapter_manifest['chart_bullet_records']})"
        )

    write_jsonl(Path(args.output), records)
    upsert_manifest(Path(args.manifest), adapter_manifest)

    print(f"wrote {len(records)} records to {args.output}")
    print(f"updated manifest at {args.manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
