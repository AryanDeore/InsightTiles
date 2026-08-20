# InsightTile — Source Dossier & Extraction Spec

*Verified live 2026-08-18. Part 1 = what each source actually is. Part 2 = how we get evidence out of it.*

---
---

# PART 1 — SOURCES

## 1. KFF — articles (HTML)

**Status:** Live. `robots.txt` has `User-agent: *` / `Disallow:` (empty) = crawling permitted.

**Structure (confirmed on the affordability article):** H1 → intro/summary paragraph → repeating `observation heading → explanatory bullets → figure`.

**Sitemap reality check.** `https://www.kff.org/sitemap.xml` is a **flat sitemap of ~330 recent URLs** (lastmod ≈ March → August 2026). It is NOT a full archive index. Excellent for "what's new since date X"; useless for "all KFF articles ever."

Measured path distribution:

| Path | ~Count |
|---|---|
| /medicaid/ | 85 |
| /womens-health-policy/ | 35 |
| /medicare/ | 30 |
| /global-health-policy/ | 28 |
| /health-costs/ | 20 |
| /public-opinion/ | 18 |
| /affordable-care-act/ | 15 |
| /other-health/ | 15 |
| /private-insurance/ | 6 |
| (18 more segments) | ~80 |

**Do NOT filter by URL path.** `/medicare/` is under 10% of the sitemap, and `/medicaid/` — the largest segment — carries long-term-care financing and dual-eligible content, which is core to elder cost burden. Path filtering has false negatives (Medicaid LTC, pre-65 coverage gaps) *and* false positives (provider payment-rate mechanics under `/medicare/`). At ~330 URLs, volume is not a constraint: take the whole sitemap and filter on **content**.

**Figures are Datawrapper embeds — and the page HTML is not self-sufficient.** Measured on the affordability article:

- Figure 1's declarative title *is* in the page body: *"One in Four Medicare Beneficiaries Lived on Incomes Below $24,600 Per Person and Half Lived on Incomes Below $48,200 Per Person in 2024."*
- **Figure 2's title is NOT.** The body contains only the string `"Figure 2"`. The title lives inside the iframe.
- **No `Source:` / `Notes:` lines appear in the page text for either figure** — they are inside the embeds.
- Body prose states *selected headline* numbers only, not the full series.

So a page-HTML-only parser silently produces empty records for some figures. Resolving the embed is required to recover **the chart title and source note** — not primarily to get numbers.

```
https://datawrapper.dwcdn.net/{chart_id}/{version}/dataset.csv   ← data (gzipped)
```
`.../ovfI3/dataset.csv` → 404. `.../ovfI3/1/dataset.csv` → returns data. **The version segment is required.** The embed page itself renders client-side, so metadata must be read from its inline JSON config, not from rendered text.

**Other notes:**
- `news-sitemap.xml` — currently **empty**. Do not depend on it.
- `embeds.kff.org/sitemap_index.xml` — listed in robots.txt, is an index; unexplored.
- Nearly every entry has `lastmod` → incremental runs are trivial.

**Verdict:** Primary prose source. Sitemap + `lastmod` is the "stream" mechanism.

---

## 2. MedPAC July 2026 Data Book (PDF)

**Status:** Live. *Health Care Spending and the Medicare Program*, July 2026.

**Structure confirmed:** 11 sections, charts numbered `{section}-{n}`.

| § | Section | On-mission |
|---|---|---|
| 1 | National health care and Medicare spending | high |
| 2 | Medicare beneficiary demographics | high |
| 3 | **Beneficiaries' supplemental coverage and financial liability** | **highest** |
| 4 | Dually eligible beneficiaries | high |
| 5 | Alternative payment models | low |
| 6 | Acute inpatient services | med |
| 7 | Ambulatory care | med |
| 8 | Post-acute care | med |
| 9 | Medicare Advantage | high |
| 10 | Prescription drugs | high |
| 11 | Other services | low |

**Why disproportionately valuable:** the bullets under each chart are expert-written, claim-shaped statements — the highest-quality claim material in the corpus. The chart number is a stable, human-verifiable locator (better than a page number, which shifts between editions). And the chart graphic solves the "each card needs an image" requirement with a genuinely sourced visual.

**Scope control:** ~150 charts. Start with sections 1, 2, 3, 9, 10.

---

## 3. CMS Medicare Geographic Variation (CSV + API)

**Status:** Live. Landing page is JS-rendered — use the API or the CSV download.

```
https://data.cms.gov/data-api/v1/dataset/{uuid}/data?size=5000&offset=0
filter[FIELD]=value          max page size 5000
```

**The 2024 CSV, measured:**

- 3,365 rows × **246 columns**, single year (2024)
- Geography: 3,197 County / 165 State / 3 National · Age: `All` (3,253), `<65` (56), `>=65` (56)
- National: 71,035,683 beneficiaries · MA 54.84% · dual-eligible 14.57% · total payment per capita $13,605.51 · **standardized** per capita $12,553.26 · ER visits/1,000 = 590.5 · readmissions 18.07%

**Column families:** demographics, MA/dual share, then per-setting payment + utilization blocks (IP, OP, ASC, SNF, IRF, LTCH, HH, hospice, E&M, procedures, tests, imaging, DME, ambulance, FQHC/RHC), plus AHRQ prevention-quality indicators (PQI) by age band.

**Role:** not a prose source — the **variance engine**. It converts a national fact into a distribution and localizes any narrative. Also the only source that can produce a defensible map image.

**Three measured traps** — see §Extraction/CMS for handling.

---

## 4. CDC / NCHS FastStats — Older Adult Health

**Status:** Live. Last reviewed 2026-02-26.

**Cleanest structure in the set:** topic card → stat bullet(s) → `Source: <hyperlinked citation>`. ~10 topic blocks / ~20 numbers.

- "Percent of noninstitutionalized adults age 65 and older in fair or poor health: 24.3% (2024)" — NHIS 2019–2024
- "Percent of noninstitutionalized adults age 65 and older who had any difficulty with self care: 9.4% (2024)" — NHIS
- "Life expectancy at 65 years: Both sexes 19.7 / Men 18.4 / Women 20.8" — Mortality in the US, 2024
- "Number of deaths among adults age 65 and older: 2,341,600" — NVSS via CDC WONDER

**Why it matters beyond its size:** the source citation is already attached to every number. Provenance is free. Ideal first adapter.

**Caveat:** health-status data, not cost data. Supplies the "who is affected" half of an insight.

---

## 5. West Health — publications

**The URL in the brief is stale.** `westhealth.org/publications` **302-redirects to `westhealthmosaic.com`** — a separate platform (Trending Now articles, Data Mosaics dashboards: National Aging Readiness Dashboard, West Health City Checkup, Population Insights Hub). No clean paginated archive index.

**Role: the relevance rubric, not an evidence source.** Derive from their published work what West Health treats as mission-relevant, and encode that as insight scoring criteria.

---

## 6. Census ACS API

Real API; the URL in the brief is a marketing overview. Docs at `census.gov/data/developers`. Requires a key. **Deprioritize** — pull only if an insight needs a population denominator.

---

## 7. MEPS (AHRQ)

`ahrq.gov/data/meps.html` returns **403** to automated fetch. A household survey measuring what people *actually paid out of pocket* — the only source here measuring household burden rather than program payments. Ships as weighted survey microdata, hence the opacity. Simpler routes: [MEPS-HC Data Tools](https://datatools.ahrq.gov/meps-hc/), [statistical briefs](https://www.ncbi.nlm.nih.gov/books/NBK594341/).

**Skip for v1.** KFF already synthesizes MEPS and is citable.

---
---

# PART 2 — EXTRACTION

## 2.0 The Evidence record

Every adapter emits this and nothing else. One JSONL file per source.

```jsonc
{
  "evidence_id": "sha1(source_id|locator|exact_text)[:16]",
  "source_id":   "medpac-databook-2026",
  "source_org":  "MedPAC",
  "source_title":"Health Care Spending and the Medicare Program, July 2026",
  "source_url":  "https://www.medpac.gov/wp-content/uploads/2026/07/July2026_MedPAC_DataBook_SEC.pdf",

  "kind":        "chart_bullet",     // prose | stat | chart_title | chart_bullet | computed
  "locator":     "Chart 3-9",        // human-readable, shown in the UI
  "locator_detail": { "section": 3, "chart": 9, "page": 47 },

  "exact_text":  "…verbatim, never paraphrased…",
  "source_note": "Source: MedPAC analysis of …",   // the source's own citation, if printed
  "values":      [ { "value": 24.3, "unit": "percent", "year": 2024 } ],  // only if trivially parseable

  "image_path":  "images/medpac/chart-3-9.png",    // nullable
  "retrieved_at":"2026-08-18T06:30:00Z",
  "content_hash":"sha256 of the raw source file",
  "adapter":     "medpac", "adapter_version": 1
}
```

**Four rules that apply to every adapter:**

1. **Verbatim or nothing.** No summarizing, rephrasing, cleaning, or interpreting inside an adapter. The moment text is altered, the citation becomes a lie.
2. **Read only from `raw/`.** Fetch once, freeze, never touch the network again during development.
3. **Fail loud, never silent.** Every skipped page, unresolved figure, or unparsed block is logged to the manifest with a reason. A source that yields 40% of expected records must not look like success.
4. **Stamp `adapter_version`.** Bump it to invalidate and re-extract without guessing what's stale.

**Disk layout**

```
raw/                        # frozen originals — immutable
  kff/<slug>.html
  kff/embeds/<chart_id>.json
  medpac/databook-2026-07.pdf
  cdc/older-adult-health.html
  cms/gv-2024.csv
evidence/
  cdc.jsonl  medpac.jsonl  kff.jsonl  cms.jsonl
  manifest.json             # per-adapter counts, skips, failures
images/
  medpac/chart-3-9.png
  cms/map-<metric>.png
```

---

## 2.1 CDC FastStats — build this first

**Input:** one frozen HTML file. **Expected yield:** ~20 records.

1. Select each topic block (`Health status`, `Obesity`, `Hypertension`, `Life expectancy at 65 years`, `Mortality`, …).
2. Within a block, each `<li>` → one record, `kind: "stat"`, `exact_text` = the bullet verbatim.
3. The block's `Source:` line → `source_note`, keeping both the link **text** and the **href**.
4. `locator` = `"Older Adult Health → <block heading>"`.

**Two-level provenance.** Your citation is the CDC page; CDC's citation is NHIS/NHANES/NVSS. Store both, display CDC as primary and the upstream survey as the note. This is what a reviewer wants to see.

**Gate:** expect ≥8 topic blocks and ≥15 stat records. Below that, fail the run — the page template changed.

**Why first:** smallest surface, strictest structure, provenance already attached. Getting one insight card rendering with a working receipt off this source validates the entire schema in an afternoon. If the schema is wrong, find out on 20 records, not 2,000.

---

## 2.2 MedPAC Data Book

**Input:** one frozen PDF (~224 pages). **Expected yield:** ~150 chart pages → several hundred records.

1. **Text-extract per page** (`pdfplumber` or `PyMuPDF`), keeping page number and text-block coordinates.
2. **Classify the page** with one regex: `^\s*Chart\s+(\d+)-(\d+)\b`. Present → content page. Absent → skip and log the reason (`cover`, `blank`, `toc`, `section-divider`). This single test discards every non-content page for free — no page-range hardcoding.
3. **Title** = the text immediately following the chart number.
4. **Bullets** = the text block beneath the graphic. Emit **one record per bullet**, `kind: "chart_bullet"`. Atomic claims are what make claim-level citation possible; one record per chart defeats the purpose.
5. **`Note:` / `Source:` lines** printed under the chart → `source_note` (MedPAC prints these by convention — confirm on first run).
6. **Image:** render the page to PNG and crop the graphic's bounding box. For v1, a full-page render is acceptable and still fully sourced.
7. `locator` = `"Chart 3-9"`, `locator_detail` carries section, chart, page.

**Known failure modes:** charts spanning two pages; data tables rendered as charts; multi-panel figures. Log and continue — never crash the run.

**Gate:** cross-check the count of detected chart pages against the section index in the PDF's front matter. A mismatch means the classifier is dropping pages.

---

## 2.3 KFF

**Input:** sitemap + N frozen article HTML files + resolved embeds.

1. **Fetch `sitemap.xml`** → parse `(loc, lastmod)` for all ~330 entries. `--since <date>` filters on `lastmod` for incremental runs.
2. **Relevance filter — on content, not path.** Cheap keyword pass requiring *both*:
   - **age axis:** `older adult(s)`, `age 65`, `65 and older`, `seniors`, `elderly`, `retiree`, `Medicare beneficiar*`, `long-term care`, `nursing home`, `dual eligible`
   - **cost axis:** `cost`, `afford*`, `out-of-pocket`, `spending`, `premium`, `deductible`, `cost-sharing`, `coverage gap`, `uninsured`, `medical debt`

   Run it over the URL slug first, then over the fetched `<title>` + intro paragraph. Score the survivors properly (LLM or rubric) before committing to full parse. Store the path segment as a metadata field and weak prior — never as a gate.
3. **Freeze** each surviving article's raw HTML.
4. **Parse structure:** `h1` → `article_title`; intro paragraph → one `kind: "prose"` record; then each observation block (`h2`/`h3` + following paragraphs/bullets) → one record per paragraph or bullet, `locator` = `"§<observation heading>"`.
5. **Figures:** find Datawrapper IDs in `iframe[src]`, `data-src`, or the embed `<script>`. **Always record `chart_id` and `version` as fields, even if you skip the fetch** — free option value; you never have to re-crawl.
6. **Resolve the embed** → `chart_title` (a declarative, expert-written claim — premium material) and `source_note`. Read the inline JSON config; the embed renders client-side so rendered text is empty. `dataset.csv` is optional for v1.

**Mandatory guard, from the Figure 2 finding:**

```python
if re.fullmatch(r"Figure \d+", ev.exact_text.strip()):
    raise UnresolvedFigure(ev.locator)   # never write a placeholder record
```

**Gate:** zero records may have empty or placeholder `exact_text`. Log every unresolved figure by article and figure number.

---

## 2.4 CMS Geographic Variation — computed, not extracted

There is no text to parse. A `derive(metric, geo_level, age_level)` function emits Evidence records with `kind: "computed"`:

- national value
- state min / max / ratio, top-5, bottom-5
- county min / max / ratio, top-5, bottom-5 **(with a population floor — see below)**
- relationship between two metrics (e.g. MA penetration vs. per-capita spend)

**`exact_text` is generated here, so the receipt is the query, not a quote.** Store the reproducing query in `locator` — which is a *stronger* citation than a sentence, because anyone can re-run it:

```
locator: "dataset=medicare-gv-2024; column=TOT_MDCR_STDZD_PYMT_PC;
          geo=County; age=All; filter=BENES_TOTAL_CNT>=10000; op=max"
```

### Trap 1 — suppression is `*`, not blank

Measured: **219 of 246 columns** contain `*` somewhere. The LTCH columns are suppressed in **1,894 of 3,197 counties (59%)**. `TOT_MDCR_STDZD_PYMT_PC` is suppressed in 53.

`float(v)` will throw, and worse, a naive `errors='coerce'` turns `*` into `NaN` that some aggregations treat as zero. **Parse `*` as explicitly suppressed, never as missing-and-therefore-zero, and report suppression counts alongside any aggregate.**

### Trap 2 — small counties fabricate extremes

County beneficiary counts range from **41 to 1,718,250**; median 6,610; **242 counties have under 1,000 beneficiaries.** Measured on `TOT_MDCR_STDZD_PYMT_PC`:

| Filter | Lowest county | Highest county | Spread |
|---|---|---|---|
| none | AK-Copper River $4,482 *(340 benes)* | GA-Miller $29,853 *(1,501 benes)* | **6.7×** |
| ≥10,000 benes | VI-St. Thomas $5,233 | **FL-Miami-Dade $19,227** *(528,324 benes)* | **3.7×** |

Unfiltered, "the county where Medicare spends most per person" is a 1,501-beneficiary county — statistical noise dressed as a finding. With a population floor it's Miami-Dade, which is a real, defensible, genuinely interesting insight. **Apply a floor (≥10,000 beneficiaries → 1,187 counties) to any extreme-value claim, and state the floor in the card.**

### Trap 3 — standardized columns and the FFS denominator

- Use `_STDZD_` columns for any cross-geography comparison. Raw payment columns embed regional price adjustments, so comparing them across counties partly measures local wage indexes rather than care delivered.
- Payment/utilization metrics are FFS-based while `BENES_TOTAL_CNT` includes MA enrollees. Verify against the [data dictionary](https://data.cms.gov/resources/medicare-geographic-variation-by-national-state-county-data-dictionary) before publishing any per-capita claim.

---

## 2.5 Build order

| # | Source | Why here |
|---|---|---|
| 1 | **CDC FastStats** | Tiny + strict + provenance pre-attached → validates the schema end to end in an afternoon |
| 2 | **MedPAC** | Highest volume of expert-written citable claims; free sourced chart images |
| 3 | **KFF** | Richest prose; most parsing work; embed resolution required |
| 4 | **CMS** | Not an adapter — the variance/join layer that makes insights cross-source |
| — | West Health Mosaic | Relevance rubric, ongoing |
| — | Census ACS / MEPS | Deferred |

**Milestone that matters:** after step 1, one real insight card rendering with a clickable, verifiable receipt. Everything after that is volume.

The brief requires 3+ sources. CDC + MedPAC + KFF clears the bar; CMS is what turns summaries into insights.
