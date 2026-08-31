# Insight Tiles

Reads public health-policy reporting and hands analysts a short queue of candidate insights, where every number points back at the sentence it came from — and where the parts that *cannot* be traced back are shown as questions rather than hidden.

## Language

### The evidence chain

**Evidence**:
A verbatim chunk of text lifted from a public source, stored with its locator and any numbers parsed into a structured `values` array. Never paraphrased — if the text changed, it is not evidence.
_Avoid_: Chunk, snippet, passage, record

**Source**:
One of the three public publications the corpus is built from: KFF, the MedPAC July 2026 Data Book, and CDC/NCHS FastStats.
_Avoid_: Dataset, feed, provider

**Claim**:
A single proposition, synthesized from evidence, that the pipeline can hold an opinion about. A claim carries a support status and zero or more links to the evidence behind it.
_Avoid_: Statement, assertion, fact, finding

**Support status**:
What the pipeline concluded about a claim after checking it: `supported`, `contradicted`, or `unsupported`. Replaces the older boolean `verified`, which could not express the difference between *checked and wrong* and *not checkable at all*.
_Avoid_: Verified, validated, confidence

**Bridge**:
A claim that explains why two other claims on the same card belong together, and which no source states. Unsupported by construction, not by accident — it is the card's thesis and the thing an analyst is being asked to test.
_Avoid_: Hypothesis, inference, speculation, open claim

**Question**:
What an analyst would go and check to test a specific bridge. Belongs to that bridge, and must name where the answer would come from — an external dataset or a study design — even where the corpus does not hold it.
_Avoid_: Open question, review question, prompt

**Insight**:
Two or more claims that hold up, joined by a bridge that explains them, presented together. An insight is a *relation between* claims, never a summary of similar ones.
_Avoid_: Observation, theme, story

**Card**:
The reviewable unit an analyst accepts or rejects: an insight rendered with its claims, sources, bridge, question and confidence. Carries at least two supported claims and between one and two bridges.
_Avoid_: Tile, item, result

### How claims get combined

**Label**:
One of the properties attached to a claim so it can be matched against others: `population`, `metric`, `direction`. Drawn from a fixed dictionary; free text does not count as a label.
_Avoid_: Facet, tag, attribute, dimension

**Population**:
Who a claim is about, expressed as a dictionary term rather than the source's own wording — so `noninstitutionalized adults age 65 and older`, `dual-eligible individuals` and a bare `beneficiaries` resolve to comparable terms instead of three unmatchable strings.
_Avoid_: Group, cohort, segment, who

**Metric**:
What a claim measures, again as a dictionary term — so `in fair or poor health` and `report being in fair or poor health` are one metric, not two.
_Avoid_: Measure, indicator, variable, what

**Direction**:
Which way a claim points: higher, lower, rising, falling. What makes disagreement between two claims detectable.

**Timeframe**:
The period a claim describes. A guard rail that stops incompatible years being paired, never something claims are matched *on*.

**Dictionary**:
The frozen, hand-reviewed list of permitted populations and metrics, derived from the corpus rather than written up front, and recording how each population relates to the others.
_Avoid_: Vocabulary, taxonomy, ontology, controlled list

**Group relationship**:
How two populations sit against each other: `slice-of` (dual-eligibles are a slice of Medicare beneficiaries), `peer-of` (dual-eligibles against Medicare-only), or `unrelated`. Only the first two may be paired — it is what separates a real comparison from two unconnected numbers.

**Pairing**:
A set of claims deliberately selected because they share one label and differ on another. The operation that replaced similarity matching, which could only ever group claims that were alike and therefore could only ever produce summaries.
_Avoid_: Cluster, group, match, join
