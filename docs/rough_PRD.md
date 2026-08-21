### Insight Tiles
"West Health works on lowering healthcare costs for older adults. There is a
constant stream of public reporting and data about aging and healthcare costs in America. Can we get an AI to read that stream and hand us a pool of candidate insights, so a human can review them and keep the good ones?"

### The Core of it
Turn public reporting into structured, evidence-linked insight cards a human can accept or reject.

Built to show Agentic/LLM pipelines, schema discipline, provenance, human-in-the-loop review

### What to build
1. A pipeline (script, agent, whatever you like) that reads 3 or more public
sources and produces 6 to 12 insight cards as JSON matching the schema below.
2. A viewer where a human can browse the cards, see the evidence behind each
one, and mark it accepted or rejected. Persisting those decisions somewhere, a JSON file is fine.

### The hard requirement: honest provenance
Every claim inside a card must point at the public source that supports it. If the model produced a claim you could not verify against a source, the card has to say
so: verified: false, confidence: "low", or drop the card in the pipeline. Six
defensible cards beat twelve impressive ones with laundered citations.
How you verify is up to you and is the interesting part. String-matching the claim
back into the source text, a second model pass with the source in context, a
numeric range check, a manual spot-check you documented: all fine. Tell us what you
did and what it misses.

### The card schema
Use this as-is. If you extend it, keep these fields and say what you added.

```json
{
  "title": "InsightCard",
  "type": "object",
  "required": ["id", "title", "summary", "claims", "sources", "confidence"],
  "properties": {
    "id": {
      "type": "string",
      "pattern": "^[a-z0-9]+(-[a-z0-9]+)*$"
    },
    "title": {
      "type": "string",
      "maxLength": 120,
      "description": "A plain-language observation a human would find interesting."
    },
    "summary": {
      "type": "string",
      "description": "2-3 sentences expanding the observation."
    },
    "claims": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["text", "source_url", "verified"],
        "properties": {
          "text": {
            "type": "string",
            "description": "One specific factual claim the card depends on."
          },
          "source_url": {
            "type": "string",
            "format": "uri",
            "description": "The public source for THIS claim, not the card generally."
          },
          "source_locator": {
            "type": "string",
            "description": "Optional: page, table, or section within the source."
          },
          "verified": {
            "type": "boolean",
            "description": "Did YOUR pipeline check this against the source?"
          },
          "verification_method": {
            "type": "string",
            "description": "Optional: how you checked it."
          }
        }
      }
    },
    "sources": {
      "type": "array",
      "items": { "type": "string", "format": "uri" }
    },
    "suggested_visual": {
      "type": "string",
      "description": "One line: how you would chart this."
    },
    "confidence": {
      "type": "string",
      "enum": ["high", "medium", "low"]
    },
    "open_questions": {
      "type": "array",
      "items": { "type": "string" },
      "description": "What a reviewer should check before trusting this."
    },
    "generated_at": {
      "type": "string",
      "format": "date-time"
    }
  }
}
```

### A filled-in example
This is illustrative only. Do not copy the numbers; they are placeholders to show
the shape.

```json
{
    "id": "part-b-premium-share-of-income",
    "title": "A meaningful slice of Part B enrollees spend over a tenth of their income on premiums alone",
    "summary": "Millions of Medicare beneficiaries pay more than 10% of per-capita income just for Part B premiums, before any care is delivered. That is a fixed cost that lands hardest on the lowest-income enrollees.",
    "claims": [
        {
            "text": "More than 7 million Part B enrollees spent over 10% of per-capita income on Part B premiums in 2024.",
            "source_url": "https://www.kff.org/medicare/key-facts-about-health-care-affordability-for-people-with-medicare/",
            "source_locator": "section: premium burden",
            "verified": true,
            "verification_method": "exact figure located in fetched page text"
        },
        {
            "text": "This burden has grown every year since 2019.",
            "source_url": "https://www.kff.org/medicare/key-facts-about-health-care-affordability-for-people-with-medicare/",
            "verified": false,
            "verification_method": "model asserted a trend the source does not state; retained at low confidence for reviewer check"
        }
    ],
    "sources": [
        "https://www.kff.org/medicare/key-facts-about-health-care-affordability-for-people-with-medicare/"
    ],
    "suggested_visual": "Share of enrollees above the 10%-of-income threshold, by income decile",
    "confidence": "medium",
    "open_questions": [
        "Is the year-over-year trend claim supported anywhere, or should it be cut?",
        "Does 'per-capita income' here mean household or individual?"
    ],
    "generated_at": "2026-08-20T17:04:00Z"
}
```
an evidence is a verbatem piece from the sources.
these evidences form a claim. 
multiple claims form an insight

eg: 
insight: A meaningful slice of Part B enrollees spend over a tenth of their income on premiums alone
  claim 1: More than 7 million Part B enrollees spent over 10% of per-capita income on Part B premiums in 2024.
    evidence: https://www.kff.org/medicare/key-facts-about-health-care-affordability-for-people-with-medicare/ -> section: premium burden

  claim 2: This burden has grown every year since 2019.
    evidence: None
    
Note what the example does: it keeps an unverified claim rather than deleting it,
marks it clearly, drops the card to medium confidence, and hands the reviewer the
exact question to resolve. That is the behavior we are looking for.

### Sources to start from
These are real and public. Use at least three, from at least two different
organizations.
• KFF, Key Facts About Health Care Affordability for People With Medicare
• KFF, Key Facts About Medicare Spending Trends and Projections (2026 Trustees Report)
• KFF, Medicare Advantage in 2026: Premiums, Out-of-Pocket Limits, Supplemental Benefits
• MedPAC, July 2026 Data Book: Health Care Spending and the Medicare Program (full PDF: direct link)
• CMS, Medicare Geographic Variation by National, State & County (CSV and API)
• CDC/NCHS FastStats, Older Persons Health
• Census Bureau, American Community Survey data via API
• AHRQ Medical Expenditure Panel Survey (MEPS)
• West Health publications and the West Health-Gallup healthcare data center

```json
[
    {
        "id": "kff-affordability",
        "org": "KFF",
        "type": "html",
        "url": "https://www.kff.org/medicare/key-facts-about-health-care-affordability-for-people-with-medicare/"
    },
    {
        "id": "kff-spending-trends",
        "org": "KFF",
        "type": "html",
        "url": "https://www.kff.org/medicare/key-facts-about-medicare-spending-trends-and-projections-from-the-2026-medicare-trustees-report/"
    },
    {
        "id": "kff-ma-2026",
        "org": "KFF",
        "type": "html",
        "url": "https://www.kff.org/medicare/medicare-advantage-in-2026-premiums-out-of-pocket-limits-supplemental-benefits-and-prior-authorization/"
    },
    {
        "id": "medpac-databook-2026",
        "org": "MedPAC",
        "type": "pdf",
        "url": "https://www.medpac.gov/wp-content/uploads/2026/07/July2026_MedPAC_DataBook_SEC.pdf"
    },
    {
        "id": "cms-geo-variation",
        "org": "CMS",
        "type": "dataset",
        "url": "https://data.cms.gov/summary-statistics-on-use-and-payments/medicare-geographic-comparisons/medicare-geographic-variation-by-national-state-county"
    },
    {
        "id": "nchs-older-persons",
        "org": "CDC/NCHS",
        "type": "html",
        "url": "https://www.cdc.gov/nchs/fastats/older-american-health.htm"
    },
    {
        "id": "westhealth-publications",
        "org": "West Health",
        "type": "index",
        "url": "https://westhealth.org/publications"
    }
]
```

### Tech Stack:
1. Front End: NextJS, chadcnui, tailwind css
2. Back End: python, google ADK 2.0

### Inspiration:
1. The frontend looks kinda like this: https://tdd.cat/ 
2. git repo: https://github.com/arpitbbhayani/the-daily-diff
