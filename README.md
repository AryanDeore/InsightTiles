# InsightTile

InsightTile reads public reporting and government data about aging and health care costs in America, then hands a human a short queue of candidate insights to accept or reject. Every number on a card points at the exact sentence, chart, or query behind it.

## What it is

Each run produces 6 to 12 cards. A card has a title, a short summary, and accept/reject buttons. Opening a card shows the evidence underneath it: which documents it came from, which specific passages, and what those passages say word for word.

The system does not decide what is true. It proposes and a person disposes. A run that generates 12 candidates and gets 6 accepted is working as designed, so the pipeline is tuned to produce a surplus and make rejection fast.

## Card schema

A card exists in two views. The queue view shows the image, title, summary and buttons. The detail view shows everything the card rests on.

```jsonc
{
  "insight_id": "ins_0142",
  "title":   "Medicare's share of GDP is projected to grow faster than its share of national health spending",
  "summary": "Two or three sentences. Every number here appears in claims below.",

  "image": {
    "path":   "images/medpac/chart-1-3.png",
    "credit": "MedPAC Data Book, July 2026, Chart 1-3"
  },

  "claims": [
    {
      "claim_id": "clm_0391",
      "text": "Health care spending reached 19.7 percent of GDP in 2020.",
      "evidence_ids": ["7b02e4..."],
      "values": [ { "value": 19.7, "unit": "percent", "year": 2020 } ]
    }
  ],

  "interpretation": "The synthesis across claims. No citation, because no source says it.",

  "source_groups": ["medpac-databook-2026#chart-1-3", "cms-gv-2024#TOT_MDCR_STDZD_PYMT_PC"],
  "caveats": ["Values for 2025 and later are projections, not history."],

  "review": { "decision": null, "reason": null, "decided_at": null }
}
```

Four rules the generator has to satisfy:

- Every claim carries at least one `evidence_id`. A claim with an empty list never reaches a card.

- The title and summary may only state facts that appear in `claims`. If the title asserts something no claim supports, the card fails validation.

- `interpretation` renders visually distinct from claims. Claims are checkable and interpretation is not, so a reviewer judges them by different standards. Blurring the two is how a card starts looking better sourced than it is.

- `caveats` is populated automatically where the evidence demands it. A record from Chart 1-3 carries `projection_boundary: 2025`, so any claim touching 2025 or later inherits the projection warning whether or not the model thought to add it.

- The detail view renders one source card per entry in `source_groups`, each showing the chart image, its title, the passages used, and a link to the public source. Clicking a claim highlights the specific passage it came from.

## Why we need it

KFF, MedPAC, CMS and NCHS publish faster than anyone can read. The July 2026 MedPAC data book alone runs 224 pages and about 150 charts. Findings worth acting on are sitting in there and nobody has the hours to go dig them out.

Two shortcuts look like they solve this and don't.

Searching for relevant articles gives you retrieval. "KFF published something on out-of-pocket costs" is a link, not a finding. Retrieval is the input to this system, not the output.

Summarizing a document with an LLM gives you a summary, which restates one source. An insight is a claim that no single source states outright, that a policy analyst wouldn't already know, and that bears on lowering costs for older adults. Reaching one means reading across sources rather than compressing any one of them.

The harder problem is trust. An uncited claim about Medicare spending is worth nothing to an analyst, because checking it costs more than looking it up themselves. That makes citation granularity the actual product. "Source: KFF" at the bottom of a card is not enough. The card has to say that the 19.7 percent came from MedPAC Chart 1-3, and show the sentence.

## How we plan to build it

```
raw sources  ->  evidence store  ->  candidate insights  ->  human review
  (frozen)       (verbatim +          (claims that            (accept /
                  locator)             cite evidence)          reject + reason)
```

### 1. Freeze the sources

Fetch each source once, write it to `raw/`, and never touch the network again during development. Runs become deterministic, fast to repeat, and immune to a site going down mid-demo.

Sources, in build order:

| Source | Type | Role |
| --- | --- | --- |
| CDC/NCHS FastStats | HTML | Small and strictly structured. Validates the pipeline first. |
| MedPAC Data Book 2026 | PDF | ~150 charts, each with expert-written bullets and a usable image. |
| KFF | HTML | Richest prose. Sitemap plus `lastmod` gives us the incremental feed. |
| CMS Geographic Variation | CSV/API | 3,197 counties. Turns a national number into a distribution. |
| West Health Mosaic | HTML | Defines what counts as on-mission. Not an evidence source. |

Census ACS and MEPS are out of scope for v1. See `source-dossier.md` for what each source actually contains and the traps in each.

### 2. Extract evidence

An adapter reads one source type and emits records in a single shared shape. Adapters copy text word for word and stop. They do not summarize, rephrase, or judge relevance. The moment an adapter rewrites a sentence, the citation pointing at it becomes false.

Each record holds the verbatim text, a human-readable locator such as `Chart 1-3`, the source's own note and citation, and optionally a parsed list of numbers. Records from the same chart or topic block share a `group_id`, which is what the detail page renders as one source card.

Extraction is lossy on purpose. The full document stays in `raw/` with a content hash, so nothing is unrecoverable.

### 3. Generate insights

Read across the evidence store, propose claims, and attach each claim to the records that support it. Numbers get checked against the cited text before a card is written. Anything that fails the check gets dropped rather than shipped.

Sourced claims and the model's own interpretation are rendered differently on the card. A reviewer judges those two things by different standards.

### 4. Review

Accept or reject, plus a reason on reject. The reasons are the point. They turn a UI button into labeled data we can use to improve generation later.

## Storage

Three stores, three jobs.

`evidence/*.jsonl` is the source of truth. Append-only, greppable, diffable, and regenerable from `raw/` at any time.

`insighttile.db` (SQLite) holds the query layer and all mutable state: insights, claims, claim-to-evidence links, and review decisions. Evidence can be rebuilt by re-running an adapter. A human's review decisions cannot, so they live somewhere durable.

Retrieval runs over a numpy array of embeddings rebuilt from the JSONL on startup. The corpus is roughly 2,000 records, about 12 MB of vectors, so brute-force cosine similarity answers in milliseconds. We are not installing a vector database for 2,000 rows.

## Build order

1. CDC adapter, end to end, until one card renders with a working citation.
2. MedPAC adapter for sections 1, 2, 3, 9, 10.
3. KFF adapter, including resolving chart embeds.
4. CMS as computed evidence, with a beneficiary-count floor on any extreme-value claim.
5. Insight generation.
6. Review UI.

Step 1 is the milestone that matters. If the record shape is wrong we want to find out across 20 records, not 2,000.

## Status

Sources verified as of 2026-08-18. Nothing built yet.
