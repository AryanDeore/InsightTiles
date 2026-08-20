from __future__ import annotations

import argparse
import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any


SOURCE_ID = "cdc-faststats-older-adult-health"
SOURCE_ORG = "CDC/NCHS"
SOURCE_TITLE = "FastStats - Older Persons Health"
SOURCE_URL = "https://www.cdc.gov/nchs/fastats/older-american-health.htm"
ADAPTER = "cdc"
ADAPTER_VERSION = 1


@dataclass
class Card:
    """One CDC topic card with heading, stat bullets, and source citation."""

    heading: str
    stats: list[str] = field(default_factory=list)
    source_text: str = ""
    source_href: str = ""


class CDCOlderAdultHealthParser(HTMLParser):
    """Parse the Older Adult Health FastStats cards from saved CDC HTML."""

    def __init__(self) -> None:
        """Initialize parser state for card boundaries, bullets, and source links."""
        super().__init__(convert_charrefs=True)
        self.cards: list[Card] = []

        self._in_content_h1 = False
        self._content_h1_text = ""
        self._in_main_content = False
        self._stop_parsing_cards = False

        self._in_h2 = False
        self._h2_text = ""

        self._card_div_depth = 0
        self._current_card: Card | None = None

        self._in_card_header = False
        self._header_text = ""

        self._li_depth = 0
        self._li_text_stack: list[str] = []

        self._in_p = False
        self._p_text = ""

        self._in_source_link = False
        self._source_link_text = ""

    @staticmethod
    def _has_class(attrs: dict[str, str], required: str) -> bool:
        """Return true when the required class substring appears in a tag class attribute."""
        classes = attrs.get("class", "")
        return required in classes

    @staticmethod
    def _clean(text: str) -> str:
        """Normalize whitespace and decode escaped entities in extracted text."""
        return re.sub(r"\s+", " ", unescape(text)).strip()

    def handle_starttag(self, tag: str, attrs_list: list[tuple[str, str | None]]) -> None:
        """Track entry into sections, cards, bullet items, and source citation links."""
        attrs = {k: (v or "") for k, v in attrs_list}

        if tag == "h1" and attrs.get("id") == "content":
            self._in_content_h1 = True
            self._content_h1_text = ""
            return

        if not self._in_main_content or self._stop_parsing_cards:
            if tag == "h2" and self._in_main_content:
                self._in_h2 = True
                self._h2_text = ""
            return

        if tag == "h2":
            self._in_h2 = True
            self._h2_text = ""
            return

        if tag == "div" and self._has_class(attrs, "card mb-3"):
            self._card_div_depth = 1
            self._current_card = None
            return

        if self._card_div_depth > 0:
            if tag == "div":
                self._card_div_depth += 1
                if self._has_class(attrs, "card-header h4 bg-primary"):
                    self._in_card_header = True
                    self._header_text = ""
            elif tag == "li" and self._current_card is not None:
                self._li_depth += 1
                self._li_text_stack.append("")
            elif tag == "p" and self._current_card is not None:
                self._in_p = True
                self._p_text = ""
            elif tag == "a" and self._in_p and self._current_card is not None:
                self._in_source_link = True
                self._source_link_text = ""
                self._current_card.source_href = attrs.get("href", "")

    def handle_endtag(self, tag: str) -> None:
        """Finalize buffered text and emit completed cards when their container closes."""
        if tag == "h1" and self._in_content_h1:
            self._in_content_h1 = False
            if self._clean(self._content_h1_text) == "Older Adult Health":
                self._in_main_content = True
            return

        if tag == "h2" and self._in_h2:
            self._in_h2 = False
            if self._clean(self._h2_text).lower() == "related faststats":
                self._stop_parsing_cards = True
            return

        if not self._in_main_content or self._stop_parsing_cards:
            return

        if self._card_div_depth > 0:
            if tag == "div":
                if self._in_card_header:
                    heading = self._clean(self._header_text)
                    self._in_card_header = False
                    self._header_text = ""
                    self._current_card = Card(heading=heading)
                self._card_div_depth -= 1
                if self._card_div_depth == 0:
                    if self._current_card and self._current_card.heading and self._current_card.stats:
                        self.cards.append(self._current_card)
                    self._current_card = None
            elif tag == "li" and self._li_depth > 0 and self._current_card is not None:
                item = self._clean(self._li_text_stack.pop())
                self._li_depth -= 1
                if item:
                    self._current_card.stats.append(item)
            elif tag == "p" and self._in_p and self._current_card is not None:
                self._in_p = False
                text = self._clean(self._p_text)
                if text.lower().startswith("source:") and self._current_card.source_text:
                    pass
                elif text.lower().startswith("source:"):
                    source_text = re.sub(r"^source:\s*", "", text, flags=re.IGNORECASE).strip()
                    self._current_card.source_text = source_text
            elif tag == "a" and self._in_source_link:
                self._in_source_link = False
                if self._current_card is not None:
                    self._current_card.source_text = self._clean(self._source_link_text)
                    self._source_link_text = ""

    def handle_data(self, data: str) -> None:
        """Buffer text for the active node currently being parsed."""
        if self._in_content_h1:
            self._content_h1_text += data
            return

        if self._in_h2:
            self._h2_text += data

        if not self._in_main_content or self._stop_parsing_cards:
            return

        if self._in_card_header:
            self._header_text += data
            return

        if self._li_depth > 0:
            self._li_text_stack[-1] += data
            return

        if self._in_p:
            self._p_text += data
            if self._in_source_link:
                self._source_link_text += data


def parse_values(text: str) -> list[dict[str, Any]]:
    """Extract obvious percentages and year-based durations from a stat string."""
    values: list[dict[str, Any]] = []
    years = re.findall(r"\b(19\d{2}|20\d{2})\b", text)
    year = int(years[-1]) if len(set(years)) == 1 else None

    for match in re.finditer(r"(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s*%", text):
        value = float(match.group(1).replace(",", ""))
        row: dict[str, Any] = {"value": value, "unit": "percent"}
        if year is not None:
            row["year"] = year
        values.append(row)

    for match in re.finditer(r"(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s+years\b", text, flags=re.IGNORECASE):
        value = float(match.group(1).replace(",", ""))
        row = {"value": value, "unit": "years"}
        if year is not None:
            row["year"] = year
        values.append(row)

    return values


def build_source_note(text: str, href: str) -> str:
    """Build a normalized source note string from citation text and optional URL."""
    text = re.sub(r"\s+", " ", text).strip()
    href = href.strip()
    if text and href:
        return f"Source: {text} ({href})"
    if text:
        return f"Source: {text}"
    if href:
        return f"Source: {href}"
    return ""


def compute_evidence_id(source_id: str, locator: str, exact_text: str) -> str:
    """Create a stable short identifier for an evidence row."""
    payload = f"{source_id}|{locator}|{exact_text}".encode("utf-8")
    return hashlib.sha1(payload).hexdigest()[:16]


def extract_records(input_html_path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Parse CDC HTML into evidence records and a run manifest."""
    html_text = input_html_path.read_text(encoding="utf-8")
    file_bytes = input_html_path.read_bytes()
    content_hash = hashlib.sha256(file_bytes).hexdigest()
    retrieved_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    parser = CDCOlderAdultHealthParser()
    parser.feed(html_text)

    records: list[dict[str, Any]] = []
    topic_count = 0

    for card in parser.cards:
        topic_count += 1
        locator = f"Older Adult Health -> {card.heading}"
        source_note = build_source_note(card.source_text, card.source_href)

        for stat in card.stats:
            exact_text = re.sub(r"\s+", " ", stat).strip()
            record = {
                "evidence_id": compute_evidence_id(SOURCE_ID, locator, exact_text),
                "source_id": SOURCE_ID,
                "source_org": SOURCE_ORG,
                "source_title": SOURCE_TITLE,
                "source_url": SOURCE_URL,
                "kind": "stat",
                "locator": locator,
                "locator_detail": {"topic": card.heading},
                "exact_text": exact_text,
                "source_note": source_note,
                "values": parse_values(exact_text),
                "image_path": None,
                "retrieved_at": retrieved_at,
                "content_hash": content_hash,
                "adapter": ADAPTER,
                "adapter_version": ADAPTER_VERSION,
            }
            records.append(record)

    manifest = {
        "adapter": ADAPTER,
        "adapter_version": ADAPTER_VERSION,
        "input_path": str(input_html_path),
        "source_url": SOURCE_URL,
        "topic_blocks": topic_count,
        "stat_records": len(records),
        "gate": {
            "min_topic_blocks": 8,
            "min_stat_records": 15,
            "passed": topic_count >= 8 and len(records) >= 15,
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
    """Insert or replace the CDC section inside the shared manifest file."""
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
    """CLI entrypoint for CDC extraction from local HTML to JSONL evidence."""
    parser = argparse.ArgumentParser(description="Extract CDC Older Adult Health FastStats into evidence JSONL")
    parser.add_argument(
        "--input",
        default="/Users/aryan/Documents/GitHub/InsightTiles/Data/CDC - Older Persons Health.html",
        help="Path to frozen CDC HTML",
    )
    parser.add_argument("--output", default="evidence/cdc.jsonl", help="Output JSONL path")
    parser.add_argument("--manifest", default="evidence/manifest.json", help="Manifest path")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    records, adapter_manifest = extract_records(input_path)

    if not adapter_manifest["gate"]["passed"]:
        raise RuntimeError(
            "CDC adapter gate failed "
            f"(topic_blocks={adapter_manifest['topic_blocks']}, stat_records={adapter_manifest['stat_records']})"
        )

    write_jsonl(Path(args.output), records)
    upsert_manifest(Path(args.manifest), adapter_manifest)

    print(f"wrote {len(records)} records to {args.output}")
    print(f"updated manifest at {args.manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
