# Submission Form

- **Your name:** Aryan Deore
- **Date submitted:** 2026-08-21
- **Option chosen:** A — Insight Tile
- **Repo link:** https://github.com/AryanDeore/InsightTiles
- **How to run it (one line, or "see README"):** Click https://frontend-production-f446.up.railway.app/
- **Roughly how long you spent building:** 20 hours

## 1. Why this option?

Primarily because I had never worked on a chicken-and-egg problem like this. Do I generate hypotheses first and then look for supporting claims, or start from claims I know are true and derive insights from there? This option also gave me the most freedom in execution.

## 2. What did you build? Three to five sentences, as you would say it out loud.

I built an engine that clusters evidence from multiple sources, including webpages, PDFs, and survey results, and then generates insights. Those insights can be traced back to the exact source they came from, down to the last character.

## 3. What did you cut, and why was that the right cut?

I cut a few things to keep the demo stable and finish in time. First, the data sources are frozen and stored locally instead of being pulled live. Second, processing is batch-only, so newly published KFF articles are not indexed into the evidence store yet. Third, I limited the system to three sources, because each source needs its own ingestion adapter. Fourth, topics are hand-curated from West Health's popular topics. Given more time, I would parse West Health's published work and run BERTopic to infer topics and labels automatically.

## 4. How did you make the output trustworthy, and what does your approach still miss?

I made the output trustworthy by separating numbers from free text early. During extraction, each number is stored as its own field in JSON, and generation pulls figures from that schema instead of asking the model to invent values. Each evidence chunk is also stored with source metadata, including URL and location markers like HTML class IDs. In the UI, users can inspect the claim-level evidence, jump to the source page or PDF, and see the exact sentence used for that claim. What this still misses is full real-time coverage and broader source diversity, since ingestion is batch-based and source adapters are limited.

## 5. Which AI tools did you use, and how did they change how you built this?

I used OpenSpec for spec-driven planning and task breakdown, Pi Agent as my main coding harness, and Zed as my IDE. I explored the datasets and sources myself first, then designed the schema manually. Once that foundation was in place, I delegated most adapter boilerplate and deployment setup work to agents, including Docker and Railway steps. That split worked well because it kept the core data decisions in my hands while speeding up repetitive implementation.

## 6. What breaks first? Known limits, failure modes, things you would not trust it with yet.

What breaks first is relevance coverage. The system's notion of relevance is constrained by six hand-written keyword lists, so insights outside that vocabulary stay invisible even if the evidence is strong. Ranking also favors tight multi-source embedding clusters, but vector similarity does not always mean true joint meaning between sources. I also do not have code-running verification against external datasets like Census data yet, so I would not trust it for cross-dataset quantitative validation.

## 7. With two more weeks, what would you do, in priority order?

1. Improve claim synthesis. Right now a claim is the first sentence in an evidence record, and I would replace that with a tighter synthesized claim grounded in the evidence chunk.
2. Add dynamic topic generation instead of relying on fixed hand-curated topic lists.
3. Add hybrid retrieval with BM25 plus embeddings, so keyword filtering can narrow candidates before vector search. That should make it practical to use the full ~33K evidence space with a higher-dimensional embedding model.

## 8. Data sources you actually used

| Source Link | What you used it for |
| --- | --- |
| https://www.kff.org/ | Crawled public health policy articles via sitemap/website ingestion and converted chunks into evidence records. |
| https://www.medpac.gov/wp-content/uploads/2026/07/July2026_MedPAC_DataBook_SEC.pdf | Parsed PDF chart text and numeric bullets for structured evidence extraction. |
| https://www.cdc.gov/nchs/fastats/older-american-health.htm | Used as web evidence source for claims and citation grounding in generated insights. |

## 9. Anything else we should know before the session

The website is deployed at: https://frontend-production-f446.up.railway.app/
