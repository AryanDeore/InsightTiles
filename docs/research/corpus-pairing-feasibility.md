# Can this corpus actually yield cross-source pairings?

Research findings for [issue #2](https://github.com/AryanDeore/InsightTiles/issues/2), part of the map in [#1](https://github.com/AryanDeore/InsightTiles/issues/1).

Measured 2026-08-31 against the real evidence store in `evidence/` (33,160 records; the data is frozen, so it does not vary by branch). Every number below names the command that produced it, and the appendix carries the analysis lexicons and logic so any number can be re-derived.

---

## The short answer

**Yes, but only just, and only through KFF.**

The corpus can support cross-source pairings under "same group, different measure" — but the entire cross-source capacity rests on **30 records**. Not 549, not 2,500. Thirty.

Those 30 are the CDC and MedPAC records that (a) survive the hand-curated topic pre-filter, (b) survive the existing claim quality gate, and (c) carry both a population and a measure that something in KFF also talks about. Every cross-source card the system can ever ship must be built on one of them.

Three numbers frame it:

| | count |
|---|---|
| Cross-source record-pairs available (post-gate) | **2,351** |
| Distinct cross-source pairing *shapes* (population × measure-pair × source-pair) | **80** |
| CDC/MedPAC records that can anchor any of them | **30** |

And the lopsidedness: of every pairing the "same group, different measure" rule can form in the selected pool, **97.3% sit inside a single source** — and essentially all of those are KFF-to-KFF (104,937 of 105,030 within-source pairs, measured before the quality gate). Cross-source is 2.7%.

There is also a structural fact worth stating plainly: **CDC and MedPAC never pair with each other.** After the quality gate, CDC×MedPAC yields **zero** usable pairings. KFF is the hub; "cross-source" in practice means "KFF plus one of those 30 records".

**Is that enough?** For the current product target, yes. `docs/rough_PRD.md` asks for 6–12 cards per run, and the estimate in §5 puts distinct, defensible cross-source pairing shapes at roughly 40–60. So cross-source cards are viable *today* — the ceiling does not bite on shipping one batch. It bites on everything after: variety across batches, regeneration with fresh data, and any ambition to rank a large candidate pool rather than take nearly all of what exists.

**The good news, and the actionable part:** the corpus is not the binding constraint. The six hand-curated seed topic lists are. Turning the pre-filter off roughly doubles the populations that two sources both talk about (7 → 14) and nearly quadruples the distinct pairing shapes (95 → 352). The redesign's cross-source ambition survives; the topic pre-filter should not.

---

## What "a pairing" means here, with a real one

Before the numbers, the thing being counted.

The pattern shipping first (standing decision 8) is **same group, different measure**: two facts about the *same population* that measure *different things*, drawn from different sources, so a bridge claim has something to explain.

Here is a real one the corpus actually contains, found by the analysis below:

> **CDC** — "Percent of noninstitutionalized adults with obesity (August 2021–August 2023)"
> *(group: adults; measure: how common a disease is)*
>
> **KFF** — "Sixteen state Medicaid programs reported covering at least one weight-loss medication for the treatment of obesity for adults under FFS as of July 1, 2023…"
> *(group: adults; measure: whether the treatment is covered)*

Same group. Different measure. Different source. A bridge claim — "coverage decisions lag disease prevalence" — is exactly the unprovable-but-testable proposition the redesign wants. This is the shape that works.

And here is one the same rule also produces, which does not work:

> **MedPAC** — "75 years 11.1 7.5 97 6.5 5.2 57 Spinal injection for low back pain 6.8 3.8 1,293 2.5 1.5 478 PTH testing in early CKD…"
> **KFF** — "Medigap guaranteed issue rights are different for people under age 65 who qualify for Medicare due to long-term disability…"

That first record is a PDF table dump. It matched "older adults" only because the phrase appears inside a table row. This particular one is caught later — the existing claim quality gate drops it as a `table_dump`, so it is excluded from the post-gate counts in §4. But the gate only catches records that are *malformed*; it cannot catch a well-formed sentence that my keyword proxy simply labelled wrong. That residue is what the error bars in §5 measure.

---

## 1. Record counts: raw corpus vs the selected working pool

**Commands:**

```bash
wc -l /Users/aryan/Documents/GitHub/InsightTiles/evidence/cdc.jsonl \
      /Users/aryan/Documents/GitHub/InsightTiles/evidence/medpac.jsonl \
      /Users/aryan/Documents/GitHub/InsightTiles/evidence/kff.discovery.union.selected.jsonl
python3 /tmp/pairing_analysis.py     # §1, §2 (appendix)
```

The "selected working pool" is reproduced exactly from `insighttiles/pipeline/clusterer.py`: the union of all six `SEED_TOPICS` keyword lists, matched case-insensitively as substrings against `exact_text` (`_keyword_prefilter`, clusterer.py:395-404, called on the keyword union at clusterer.py:524-525).

### Raw corpus — 33,160 records

| source | records | share |
|---|---:|---:|
| KFF | 32,611 | 98.3% |
| MedPAC | 521 | 1.6% |
| CDC | 28 | 0.08% |
| **total** | **33,160** | |

### Selected working pool — 2,281 records (6.9% of the corpus)

| source | in pool | share of pool | survival from that source |
|---|---:|---:|---:|
| KFF | 2,232 | **97.9%** | 6.8% (2,232 / 32,611) |
| MedPAC | 42 | 1.8% | 8.1% (42 / 521) |
| CDC | 7 | 0.3% | 25.0% (7 / 28) |
| **total** | **2,281** | | 6.9% |

### Where this contradicts the ticket

The ticket's premise needs correcting on one point and confirming on another.

- **Confirmed:** "CDC + MedPAC together hold only 549 evidence records." Exactly right — 28 + 521 = 549, in the raw corpus.
- **Contradicted:** "KFF supplies roughly four-fifths of the working pool." It supplies **97.9%**, not ~80%. CDC and MedPAC contribute **49 records to the pool, not 549**. The topic pre-filter discards 91.9% of MedPAC and 75% of CDC *before the join ever sees them*. This makes the problem substantially worse than the ticket assumed, and it relocates the cause: the shortage is manufactured by the pre-filter, not inherited from the corpus.
- **Not comparable:** "22 distinct population head-words appear across them, dominated by 'beneficiaries' (352 occurrences)." My proxy uses a different, coarser 20-label lexicon and assigns at most one primary label per record, so it counts records, not occurrences. On the same CDC+MedPAC raw slice it finds **16 distinct population labels**, led by `medicare_beneficiaries` at **206 records**. The *shape* of the original finding is confirmed — very few distinct populations, overwhelmingly dominated by Medicare beneficiaries — but the exact counts are an artefact of whichever lexicon you pick, and should not be quoted as stable.

The README's "2,500 relevant records" is also slightly stale: the pre-filter yields **2,281** against today's store.

### Per-topic pools

`python3 /tmp/pairing_analysis.py` §2b:

| topic | total | cdc | medpac | kff |
|---|---:|---:|---:|---:|
| Health Status of Older Adults | 224 | 2 | 4 | 218 |
| Chronic Conditions | 456 | 3 | 10 | 443 |
| Public Health | 619 | 2 | 7 | 610 |
| Premium Burden | 426 | 0 | 5 | 421 |
| Spending Growth | 363 | 0 | 15 | 348 |
| Enrollment Trends | 453 | 0 | 3 | 450 |

Three of the six topics contain **zero** CDC records. The clusterer's own comment (clusterer.py:152-154) predicted this — "CDC only has signal in the first three topics" — and the measurement confirms it.

---

## 2. What each source actually covers

**Command:** `python3 /tmp/pairing_analysis.py` §1 (`kind` by source), §4, §5.

**By record type:**

- **CDC** — 28 records, all `kind: "stat"`. Single page (FastStats, Older Persons Health). One-line statistics: "Percent of noninstitutionalized adults age 65 and older in fair or poor health: 24.3% (2024)". Entirely **health status, disease prevalence, vaccination, and causes of death**, entirely about **older adults**. No cost content whatsoever.
- **MedPAC** — 521 records, all `kind: "chart_bullet"`, from the July 2026 Data Book. Prose bullets under charts. Entirely **Medicare spending, payment, premiums, and enrollment**, about **beneficiaries and providers**. Almost no health-status content.
- **KFF** — 32,611 records: 30,218 `prose` + 2,393 `chart_title`. Covers **everything** — states, employers, children, coverage, premiums, mortality, Medicaid, Marketplace, race and ethnicity, public opinion.

**Measure distribution in the selected pool** (proxy labels, §5):

| measure | total | cdc | medpac | kff |
|---|---:|---:|---:|---:|
| spending_cost | 794 | 0 | 21 | 773 |
| premium_costsharing | 568 | 0 | 8 | 560 |
| enrollment_count | 298 | 0 | 4 | 294 |
| prevalence_disease | 138 | 3 | 4 | 131 |
| vaccination | 117 | 2 | 0 | 115 |
| coverage_rate | 96 | 0 | 0 | 96 |
| mortality_lifeexp | 95 | 0 | 1 | 94 |
| health_status | 46 | 2 | 0 | 44 |
| access_affordability | 35 | 0 | 0 | 35 |
| utilization | 11 | 0 | 1 | 10 |

(Three smaller categories omitted for space: `rate_share` 5, `quality_outcomes` 2, `duration` 1 — the last being MedPAC's single unit-derived label.)

Read the two small columns. **CDC is pure health-side (7 records, zero cost).** **MedPAC is pure cost-side (29 of its 42 pool records are spending or premiums, zero health-status).** They are perfect complements on paper — and they never meet, because the populations they describe barely overlap and, as §4 shows, no CDC×MedPAC pairing survives the quality gate.

---

## 3. Where the three genuinely overlap

**Command:** `python3 /tmp/pairing_analysis.py` §4, §6.

Of 20 population labels occupied in the selected pool, **7 appear in two or more sources**, and only **2 appear in all three**:

| population | total | cdc | medpac | kff | sources |
|---|---:|---:|---:|---:|---:|
| states | 417 | 0 | 0 | 417 | 1 |
| employers_firms | 285 | 0 | 0 | 285 | 1 |
| **providers** | 218 | 0 | 7 | 211 | **2** |
| children | 177 | 0 | 0 | 177 | 1 |
| **medicare_beneficiaries** | 166 | 0 | 15 | 151 | **2** |
| workers | 75 | 0 | 0 | 75 | 1 |
| **adults_general** | 69 | 1 | 1 | 67 | **3** |
| uninsured | 67 | 0 | 0 | 67 | 1 |
| **low_income** | 55 | 0 | 1 | 54 | **2** |
| marketplace_enrollees | 54 | 0 | 0 | 54 | 1 |
| medicaid_enrollees | 48 | 0 | 0 | 48 | 1 |
| **dual_eligibles** | 40 | 0 | 1 | 39 | **2** |
| race_ethnicity_groups | 37 | 0 | 0 | 37 | 1 |
| women | 34 | 0 | 0 | 34 | 1 |
| **older_adults** | 33 | 5 | 1 | 27 | **3** |
| families_households | 31 | 0 | 0 | 31 | 1 |
| **ma_enrollees** | 26 | 0 | 2 | 24 | **2** |
| men | 5 | 0 | 0 | 5 | 1 |
| veterans | 4 | 0 | 0 | 4 | 1 |
| rural_residents | 3 | 0 | 0 | 3 | 1 |

Shared by ≥2 sources: `providers`, `medicare_beneficiaries`, `adults_general`, `low_income`, `dual_eligibles`, `older_adults`, `ma_enrollees`.
Shared by all three: `adults_general`, `older_adults` — and in both cases the non-KFF contribution is 1–6 records.

Crossing population with measure gives the pairing substrate: **130 distinct (population, measure) cells are occupied in the pool** — 129 of them by KFF, 11 by MedPAC, 4 by CDC. Only **14 cells are occupied by two or more sources**.

That is the whole overlap. Fourteen cells.

---

## 4. How many cross-source pairings can the corpus support?

**Command:** `python3 /tmp/pairing_analysis2.py` §A, §B, §C, §D.

The rule counted: pair records A and B where `population(A) == population(B)`, `metric(A) != metric(B)`, and `source(A) != source(B)`.

Records that cannot become a claim cannot appear on a card, so the honest count applies the existing quality gate first (`claim_quality_issue`, `claim_extractor.py:169-191`) to the first sentence of each record.

### Quality gate survival

| source | in pool | survives gate | rate |
|---|---:|---:|---:|
| cdc | 7 | 7 | 100.0% |
| medpac | 42 | 40 | 95.2% |
| kff | 2,232 | 1,899 | 85.1% |
| **total** | **2,281** | **1,946** | **85.3%** |

### Pairing capacity

| | before gate | after gate (shippable) |
|---|---:|---:|
| cross-source record-pairs | 2,632 | **2,351** |
| distinct pairing shapes | 95 | **80** |
| within-source record-pairs | 105,030 | 83,442 |
| cross-source share of all pairings | 2.44% | **2.74%** |

By source pair, after the gate:

| source pair | record-pairs | distinct (population, measure-pair) shapes |
|---|---:|---:|
| medpac × kff | 2,189 | 58 |
| cdc × kff | 162 | 22 |
| **cdc × medpac** | **0** | **0** |

(Before the gate, CDC×MedPAC managed 5 record-pairs across 3 shapes. The gate removes all of them.)

### The number that actually binds: 30

The 2,351 figure is inflated and should not be quoted as capacity. It counts every KFF record that *could* sit opposite a small-source record — the same 30 CDC/MedPAC records reused hundreds of times.

Of the 47 CDC/MedPAC records that survive both the pre-filter and the quality gate, **30 carry both a population and a measure label**, and they distribute like this (§C, §D):

| population | cdc | medpac | KFF measures available opposite |
|---|---:|---:|---|
| medicare_beneficiaries | 0 | 14 | 6 |
| providers | 0 | 6 | 12 |
| older_adults | 5 | 0 | 7 |
| ma_enrollees | 0 | 2 | 3 |
| adults_general | 1 | 0 | 8 |
| low_income | 0 | 1 | 8 |
| dual_eligibles | 0 | 1 | 6 |
| **total anchors** | **6** | **24** | |

Every cross-source card must use one of these 30 records. Two-thirds of them describe just two populations (`medicare_beneficiaries`, `providers`), and MedPAC's measures on those populations are almost entirely `spending_cost` and `premium_costsharing`.

So the health-to-cost connection that standing decision 8 exists to serve comes from exactly two thin channels:

1. **CDC health-side (7 records) × KFF cost-side** — 22 shapes, 162 record-pairs. All about older adults and adults generally.
2. **MedPAC cost-side (24 anchors) × KFF health-side** — 58 shapes, 2,189 record-pairs.

---

## 5. Error bars — these are proxies, not labels

The population and measure labels are **regex keyword proxies**, priority-ordered with first-match-wins, not LLM labels and not the corpus-derived frozen dictionary that standing decision 6 calls for. The full lexicons are in the appendix. Their known weaknesses:

- **One label per record.** A record about low-income older women gets exactly one population. Priority order decides which, so `providers` outranks `employers_firms` and steals records about large firms.
- **Substring matching has no scope.** "poor health" matches the `low_income` pattern `\bpoor\b`. "number of vaccines children receive" matches `enrollment_count` via `\bnumber of\b`.
- **Measure is inferred from vocabulary, not from what the sentence asserts.** A sentence that merely mentions cost gets `spending_cost` even when it is reporting enrollment.

I hand-checked two samples to bound the error.

**Sample A — 30 random labeled pool records** (§9, dominated by KFF). Reading each record against its assigned labels: roughly **14 correct on both axes (~47%)**, ~10 correct on one axis and wrong on the other (~33%), ~6 clearly wrong on both (~20%).

**Sample B — all 47 CDC/MedPAC gate-surviving records**, printed in full (§E) and read individually. Precision is markedly better here — MedPAC's chart bullets are formulaic and dense — with roughly **3–4 clear label errors among the 30 anchors** (for example, a MedPAC record on self-reported health status labelled `low_income` because the phrase "good or fair health" contains "poor health" nearby; and a C-SNP enrollment-growth bullet labelled `spending_cost`).

**What this means for the headline numbers:**

- **30 anchors** is the most reliable figure — it comes from a set small enough to read by hand. Discounted for label error, call it **~26 defensible anchors**.
- **80 distinct pairing shapes** should be treated as an upper bound. Applying the KFF-side precision observed in Sample A, a defensible estimate of genuinely coherent, distinct cross-source pairing shapes is **roughly 40–60**, with a hard ceiling at 80 and a floor around 25.
- **2,351 record-pairs** is a combinatorial artefact. Do not plan against it.
- The **2.7% cross-source share** is robust to label noise, because noise affects the cross-source and within-source counts alike. The lopsidedness is real regardless of lexicon.

Every number here would move if the label dictionary changed. None of them would move enough to change the conclusion.

---

## 6. The topic pre-filter, not the corpus, is the bottleneck

**Command:** `python3 /tmp/pairing_analysis.py` §8 — the same pairing count run against the full 33,160-record corpus with the seed-topic pre-filter switched off.

| | selected pool | raw corpus | change |
|---|---:|---:|---:|
| cross-source record-pairs | 2,632 | 275,758 | ×105 |
| distinct pairing shapes | 95 | **352** | **×3.7** |
| populations in ≥2 sources | 7 of 20 | **14 of 20** | **×2** |
| medpac × kff record-pairs | 2,456 | 272,047 | |
| cdc × kff record-pairs | 171 | 3,700 | |
| cdc × medpac record-pairs | 5 | 11 | |

This is the decisive result. **Dropping the hand-curated topic pre-filter doubles the number of populations two sources both talk about and nearly quadruples the distinct cross-source pairing shapes.** The corpus contains far more cross-source material than the pipeline is currently allowed to see.

The mechanism is simple and worth stating plainly. The pre-filter keeps a similar *fraction* of every source (6.8% of KFF, 8.1% of MedPAC, 25% of CDC). Applied to a source with 32,611 records that leaves 2,232 — plenty. Applied to a source with 521 records it leaves 42, and to one with 28 records it leaves 7. A percentage-based filter is fine for the big source and fatal for the small ones. It is not that the seed topics are badly chosen; it is that *any* narrow keyword filter starves a 28-record source.

This directly answers the map's open question, "the fate of the six hand-curated topic seed lists": as a **selection gate** they cost more than they buy.

---

## 7. MedPAC's fragmentary text is not the problem

The map lists as unresolved: "Whether MedPAC chart bullets can yield propositions at all. Their text is fragmentary (chart captions, table cells) and the current quality gate drops much of it."

Measured, this concern is **not borne out**. Of MedPAC's 42 pool records, **40 survive the quality gate (95.2%)** — a *higher* pass rate than KFF's 85.1%. The only two drops are `table_dump`. CDC passes 7 of 7 (100%).

KFF's drop reasons, by contrast: 123 `heading`, 105 `too_short`, 73 `figure_label`, 17 `meta_reference`, 12 `fragment`, 3 `table_dump`.

MedPAC's problem is not that its text is unusable. Its problem is that only 42 of its 521 records are ever shown to the pipeline. That is a pre-filter problem, and §6 says how to fix it.

---

## 8. Sanity check: what the shipped cards already show

**Command:** `python3 /tmp/pairing_analysis2.py` §F, resolving each card's `evidence_ids` back to source.

`data/cards.json` holds 12 cards. **11 of 12 are already multi-source:** 8 are KFF+MedPAC, 3 are CDC+KFF, 1 is KFF-only. Zero are CDC+MedPAC — matching the structural finding in §4 exactly.

This looks like good news and should not be read as such. `orchestrator.py:69-91` scores clusters purely by source diversity (`len(sources) * 10.0`) and sorts descending, so the pipeline deliberately skims the very top of the barrel. Producing 12 multi-source cards from a substrate of ~30 anchors is expected. It demonstrates the barrel holds at least 12; it says nothing about whether it holds 40.

The current output is therefore consistent with the ceiling estimated in §5, and consistent with the map's own worry under "Card selection and ranking" — once pairings are cheap to generate, ranking has to do real work. On present evidence, cross-source pairings will *not* be cheap to generate until the pre-filter changes.

---

## 9. What should change

Two ways to handle it.

**Way one — keep the pre-filter, ship the pattern anyway.**
Ship "same group, different measure" against the existing 2,281-record pool. You get ~30 anchors and something like 40–60 defensible cross-source pairing shapes. That is enough for today's 12 cards and perhaps one refresh beyond it. Nothing changes in the pipeline, and the redesign's spec can be written and validated immediately. The cost is a hard ceiling: the system will run out of distinct cross-source insights quickly, and "cross-source insight" stays a claim resting on 30 records, most of which are about Medicare beneficiaries and providers.

**Way two — demote the seed topics from a selection gate to a labelling aid.**
Stop using the six keyword lists to decide which records enter the pool. Select instead on the thing the redesign already needs: a record enters the working pool if it carries **both** a population label and a measure label from the corpus-derived frozen dictionary (standing decision 6). That dictionary has to be built anyway. On the raw corpus this selection yields 14 populations shared by ≥2 sources instead of 7, and 352 distinct cross-source pairing shapes instead of 95. MedPAC contributes hundreds of records rather than 42. The cost is a bigger candidate pool to label and rank, and the label dictionary becomes load-bearing earlier in the schedule than planned.

**Recommendation: way two, with way one as the interim.**

Write and validate the spec now against the existing pool — 30 anchors is enough to prove the card shape and the bridge mechanics work — but write the spec so that pool *selection* is a labelling step, not a keyword step, and record the seed topics' removal as the change that unlocks the cross-source ambition. The one-line why: the measurement shows the corpus has roughly four times the cross-source material the pipeline is currently allowed to see, and the only thing standing between the two is a filter the map has already flagged as a known defect.

**What should not change: the cross-source ambition itself, and the pattern shipped first.** Both survive the measurement. "Same group, different measure" is the pattern the overlap actually supports — the shared cells are precisely places where MedPAC or CDC measures one thing about a group and KFF measures another. The alternative patterns would fare worse: "same measure, different group" needs two sources measuring the *same* thing, and CDC and MedPAC share almost no measures with each other at all (§2).

One caveat to carry forward: because CDC×MedPAC yields zero pairings, **every cross-source card routes through KFF**. Any ranking rule that treats "multi-source" as a single binary quality will not distinguish a genuinely triangulated card from "KFF plus one MedPAC bullet". That is worth a line in the spec.

---

## Appendix: reproducing every number

Environment: repo at `/Users/aryan/Documents/GitHub/InsightTiles`, evidence store at `evidence/`, measured 2026-08-31.

### Direct counts

```bash
wc -l evidence/cdc.jsonl evidence/medpac.jsonl evidence/kff.discovery.union.selected.jsonl
#      28 evidence/cdc.jsonl
#   32611 evidence/kff.discovery.union.selected.jsonl
#     521 evidence/medpac.jsonl
#   33160 total
```

### The analysis scripts

Two throwaway scripts were run, `/tmp/pairing_analysis.py` (pass 1: corpus counts, pools, populations, measures, pairing capacity, raw-corpus counterfactual, validation samples) and `/tmp/pairing_analysis2.py` (pass 2: quality-gate survival, post-gate pairing capacity, shipped-card composition). Pass 2 imports pass 1. Both are read-only.

The load-bearing definitions are reproduced below so the numbers can be rebuilt from scratch.

**Pool selection** — copied verbatim from `insighttiles/pipeline/clusterer.py`, using the union of all six `SEED_TOPICS` keyword lists:

```python
def keyword_prefilter(records, keywords):
    low = [k.lower() for k in keywords]
    return [r for r in records
            if any(kw in (r.get("exact_text", "") or "").lower() for kw in low)]

ALL_KEYWORDS = [k.lower() for kws in SEED_TOPICS.values() for k in kws]
pool = keyword_prefilter(all_records, ALL_KEYWORDS)   # -> 2281
```

**Population proxy** — priority-ordered, first match wins, case-insensitive:

```python
POPULATION = [
    ("dual_eligibles",        r"dual[- ]eligible|\bduals\b|dually enrolled"),
    ("ma_enrollees",          r"medicare advantage enrollee|\bMA enrollee|medicare advantage plan member"),
    ("medicare_beneficiaries", r"\bbeneficiar"),
    ("medicaid_enrollees",    r"medicaid enrollee|medicaid beneficiar|chip enrollee|medicaid member"),
    ("marketplace_enrollees", r"marketplace enrollee|exchange enrollee|aca enrollee|marketplace consumer"),
    ("uninsured",             r"\buninsured\b"),
    ("providers",             r"\bphysicians?\b|\bhospitals?\b|nursing home|\bclinicians?\b|home health agenc|skilled nursing|\bproviders?\b"),
    ("employers_firms",       r"\bemployers?\b|\bfirms?\b"),
    ("workers",               r"\bworkers?\b|\bemployees\b|covered worker"),
    ("children",              r"\bchildren\b|\bkids\b|pediatric|\binfants?\b|\badolescents?\b"),
    ("older_adults",          r"older adult|adults? aged? 65|65 (?:years )?(?:and|or) older|\b65\+|\bseniors?\b|\belderly\b"),
    ("women",                 r"\bwomen\b|\bfemales?\b|\bmaternal\b|\bmothers?\b"),
    ("men",                   r"\bmen\b|\bmales?\b"),
    ("families_households",   r"\bfamilies\b|\bhouseholds?\b"),
    ("low_income",            r"low[- ]income|\bpoverty\b|\bpoor\b"),
    ("rural_residents",       r"\brural\b"),
    ("race_ethnicity_groups", r"\bBlack\b|\bHispanic\b|\bLatino\b|\bAsian\b|American Indian|\bWhite (?:adults|people|persons)"),
    ("veterans",              r"\bveterans?\b"),
    ("adults_general",        r"\badults?\b"),
    ("states",                r"\bstates?\b"),
]
```

**Measure proxy** — priority-ordered, first match wins; falls back to a `values[].unit` family when no keyword matches:

```python
METRIC = [
    ("premium_costsharing",  r"\bpremium|\bdeductible|out[- ]of[- ]pocket|cost[- ]sharing|\bcopay|coinsurance"),
    ("spending_cost",        r"\bspend|\bspending\b|\bcost\b|\bcosts\b|expenditure|\bpayments?\b|\bbillion\b|\bmillion\b|\bprices?\b|\brevenue"),
    ("enrollment_count",     r"\benroll|\bnumber of\b|\bmillion people\b|\bcovered by\b|\bsigned up\b"),
    ("coverage_rate",        r"uninsured rate|coverage rate|\binsured\b|\bcoverage\b"),
    ("mortality_lifeexp",    r"\bmortality\b|\bdeaths?\b|life expectancy|\bfatal|leading causes of death"),
    ("prevalence_disease",   r"prevalence|incidence|\bdiagnosed\b|\bdiabetes\b|\bhypertension\b|\bobesity\b|\barthritis\b|chronic condition|chronic disease"),
    ("health_status",        r"health status|fair or poor health|self[- ]reported health|difficulty with self care|\bdisability\b"),
    ("utilization",          r"\bvisits?\b|\badmissions?\b|\bdischarges?\b|utilization|\bstays?\b|\bencounters?\b|use of services"),
    ("access_affordability", r"\baccess\b|delayed care|unmet need|affordab|\bskipped\b|medical debt"),
    ("vaccination",          r"vaccinat|\bvaccine|immuniz"),
    ("quality_outcomes",     r"readmission|\bquality\b|patient experience|\bsatisfaction\b"),
]

UNIT_FAMILY = {
    "usd": "spending_cost", "usd_billion": "spending_cost",
    "usd_million": "spending_cost", "usd_trillion": "spending_cost",
    "dollars": "spending_cost",
    "percent": "rate_share", "percentage": "rate_share", "pct": "rate_share",
    "count": "enrollment_count", "people": "enrollment_count",
    "millions": "enrollment_count", "number": "enrollment_count",
    "years": "duration", "year": "duration",
    "per_100000": "rate_share", "rate": "rate_share",
}
```

**Label coverage** on the selected pool: population 1,844 / 2,281 (80.8%), measure 2,206 / 2,281 (96.7%), both 1,797 / 2,281 (78.8%). On the raw corpus: both 17,795 / 33,160 (53.7%).

**Pairing count** — the "same group, different measure" rule:

```python
idx = defaultdict(lambda: defaultdict(Counter))   # population -> source -> measure -> count
for r in records:
    p, m = label_population(r["exact_text"]), label_metric(r)
    if p and m:
        idx[p][source_of(r)][m] += 1

raw_pairs, shapes = 0, set()
for p in idx:
    for s1, s2 in combinations(("cdc", "medpac", "kff"), 2):
        for m1, n1 in idx[p][s1].items():
            for m2, n2 in idx[p][s2].items():
                if m1 == m2:
                    continue
                raw_pairs += n1 * n2
                shapes.add((p, frozenset((m1, m2)), frozenset((s1, s2))))
```

**Quality gate** — applied before the post-gate counts, using the pipeline's own function:

```python
from insighttiles.pipeline.claim_extractor import _first_sentence, claim_quality_issue
kept = [r for r in pool
        if claim_quality_issue(_first_sentence(r.get("exact_text", "") or "")) is None]
# -> 1946 of 2281
```

### Source classification

`source_of()` reads `source_id`, which is unambiguous across the store: `kff` (32,611), `medpac-databook-2026` (521), `cdc-faststats-older-adult-health` (28). No record was classified `unknown`.
