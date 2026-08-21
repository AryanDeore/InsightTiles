## Future Scope

- The first clustering strategy (task 2.2) uses a hand-curated seed topic list validated against keyword hit-counts in the evidence store. A future iteration should replace hand-curated keywords with topic modeling per article per source (e.g., LDA/BERTopic over each source's `exact_text` corpus), removing the need to guess keyword lists by hand.
- Target topics were seeded from West Health Mosaic's published topic taxonomy (https://westhealthmosaic.com/all-topics) and cross-checked against corpus keyword hits. A future iteration should model target topics directly from West Health Mosaic's own articles (not just its topic category names), which may surface topic framing and terminology closer to what the evidence sources actually use.
