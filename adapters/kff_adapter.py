from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

SOURCE_ID = "kff"
SOURCE_ORG = "KFF"
SOURCE_TITLE = "KFF article"
SOURCE_URL = "https://www.kff.org/"
ADAPTER = "kff"
ADAPTER_VERSION = 1

UTILITY_URL_PATTERNS = [
    re.compile(r"^https?://www\.kff\.org/?$", flags=re.IGNORECASE),
    re.compile(r"/feed/?$", flags=re.IGNORECASE),
    re.compile(r"/about-us(?:/|$)", flags=re.IGNORECASE),
    re.compile(r"/contact-us(?:/|$)", flags=re.IGNORECASE),
    re.compile(r"/privacy-policy(?:/|$)", flags=re.IGNORECASE),
    re.compile(r"/events(?:/|$)", flags=re.IGNORECASE),
    re.compile(r"/faqs(?:/|$)", flags=re.IGNORECASE),
    re.compile(r"/about-state-health-facts(?:/|$)", flags=re.IGNORECASE),
]

POPULATION_KEYWORDS = [
    "medicare",
    "beneficiary",
    "beneficiaries",
    "age 65",
    "65 and older",
    "older adult",
    "older adults",
    "senior",
    "seniors",
    "dual eligible",
    "dually eligible",
    "long-term care",
    "ltss",
    "nursing home",
    "home health",
]

COST_KEYWORDS = [
    "affordability",
    "affordable",
    "out-of-pocket",
    "oop",
    "spending",
    "cost",
    "costs",
    "premium",
    "premiums",
    "deductible",
    "deductibles",
    "coinsurance",
    "copay",
    "copayment",
    "cost sharing",
    "medical debt",
    "financial burden",
    "hardship",
    "coverage gap",
    "underinsurance",
]


class KFFArticleParser(HTMLParser):
    """Extract KFF article title, section headings, paragraphs, and bullets."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.article_title = ""
        self.entries: list[dict[str, str]] = []

        self._in_main_section = False
        self._main_section_depth = 0

        self._in_h1 = False
        self._h1_buf = ""

        self._in_h2 = False
        self._h2_buf = ""
        self._current_section = "Introduction"

        self._in_paragraph = False
        self._paragraph_buf = ""

        self._in_list_item = False
        self._list_item_buf = ""

    @staticmethod
    def _has_class(attrs: dict[str, str], required: str) -> bool:
        return required in attrs.get("class", "")

    @staticmethod
    def _clean(text: str) -> str:
        return re.sub(r"\s+", " ", unescape(text)).strip()

    def handle_starttag(self, tag: str, attrs_list: list[tuple[str, str | None]]) -> None:
        attrs = {k: (v or "") for k, v in attrs_list}

        if tag == "section" and self._has_class(attrs, "wp-block-kff-shared-content-main"):
            self._in_main_section = True
            self._main_section_depth = 1
            return

        if not self._in_main_section:
            return

        if tag == "section":
            self._main_section_depth += 1
            return

        if tag == "h1" and self._has_class(attrs, "post-header__title"):
            self._in_h1 = True
            self._h1_buf = ""
            return

        if tag == "h2" and self._has_class(attrs, "wp-block-heading"):
            self._in_h2 = True
            self._h2_buf = ""
            return

        if tag == "p" and self._has_class(attrs, "wp-block-paragraph"):
            self._in_paragraph = True
            self._paragraph_buf = ""
            return

        if tag == "li" and self._has_class(attrs, "wp-block-list-item"):
            self._in_list_item = True
            self._list_item_buf = ""

    def handle_endtag(self, tag: str) -> None:
        if not self._in_main_section:
            return

        if tag == "section":
            self._main_section_depth -= 1
            if self._main_section_depth <= 0:
                self._in_main_section = False
            return

        if tag == "h1" and self._in_h1:
            self._in_h1 = False
            self.article_title = self._clean(self._h1_buf)
            return

        if tag == "h2" and self._in_h2:
            self._in_h2 = False
            heading = self._clean(self._h2_buf)
            if heading:
                self._current_section = heading
            return

        if tag == "p" and self._in_paragraph:
            self._in_paragraph = False
            text = self._clean(self._paragraph_buf)
            if text:
                self.entries.append({"section": self._current_section, "text": text, "kind": "paragraph"})
            return

        if tag == "li" and self._in_list_item:
            self._in_list_item = False
            text = self._clean(self._list_item_buf)
            if text:
                self.entries.append({"section": self._current_section, "text": text, "kind": "bullet"})

    def handle_data(self, data: str) -> None:
        if self._in_h1:
            self._h1_buf += data
            return
        if self._in_h2:
            self._h2_buf += data
            return
        if self._in_paragraph:
            self._paragraph_buf += data
            return
        if self._in_list_item:
            self._list_item_buf += data


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", unescape(text)).strip()


def strip_tags(html_fragment: str) -> str:
    unescaped = unescape(html_fragment)
    return clean_text(re.sub(r"<[^>]+>", "", unescaped))


def parse_values(text: str) -> list[dict[str, Any]]:
    """Extract obvious percentages, dollar amounts, and counts from a text span."""
    values: list[dict[str, Any]] = []

    years = re.findall(r"\b(19\d{2}|20\d{2})\b", text)
    year = int(years[-1]) if years and len(set(years)) == 1 else None

    for match in re.finditer(r"(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s*%", text):
        value = float(match.group(1).replace(",", ""))
        row: dict[str, Any] = {"value": value, "unit": "percent"}
        if year is not None:
            row["year"] = year
        values.append(row)

    for match in re.finditer(r"\$(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s*(trillion|billion|million)?", text, flags=re.IGNORECASE):
        value = float(match.group(1).replace(",", ""))
        suffix = (match.group(2) or "usd").lower()
        row = {"value": value, "unit": f"usd_{suffix}" if suffix != "usd" else "usd"}
        if year is not None:
            row["year"] = year
        values.append(row)

    for match in re.finditer(r"\b(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s+(million|billion)\b", text, flags=re.IGNORECASE):
        value = float(match.group(1).replace(",", ""))
        row = {"value": value, "unit": match.group(2).lower()}
        if year is not None:
            row["year"] = year
        values.append(row)

    return values


def compute_evidence_id(source_id: str, locator: str, exact_text: str, source_url: str = "") -> str:
    payload = f"{source_id}|{source_url}|{locator}|{exact_text}".encode("utf-8")
    return hashlib.sha1(payload).hexdigest()[:16]


def _extract_jsonld_figure_numbers(html_text: str) -> dict[str, str]:
    """Map embed ids to figure labels using per-chart JSON-LD Dataset blocks."""

    def _walk(node: Any, out: dict[str, str]) -> None:
        if isinstance(node, list):
            for item in node:
                _walk(item, out)
            return

        if not isinstance(node, dict):
            return

        if node.get("@type") == "Dataset":
            dataset_id = str(node.get("@id", ""))
            if dataset_id.startswith("#"):
                embed_id = dataset_id[1:]
                for prop in node.get("additionalProperty", []):
                    if not isinstance(prop, dict):
                        continue
                    if str(prop.get("name", "")).strip() == "figureNumber":
                        figure = clean_text(str(prop.get("value", "")))
                        if figure:
                            out[embed_id] = figure

        for value in node.values():
            if isinstance(value, (dict, list)):
                _walk(value, out)

    figure_by_embed_id: dict[str, str] = {}
    script_re = re.compile(r"<script\s+type=\"application/ld\+json\"[^>]*>(?P<body>.*?)</script>", flags=re.IGNORECASE | re.DOTALL)

    for match in script_re.finditer(html_text):
        payload = match.group("body").strip()
        if not payload:
            continue
        try:
            parsed = json.loads(payload)
        except json.JSONDecodeError:
            continue
        _walk(parsed, figure_by_embed_id)

    return figure_by_embed_id


def extract_figure_metadata(html_text: str) -> list[dict[str, str]]:
    """Extract figure number, chart id, title, and notes from embed + metadata blocks."""
    embeds: list[dict[str, str]] = []
    figure_by_embed_id = _extract_jsonld_figure_numbers(html_text)

    embed_re = re.compile(
        r"<div\s+[^>]*id=\"(?P<embed_id>(?:datawrapper-embed-[^\"]+|flourish-visualisation-[^\"]+))\"[^>]*"
        r"aria-describedby=\"(?P<meta_id>[^\"]+)\"[^>]*>(?P<body>.*?)</div>",
        flags=re.IGNORECASE | re.DOTALL,
    )

    metadata_re = re.compile(
        r"<div\s+class=\"screen-reader-text\s+(?:datawrapper|flourish)-chart-metadata\"\s+id=\"(?P<meta_id>[^\"]+)\">(?P<body>.*?)</div>",
        flags=re.IGNORECASE | re.DOTALL,
    )

    metadata_by_id: dict[str, list[str]] = {}
    for match in metadata_re.finditer(html_text):
        meta_id = match.group("meta_id")
        body = match.group("body")
        paragraphs = [strip_tags(p) for p in re.findall(r"<p>(.*?)</p>", body, flags=re.IGNORECASE | re.DOTALL)]
        paragraphs = [p for p in paragraphs if p]
        metadata_by_id[meta_id] = paragraphs

    previous_embed_end = 0
    for match in embed_re.finditer(html_text):
        embed_id = match.group("embed_id")
        meta_id = match.group("meta_id")
        embed_body = match.group("body")

        figure_match = re.search(r"Figure\s+\d+", strip_tags(embed_body), flags=re.IGNORECASE)
        figure = figure_match.group(0) if figure_match else figure_by_embed_id.get(embed_id, "")
        if not figure:
            context = strip_tags(html_text[previous_embed_end: match.start()])
            refs = re.findall(r"\bFigure\s+\d+\b", context, flags=re.IGNORECASE)
            if refs:
                figure = clean_text(refs[-1])

        provider = "datawrapper" if embed_id.startswith("datawrapper-embed-") else "flourish"
        chart_id = embed_id.replace("datawrapper-embed-", "").replace("flourish-visualisation-", "")

        paragraphs = metadata_by_id.get(meta_id, [])
        title = paragraphs[0] if paragraphs else ""
        source_note = " | ".join(paragraphs[1:]) if len(paragraphs) > 1 else ""

        embeds.append(
            {
                "figure": figure,
                "provider": provider,
                "chart_id": chart_id,
                "metadata_id": meta_id,
                "title": title,
                "source_note": source_note,
            }
        )
        previous_embed_end = match.end()

    return embeds


def extract_records(input_html_path: Path, source_url: str | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    html_text = input_html_path.read_text(encoding="utf-8")
    file_bytes = input_html_path.read_bytes()
    content_hash = hashlib.sha256(file_bytes).hexdigest()
    retrieved_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    parser = KFFArticleParser()
    parser.feed(html_text)

    resolved_source_url = source_url or SOURCE_URL
    resolved_source_title = parser.article_title or SOURCE_TITLE

    section_headings = sorted({entry["section"] for entry in parser.entries if entry["section"] != "Introduction"})
    records: list[dict[str, Any]] = []

    for entry in parser.entries:
        locator = entry["section"] if entry["section"] == "Introduction" else f"§{entry['section']}"
        exact_text = clean_text(entry["text"])
        figure_refs = sorted(
            {clean_text(m) for m in re.findall(r"\bFigure\s+\d+\b", exact_text, flags=re.IGNORECASE)},
            key=lambda label: int(re.search(r"\d+", label).group(0)) if re.search(r"\d+", label) else 0,
        )

        record = {
            "evidence_id": compute_evidence_id(SOURCE_ID, locator, exact_text, resolved_source_url),
            "source_id": SOURCE_ID,
            "source_org": SOURCE_ORG,
            "source_title": resolved_source_title,
            "source_url": resolved_source_url,
            "kind": "prose",
            "locator": locator,
            "locator_detail": {
                "article_title": parser.article_title,
                "section": entry["section"],
                "text_kind": entry["kind"],
                "figure_refs": figure_refs,
            },
            "exact_text": exact_text,
            "source_note": "",
            "values": parse_values(exact_text),
            "image_path": None,
            "retrieved_at": retrieved_at,
            "content_hash": content_hash,
            "adapter": ADAPTER,
            "adapter_version": ADAPTER_VERSION,
        }
        records.append(record)

    figures = extract_figure_metadata(html_text)
    unresolved_figures: list[dict[str, str]] = []

    for fig in figures:
        title = clean_text(fig["title"])
        locator = fig["figure"] or f"chart:{fig['chart_id']}"

        if not title or re.fullmatch(r"Figure\s+\d+", title, flags=re.IGNORECASE):
            unresolved_figures.append(
                {
                    "locator": locator,
                    "chart_id": fig["chart_id"],
                    "provider": fig["provider"],
                    "reason": "missing_or_placeholder_title",
                }
            )
            continue

        figure_record = {
            "evidence_id": compute_evidence_id(SOURCE_ID, locator, title, resolved_source_url),
            "source_id": SOURCE_ID,
            "source_org": SOURCE_ORG,
            "source_title": resolved_source_title,
            "source_url": resolved_source_url,
            "kind": "chart_title",
            "locator": locator,
            "locator_detail": {
                "article_title": parser.article_title,
                "figure": fig["figure"],
                "chart_id": fig["chart_id"],
                "provider": fig["provider"],
                "metadata_id": fig["metadata_id"],
            },
            "exact_text": title,
            "source_note": fig["source_note"],
            "values": parse_values(title),
            "image_path": None,
            "retrieved_at": retrieved_at,
            "content_hash": content_hash,
            "adapter": ADAPTER,
            "adapter_version": ADAPTER_VERSION,
        }
        records.append(figure_record)

    prose_count = sum(1 for r in records if r["kind"] == "prose")
    chart_count = sum(1 for r in records if r["kind"] == "chart_title")

    figure_refs_mentioned_all = [
        ref
        for row in records
        if row["kind"] == "prose"
        for ref in row.get("locator_detail", {}).get("figure_refs", [])
    ]
    figure_refs_mentioned_unique = sorted(
        set(figure_refs_mentioned_all),
        key=lambda label: int(re.search(r"\d+", label).group(0)) if re.search(r"\d+", label) else 0,
    )
    figure_locators_from_records = {
        row["locator"]
        for row in records
        if row["kind"] == "chart_title" and re.fullmatch(r"Figure\s+\d+", row["locator"], flags=re.IGNORECASE)
    }
    figure_locators_from_page = {
        clean_text(m)
        for m in re.findall(r"\bFigure\s+\d+\b", html_text, flags=re.IGNORECASE)
    }
    figure_locators_available = sorted(
        figure_locators_from_records | figure_locators_from_page,
        key=lambda label: int(re.search(r"\d+", label).group(0)) if re.search(r"\d+", label) else 0,
    )

    available_set = set(figure_locators_available)
    mentioned_set = set(figure_refs_mentioned_unique)
    resolved_figure_refs = [ref for ref in figure_refs_mentioned_unique if ref in available_set]
    unresolved_figure_refs = [ref for ref in figure_refs_mentioned_unique if ref not in available_set]
    unreferenced_figures = [fig for fig in figure_locators_available if fig not in mentioned_set]

    manifest = {
        "adapter": ADAPTER,
        "adapter_version": ADAPTER_VERSION,
        "input_path": str(input_html_path),
        "source_url": resolved_source_url,
        "article_title": parser.article_title,
        "section_heading_count": len(section_headings),
        "prose_records": prose_count,
        "chart_title_records": chart_count,
        "record_count": len(records),
        "skips": {
            "unresolved_figures": unresolved_figures,
        },
        "figure_links": {
            "mentions_total": len(figure_refs_mentioned_all),
            "mentions_unique": len(figure_refs_mentioned_unique),
            "mentions_unique_list": figure_refs_mentioned_unique,
            "figures_available": len(figure_locators_available),
            "figures_available_list": figure_locators_available,
            "figures_from_chart_records": sorted(figure_locators_from_records),
            "figures_from_page_labels": sorted(figure_locators_from_page),
            "resolved_unique": len(resolved_figure_refs),
            "resolved_unique_list": resolved_figure_refs,
            "unresolved_unique": len(unresolved_figure_refs),
            "unresolved_unique_list": unresolved_figure_refs,
            "unreferenced_figures": unreferenced_figures,
        },
        "gate": {
            "min_section_heading_count": 1,
            "min_prose_records": 1,
            "no_unresolved_figures": len(unresolved_figures) == 0,
            "no_unresolved_figure_refs": len(unresolved_figure_refs) == 0,
            "passed": (
                len(section_headings) >= 1
                and prose_count >= 1
                and len(unresolved_figures) == 0
                and len(unresolved_figure_refs) == 0
            ),
        },
        "generated_at": retrieved_at,
    }

    return records, manifest


def parse_sitemap(sitemap_xml: str) -> list[dict[str, str]]:
    root = ET.fromstring(sitemap_xml)
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}

    urls: list[dict[str, str]] = []
    for url_node in root.findall("sm:url", ns):
        loc = (url_node.findtext("sm:loc", default="", namespaces=ns) or "").strip()
        lastmod = (url_node.findtext("sm:lastmod", default="", namespaces=ns) or "").strip()
        if not loc:
            continue
        urls.append({"url": loc, "lastmod": lastmod})
    return urls


def slug_from_url(url: str) -> str:
    parsed = urlparse(url)
    parts = [p for p in parsed.path.strip("/").split("/") if p]
    candidate = parts[-1] if parts else "index"
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", candidate).strip("-")
    return slug or "index"


def fetch_text(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "InsightTiles/1.0 (+https://www.kff.org/)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def load_dotenv(dotenv_path: Path = Path(".env")) -> dict[str, str]:
    if not dotenv_path.exists():
        return {}

    loaded: dict[str, str] = {}
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if not key:
            continue

        loaded[key] = value
        os.environ.setdefault(key, value)

    return loaded


def crawl_kff_with_tavily_map(
    domain_url: str,
    index_path: Path,
    raw_dir: Path,
    max_articles: int | None = None,
    max_depth: int = 3,
    api_key_env: str = "TAVILY_MAP",
    timeout: int = 30,
    verbose: bool = False,
) -> dict[str, Any]:
    retrieved_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    load_dotenv()
    api_key = os.getenv(api_key_env, "").strip()
    if not api_key:
        raise RuntimeError(f"Missing Tavily API key in environment variable: {api_key_env}")

    try:
        from tavily import TavilyClient
    except ModuleNotFoundError as exc:  # pragma: no cover - dependency guard
        raise ModuleNotFoundError("tavily-python is required. Install with: python3 -m pip install tavily-python") from exc

    tavily_client = TavilyClient(api_key=api_key)
    response = tavily_client.map(domain_url, max_depth=max_depth)

    urls = response.get("results") or response.get("urls") or []
    normalized_urls: list[str] = []
    for u in urls:
        if isinstance(u, str):
            normalized_urls.append(u.strip())
        elif isinstance(u, dict):
            candidate = str(u.get("url", "")).strip()
            if candidate:
                normalized_urls.append(candidate)

    normalized_urls = [u for u in normalized_urls if u]
    normalized_urls = sorted(set(normalized_urls))

    if max_articles is not None:
        normalized_urls = normalized_urls[:max_articles]

    if verbose:
        print(f"[crawl-map] discovered {len(normalized_urls)} urls after dedupe and filters")

    raw_dir.mkdir(parents=True, exist_ok=True)
    index_rows: list[dict[str, Any]] = []

    total = len(normalized_urls)
    for i, url in enumerate(normalized_urls, start=1):
        if verbose:
            print(f"[crawl-map] {i}/{total} fetching {url}")

        slug = slug_from_url(url)
        url_hash = hashlib.sha1(url.encode("utf-8")).hexdigest()[:8]
        raw_path = raw_dir / f"{slug}--{url_hash}.html"

        row: dict[str, Any] = {
            "url": url,
            "lastmod": "",
            "slug": slug,
            "raw_path": str(raw_path),
            "status": "failed",
            "http_status": None,
            "content_hash": None,
            "fetched_at": retrieved_at,
            "error": None,
            "discovered_by": "tavily_map",
            "map_depth": max_depth,
        }

        try:
            req = urllib.request.Request(url, headers={"User-Agent": "InsightTiles/1.0 (+https://www.kff.org/)"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body_bytes = resp.read()
                row["http_status"] = int(resp.status)

            raw_path.write_bytes(body_bytes)
            row["content_hash"] = hashlib.sha256(body_bytes).hexdigest()
            row["status"] = "fetched"
        except Exception as exc:  # pragma: no cover - network-dependent path
            row["error"] = str(exc)

        if verbose:
            status = row["status"]
            code = row["http_status"]
            msg = f"[crawl-map] {i}/{total} {status}"
            if code is not None:
                msg += f" http={code}"
            if row["error"]:
                msg += f" error={row['error']}"
            print(msg)

        index_rows.append(row)

    write_jsonl(index_path, index_rows)

    fetched_count = sum(1 for r in index_rows if r["status"] == "fetched")
    failed_count = len(index_rows) - fetched_count

    return {
        "adapter": ADAPTER,
        "adapter_version": ADAPTER_VERSION,
        "mode": "crawl_map",
        "domain_url": domain_url,
        "max_depth": max_depth,
        "api_key_env": api_key_env,
        "max_articles": max_articles,
        "index_path": str(index_path),
        "raw_dir": str(raw_dir),
        "urls_selected": len(index_rows),
        "urls_fetched": fetched_count,
        "urls_failed": failed_count,
        "generated_at": retrieved_at,
    }


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rows.append(json.loads(line))
    return rows


def upsert_manifest(path: Path, adapter_manifest: dict[str, Any]) -> None:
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


def crawl_kff(
    sitemap_url: str,
    index_path: Path,
    raw_dir: Path,
    since: str | None = None,
    max_articles: int | None = None,
    timeout: int = 30,
    verbose: bool = False,
    workers: int = 1,
) -> dict[str, Any]:
    retrieved_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    sitemap_xml = fetch_text(sitemap_url, timeout=timeout)
    entries = parse_sitemap(sitemap_xml)

    if since:
        entries = [e for e in entries if e["lastmod"][:10] >= since]

    if max_articles is not None:
        entries = entries[:max_articles]

    if verbose:
        print(f"[crawl] discovered {len(entries)} urls from sitemap")

    raw_dir.mkdir(parents=True, exist_ok=True)

    def _fetch_one(item_with_idx: tuple[int, dict[str, str]]) -> dict[str, Any]:
        i, item = item_with_idx
        url = item["url"]
        lastmod = item["lastmod"]
        slug = slug_from_url(url)
        url_hash = hashlib.sha1(url.encode("utf-8")).hexdigest()[:8]
        raw_path = raw_dir / f"{slug}--{url_hash}.html"

        row: dict[str, Any] = {
            "url": url,
            "lastmod": lastmod,
            "slug": slug,
            "raw_path": str(raw_path),
            "status": "failed",
            "http_status": None,
            "content_hash": None,
            "fetched_at": retrieved_at,
            "error": None,
            "crawl_index": i,
        }

        try:
            req = urllib.request.Request(url, headers={"User-Agent": "InsightTiles/1.0 (+https://www.kff.org/)"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body_bytes = resp.read()
                row["http_status"] = int(resp.status)

            raw_path.write_bytes(body_bytes)
            row["content_hash"] = hashlib.sha256(body_bytes).hexdigest()
            row["status"] = "fetched"
        except Exception as exc:  # pragma: no cover - network-dependent path
            row["error"] = str(exc)

        return row

    total = len(entries)
    indexed_entries = list(enumerate(entries, start=1))

    if workers <= 1:
        index_rows = []
        for item_with_idx in indexed_entries:
            i, item = item_with_idx
            if verbose:
                print(f"[crawl] {i}/{total} fetching {item['url']}")
            row = _fetch_one(item_with_idx)
            if verbose:
                status = row["status"]
                code = row["http_status"]
                msg = f"[crawl] {i}/{total} {status}"
                if code is not None:
                    msg += f" http={code}"
                if row["error"]:
                    msg += f" error={row['error']}"
                print(msg)
            index_rows.append(row)
    else:
        index_rows = []
        if verbose:
            print(f"[crawl] using thread pool with workers={workers}")
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
            futures = [executor.submit(_fetch_one, item_with_idx) for item_with_idx in indexed_entries]
            for future in concurrent.futures.as_completed(futures):
                row = future.result()
                i = int(row.get("crawl_index", 0))
                if verbose:
                    status = row["status"]
                    code = row["http_status"]
                    msg = f"[crawl] {i}/{total} {status}"
                    if code is not None:
                        msg += f" http={code}"
                    if row["error"]:
                        msg += f" error={row['error']}"
                    print(msg)
                index_rows.append(row)

        index_rows.sort(key=lambda r: int(r.get("crawl_index", 0)))
        for row in index_rows:
            row.pop("crawl_index", None)

    write_jsonl(index_path, index_rows)

    fetched_count = sum(1 for r in index_rows if r["status"] == "fetched")
    failed_count = len(index_rows) - fetched_count

    return {
        "adapter": ADAPTER,
        "adapter_version": ADAPTER_VERSION,
        "mode": "crawl",
        "sitemap_url": sitemap_url,
        "since": since,
        "max_articles": max_articles,
        "index_path": str(index_path),
        "raw_dir": str(raw_dir),
        "urls_selected": len(index_rows),
        "urls_fetched": fetched_count,
        "urls_failed": failed_count,
        "generated_at": retrieved_at,
    }


def is_utility_url(url: str) -> bool:
    return any(pattern.search(url) for pattern in UTILITY_URL_PATTERNS)


def _count_keyword_hits(text: str, keywords: list[str]) -> tuple[int, list[str]]:
    hits: list[str] = []
    lowered = text.lower()
    for keyword in keywords:
        if keyword in lowered:
            hits.append(keyword)
    return len(hits), sorted(set(hits))


def classify_article_like(url: str, raw_path: Path) -> tuple[bool, list[str], dict[str, Any]]:
    reasons: list[str] = []

    if is_utility_url(url):
        reasons.append("utility_url_pattern")

    if not raw_path.exists():
        reasons.append("missing_raw_file")
        return False, reasons, {
            "is_article": False,
            "is_mission_relevant": False,
            "population_hits": [],
            "cost_hits": [],
            "population_score": 0,
            "cost_score": 0,
        }

    html = raw_path.read_text(encoding="utf-8", errors="replace")
    html_lower = html.lower()

    has_og_article = 'property="og:type" content="article"' in html_lower or "property='og:type' content='article'" in html_lower
    has_schema_article = '"@type":"article"' in html_lower or '"@type": "article"' in html_lower
    has_main_container = "wp-block-kff-shared-content-main" in html
    has_h1_title = "post-header__title" in html

    if has_og_article:
        reasons.append("og_article")
    if has_schema_article:
        reasons.append("schema_article")
    if has_main_container:
        reasons.append("main_content_container")
    if has_h1_title:
        reasons.append("h1_title")

    h1_match = re.search(r"<h1[^>]*>(.*?)</h1>", html, flags=re.IGNORECASE | re.DOTALL)
    title_text = strip_tags(h1_match.group(1)) if h1_match else ""

    paragraph_matches = re.findall(r"<p[^>]*>(.*?)</p>", html, flags=re.IGNORECASE | re.DOTALL)
    intro_text = " ".join(strip_tags(p) for p in paragraph_matches[:4])
    analysis_text = f"{title_text} {intro_text}".strip()

    pop_score, pop_hits = _count_keyword_hits(analysis_text, POPULATION_KEYWORDS)
    cost_score, cost_hits = _count_keyword_hits(analysis_text, COST_KEYWORDS)

    is_mission_relevant = pop_score > 0 and cost_score > 0
    if is_mission_relevant:
        reasons.append("mission_relevant")

    is_article = (not is_utility_url(url)) and has_main_container and has_h1_title and (has_og_article or has_schema_article)
    selected = is_article and is_mission_relevant

    diagnostics = {
        "is_article": is_article,
        "is_mission_relevant": is_mission_relevant,
        "population_hits": pop_hits,
        "cost_hits": cost_hits,
        "population_score": pop_score,
        "cost_score": cost_score,
    }

    return selected, reasons, diagnostics


def select_kff_index(
    index_path: Path,
    selected_index_path: Path,
    rejected_index_path: Path,
    max_articles: int | None = None,
    verbose: bool = False,
) -> dict[str, Any]:
    retrieved_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    rows = [r for r in read_jsonl(index_path) if r.get("status") == "fetched"]

    if max_articles is not None:
        rows = rows[:max_articles]

    if verbose:
        print(f"[select] evaluating {len(rows)} fetched urls")

    selected_rows: list[dict[str, Any]] = []
    total = len(rows)
    for i, row in enumerate(rows, start=1):
        url = str(row.get("url", ""))
        raw_path = Path(str(row.get("raw_path", "")))
        selected, reasons, diagnostics = classify_article_like(url, raw_path)

        ordered: dict[str, Any] = {
            "url": url,
            "selected": selected,
            "selection_reasons": reasons,
            "mission_relevant": diagnostics["is_mission_relevant"],
            "population_hits": diagnostics["population_hits"],
            "cost_hits": diagnostics["cost_hits"],
            "population_score": diagnostics["population_score"],
            "cost_score": diagnostics["cost_score"],
        }
        for key, value in row.items():
            if key in ordered:
                continue
            ordered[key] = value

        selected_rows.append(ordered)

        if verbose:
            status = "selected" if selected else "rejected"
            print(f"[select] {i}/{total} {status} {url}")
            if not selected and reasons:
                print(f"[select] {i}/{total} reasons={reasons}")

    accepted_rows = [r for r in selected_rows if r.get("selected") is True]
    rejected_rows = [r for r in selected_rows if r.get("selected") is not True]

    write_jsonl(selected_index_path, accepted_rows)
    write_jsonl(rejected_index_path, rejected_rows)

    selected_count = len(accepted_rows)
    dropped_count = len(rejected_rows)

    if verbose:
        print(f"[select] selected={selected_count} rejected={dropped_count}")
        print(f"[select] wrote selected index: {selected_index_path}")
        print(f"[select] wrote rejected index: {rejected_index_path}")

    return {
        "adapter": ADAPTER,
        "adapter_version": ADAPTER_VERSION,
        "mode": "select",
        "index_path": str(index_path),
        "selected_index_path": str(selected_index_path),
        "rejected_index_path": str(rejected_index_path),
        "max_articles": max_articles,
        "articles_considered": len(selected_rows),
        "articles_selected": selected_count,
        "articles_dropped": dropped_count,
        "generated_at": retrieved_at,
    }


def dedupe_records(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    seen: set[tuple[str, str, str, str]] = set()
    out: list[dict[str, Any]] = []

    for row in rows:
        key = (
            str(row.get("source_url", "")),
            str(row.get("kind", "")),
            str(row.get("locator", "")),
            str(row.get("exact_text", "")),
        )
        if key in seen:
            continue
        seen.add(key)
        out.append(row)

    removed = len(rows) - len(out)
    return out, removed


def extract_kff_from_index(
    index_path: Path,
    output_path: Path,
    max_articles: int | None = None,
    selected_only: bool = True,
    verbose: bool = False,
) -> dict[str, Any]:
    retrieved_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    base_rows = [r for r in read_jsonl(index_path) if r.get("status") == "fetched"]

    if selected_only and any("selected" in r for r in base_rows):
        index_rows = [r for r in base_rows if r.get("selected") is True]
    else:
        index_rows = base_rows

    if max_articles is not None:
        index_rows = index_rows[:max_articles]

    if verbose:
        print(f"[extract] loaded {len(base_rows)} fetched rows from index")
        print(f"[extract] selected_only={selected_only} -> processing {len(index_rows)} rows")

    all_records: list[dict[str, Any]] = []
    article_manifests: list[dict[str, Any]] = []
    failed_articles: list[dict[str, str]] = []

    total = len(index_rows)
    for i, row in enumerate(index_rows, start=1):
        input_path = Path(str(row.get("raw_path", "")))
        source_url = str(row.get("url", ""))

        if verbose:
            print(f"[extract] {i}/{total} processing {source_url}")

        if not input_path.exists():
            failed_articles.append({"url": source_url, "reason": f"missing_input_file:{input_path}"})
            if verbose:
                print(f"[extract] {i}/{total} failed missing_input_file:{input_path}")
            continue

        try:
            records, article_manifest = extract_records(input_path, source_url=source_url)
            article_manifests.append(article_manifest)
            all_records.extend(records)
            if verbose:
                print(
                    f"[extract] {i}/{total} ok records={article_manifest.get('record_count', len(records))} "
                    f"unresolved_refs={article_manifest.get('figure_links', {}).get('unresolved_unique', 0)}"
                )
        except Exception as exc:  # pragma: no cover - defensive
            failed_articles.append({"url": source_url, "reason": str(exc)})
            if verbose:
                print(f"[extract] {i}/{total} failed error={exc}")

    records_before_dedupe = len(all_records)
    all_records, deduped_removed = dedupe_records(all_records)
    records_after_dedupe = len(all_records)

    write_jsonl(output_path, all_records)

    total_unresolved_figures = sum(len(m["skips"]["unresolved_figures"]) for m in article_manifests)
    total_unresolved_refs = sum(m["figure_links"]["unresolved_unique"] for m in article_manifests)

    if verbose:
        print(
            f"[extract] processed={len(article_manifests)} failed={len(failed_articles)} "
            f"records_before_dedupe={records_before_dedupe} records_after_dedupe={records_after_dedupe} "
            f"deduped_removed={deduped_removed} unresolved_figures={total_unresolved_figures} "
            f"unresolved_refs={total_unresolved_refs}"
        )
        print(f"[extract] wrote evidence file: {output_path}")

    adapter_manifest: dict[str, Any] = {
        "adapter": ADAPTER,
        "adapter_version": ADAPTER_VERSION,
        "mode": "extract",
        "index_path": str(index_path),
        "output_path": str(output_path),
        "max_articles": max_articles,
        "selected_only": selected_only,
        "articles_in_index": len(read_jsonl(index_path)),
        "articles_selected": len(index_rows),
        "articles_processed": len(article_manifests),
        "articles_failed": len(failed_articles),
        "failed_articles": failed_articles,
        "record_count": len(all_records),
        "records_before_dedupe": records_before_dedupe,
        "records_after_dedupe": records_after_dedupe,
        "deduped_removed": deduped_removed,
        "prose_records": sum(1 for r in all_records if r["kind"] == "prose"),
        "chart_title_records": sum(1 for r in all_records if r["kind"] == "chart_title"),
        "skips": {
            "unresolved_figures_total": total_unresolved_figures,
            "unresolved_figure_refs_total": total_unresolved_refs,
        },
        "gate": {
            "min_articles_processed": 1,
            "min_records": 10,
            "no_failed_articles": len(failed_articles) == 0,
            "no_unresolved_figures": total_unresolved_figures == 0,
            "no_unresolved_figure_refs": total_unresolved_refs == 0,
            "passed": (
                len(article_manifests) >= 1
                and len(all_records) >= 10
                and len(failed_articles) == 0
                and total_unresolved_figures == 0
                and total_unresolved_refs == 0
            ),
        },
        "articles": [
            {
                "source_url": m.get("source_url", ""),
                "article_title": m.get("article_title", ""),
                "record_count": m.get("record_count", 0),
                "figure_links": m.get("figure_links", {}),
                "gate": m.get("gate", {}),
            }
            for m in article_manifests
        ],
        "generated_at": retrieved_at,
    }

    return adapter_manifest


def run_single_file(input_path: Path, output_path: Path, manifest_path: Path, source_url: str | None = None) -> int:
    records, adapter_manifest = extract_records(input_path, source_url=source_url)
    write_jsonl(output_path, records)
    upsert_manifest(manifest_path, adapter_manifest)

    if not adapter_manifest["gate"]["passed"]:
        raise RuntimeError(
            "KFF adapter gate failed "
            f"(section_heading_count={adapter_manifest['section_heading_count']}, "
            f"prose_records={adapter_manifest['prose_records']}, "
            f"chart_title_records={adapter_manifest['chart_title_records']}, "
            f"unresolved_figures={len(adapter_manifest['skips']['unresolved_figures'])}, "
            f"unresolved_figure_refs={adapter_manifest['figure_links']['unresolved_unique']})"
        )

    print(f"wrote {len(records)} records to {output_path}")
    print(f"updated manifest at {manifest_path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="KFF adapter: crawl sitemap and extract evidence")
    subparsers = parser.add_subparsers(dest="command")

    crawl_parser = subparsers.add_parser("crawl", help="Fetch KFF sitemap URLs and freeze raw HTML")
    crawl_parser.add_argument("--sitemap", default="https://www.kff.org/sitemap.xml", help="KFF sitemap URL")
    crawl_parser.add_argument("--index", default="Data/kff/sitemap.jsonl", help="Index JSONL path")
    crawl_parser.add_argument("--raw-dir", default="Data/kff/articles", help="Directory to store frozen article HTML")
    crawl_parser.add_argument("--since", default=None, help="Optional YYYY-MM-DD lastmod lower bound")
    crawl_parser.add_argument("--max-articles", type=int, default=None, help="Optional max URLs to crawl")
    crawl_parser.add_argument("--timeout", type=int, default=30, help="HTTP timeout seconds")
    crawl_parser.add_argument("--workers", type=int, default=1, help="Number of concurrent fetch workers")
    crawl_parser.add_argument("--verbose", action="store_true", default=False, help="Print per-URL crawl progress")
    crawl_parser.add_argument("--manifest", default="evidence/manifest.json", help="Manifest path")

    crawl_map_parser = subparsers.add_parser("crawl-map", help="Use Tavily map endpoint and freeze raw HTML")
    crawl_map_parser.add_argument("--domain", default="https://www.kff.org", help="Domain root URL for Tavily map")
    crawl_map_parser.add_argument("--index", default="Data/kff/map.index.jsonl", help="Index JSONL path")
    crawl_map_parser.add_argument("--raw-dir", default="Data/kff/articles", help="Directory to store frozen article HTML")
    crawl_map_parser.add_argument("--max-articles", type=int, default=None, help="Optional max URLs to fetch")
    crawl_map_parser.add_argument("--max-depth", type=int, default=3, help="Map crawl depth")
    crawl_map_parser.add_argument("--api-key-env", default="TAVILY_MAP", help="Environment variable name for Tavily API key")
    crawl_map_parser.add_argument("--timeout", type=int, default=30, help="HTTP timeout seconds")
    crawl_map_parser.add_argument("--verbose", action="store_true", default=False, help="Print per-URL crawl progress")
    crawl_map_parser.add_argument("--manifest", default="evidence/manifest.json", help="Manifest path")

    select_parser = subparsers.add_parser("select", help="Select article-like KFF pages from a crawl index")
    select_parser.add_argument("--index", default="Data/kff/map.index.jsonl", help="Input crawl index JSONL")
    select_parser.add_argument("--selected-index", default="Data/kff/selected.index.jsonl", help="Output selected-only index JSONL")
    select_parser.add_argument("--rejected-index", default="Data/kff/rejected.index.jsonl", help="Output rejected-only index JSONL")
    select_parser.add_argument("--manifest", default="evidence/manifest.json", help="Manifest path")
    select_parser.add_argument("--max-articles", type=int, default=None, help="Optional max articles to consider")
    select_parser.add_argument("--verbose", action="store_true", default=False, help="Print per-URL selection progress")

    extract_parser = subparsers.add_parser("extract", help="Extract evidence from frozen KFF article HTML")
    extract_parser.add_argument("--index", default="Data/kff/sitemap.jsonl", help="Index JSONL path from crawl/select")
    extract_parser.add_argument("--output", default="evidence/kff.jsonl", help="Output evidence JSONL path")
    extract_parser.add_argument("--manifest", default="evidence/manifest.json", help="Manifest path")
    extract_parser.add_argument("--max-articles", type=int, default=None, help="Optional max articles to extract")
    extract_parser.add_argument("--selected-only", action="store_true", default=False, help="When index has selected flags, keep only selected rows")
    extract_parser.add_argument("--verbose", action="store_true", default=False, help="Print per-URL extraction progress")

    parser.add_argument(
        "--input",
        default="Data/kff/key-facts-about-health-care-affordability-for-people-with-medicare.html",
        help="Single-file mode input HTML path (used when no subcommand is provided)",
    )
    parser.add_argument("--output", default="evidence/kff.jsonl", help="Single-file mode output JSONL path")
    parser.add_argument("--manifest", default="evidence/manifest.json", help="Single-file mode manifest path")
    parser.add_argument("--source-url", default=None, help="Single-file mode source URL override")

    args = parser.parse_args()

    if args.command == "crawl":
        crawl_manifest = crawl_kff(
            sitemap_url=args.sitemap,
            index_path=Path(args.index),
            raw_dir=Path(args.raw_dir),
            since=args.since,
            max_articles=args.max_articles,
            timeout=args.timeout,
            verbose=args.verbose,
            workers=max(1, int(args.workers)),
        )
        upsert_manifest(Path(args.manifest), crawl_manifest)
        print(f"wrote crawl index to {args.index}")
        print(f"updated manifest at {args.manifest}")
        return 0

    if args.command == "crawl-map":
        crawl_manifest = crawl_kff_with_tavily_map(
            domain_url=args.domain,
            index_path=Path(args.index),
            raw_dir=Path(args.raw_dir),
            max_articles=args.max_articles,
            max_depth=args.max_depth,
            api_key_env=args.api_key_env,
            timeout=args.timeout,
            verbose=args.verbose,
        )
        upsert_manifest(Path(args.manifest), crawl_manifest)
        print(f"wrote crawl-map index to {args.index}")
        print(f"updated manifest at {args.manifest}")
        return 0

    if args.command == "select":
        select_manifest = select_kff_index(
            index_path=Path(args.index),
            selected_index_path=Path(args.selected_index),
            rejected_index_path=Path(args.rejected_index),
            max_articles=args.max_articles,
            verbose=args.verbose,
        )
        upsert_manifest(Path(args.manifest), select_manifest)
        print(f"wrote selected index to {args.selected_index}")
        print(f"wrote rejected index to {args.rejected_index}")
        print(f"updated manifest at {args.manifest}")
        return 0

    if args.command == "extract":
        adapter_manifest = extract_kff_from_index(
            index_path=Path(args.index),
            output_path=Path(args.output),
            max_articles=args.max_articles,
            selected_only=args.selected_only,
            verbose=args.verbose,
        )
        upsert_manifest(Path(args.manifest), adapter_manifest)
        if not adapter_manifest["gate"]["passed"]:
            raise RuntimeError(
                "KFF batch extract gate failed "
                f"(articles_processed={adapter_manifest['articles_processed']}, "
                f"records={adapter_manifest['record_count']}, "
                f"failed_articles={adapter_manifest['articles_failed']}, "
                f"unresolved_figures={adapter_manifest['skips']['unresolved_figures_total']}, "
                f"unresolved_figure_refs={adapter_manifest['skips']['unresolved_figure_refs_total']})"
            )
        print(f"wrote {adapter_manifest['record_count']} records to {args.output}")
        print(f"updated manifest at {args.manifest}")
        return 0

    input_path = Path(args.input)
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    return run_single_file(
        input_path=input_path,
        output_path=Path(args.output),
        manifest_path=Path(args.manifest),
        source_url=args.source_url,
    )


if __name__ == "__main__":
    raise SystemExit(main())
