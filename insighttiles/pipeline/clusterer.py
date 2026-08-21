"""Clusterer stage.

Contract (from design.md §"Clusterer is pluggable"):

    cluster(evidence_records) -> List[Cluster]

Each `Cluster` has `{candidate_topic: str, evidence_ids: List[str]}`.
A clusterer's only job is to group evidence records that plausibly belong
to the same candidate insight. Downstream stages consume the output
without modification.

The interface is declared as a `Clusterer` Protocol so swapping strategies
(e.g. topic-overlap, embedding-similarity, template-based) is a one-line
assignment in the pipeline orchestrator.

Real strategy (task 2.2): topic-overlap seeded clustering with a
vector-store sub-clustering step.

Why this shape (and not naive substring/locator matching):
    - `locator` is adapter-specific and does not overlap across sources
      (e.g. KFF's is mostly "Introduction"), so it cannot produce
      cross-source clusters, which the design doc explicitly wants.
    - Naive "one cluster per topic" does not work either: at full-corpus
      scale a topic like "Public Health" keyword-matches 600+ KFF records
      alone, which is not a candidate insight, it is the entire corpus
      filtered by keyword.

So clustering happens in three steps:
    1. Keyword pre-filter: build a per-topic candidate pool (bounds the
       embedding work and gives the resulting Cluster a human-readable
       `candidate_topic` label).
    2. Embed + store: each pooled record's `exact_text` is embedded with
       a local sentence-transformer model (BAAI/bge-small-en-v1.5 via
       fastembed, 384-dim, ONNX, CPU) and upserted into a local Qdrant
       collection. Embeddings are cached by `evidence_id` so re-runs
       don't re-embed unchanged records. fastembed's native `parallel`
       parameter is used to embed multiple texts concurrently.
    3. Vector-space sub-clustering: for each record in the pool, query
       Qdrant for its nearest neighbors above a similarity threshold,
       then greedily merge the most similar pairs into size-capped
       clusters. The size cap prevents the classic single-linkage
       "chaining" failure, where a few weak bridging pairs transitively
       merge hundreds of unrelated records into one blob.

No server, no Docker: Qdrant runs in local/embedded mode (on-disk, no
network), matching the project's "no vector database for 2,000 rows...
unless it's actually warranted" philosophy, now that the corpus is real.
"""

from __future__ import annotations

import logging
import os
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from insighttiles.pipeline.card import Cluster

logger = logging.getLogger(__name__)


@runtime_checkable
class Clusterer(Protocol):
    """Pluggable clusterer contract.

    Any object with a `cluster(records) -> list[Cluster]` method satisfies
    this Protocol. `runtime_checkable` lets the orchestrator assert that a
    configured clusterer implements the contract before invoking it.
    """

    def cluster(self, evidence_records: list[dict[str, Any]]) -> list[Cluster]:
        """Group evidence records into candidate clusters.

        Args:
            evidence_records: Verbatim records produced by the adapters.
                Each record carries `evidence_id`, `locator`,
                `locator_detail`, `exact_text`, etc.

        Returns:
            A list of Clusters. See module docstring for invariants.
        """
        ...


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Local on-disk paths. Both are gitignored (.models/, .qdrant/).
PROJECT_ROOT = Path(__file__).resolve().parents[2]
EMBEDDING_MODEL_PATH = PROJECT_ROOT / ".models" / "bge-small-en-v1.5"
QDRANT_STORAGE_PATH = PROJECT_ROOT / ".qdrant"

EMBEDDING_MODEL_NAME = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIM = 384

EMBEDDING_CACHE_COLLECTION = "evidence_embeddings"
TOPIC_POOL_COLLECTION_PREFIX = "topic_pool_"

# Tuned empirically against the real evidence store. Below ~0.55, near-
# everything in a topic pool chains into one giant component (semantic
# similarity is much denser than lexical TF-IDF was); above ~0.75,
# cross-source matches start disappearing (KFF prose and MedPAC bullets
# rarely share enough semantic content at higher thresholds).
SIMILARITY_THRESHOLD = 0.65

# Caps cluster (and therefore future card claim-list) size. Without a cap,
# greedy merging still tends toward one large component per topic at
# full-corpus scale. 6 keeps a cluster's claims readable on one card while
# still allowing multi-claim, multi-source synthesis.
MAX_CLUSTER_SIZE = 6

# fastembed truncates inputs at 512 tokens; longer text is silently cut.
# Pre-truncating to ~2000 chars keeps the tokenizer fast and avoids
# wasting cycles on the tail of long chart bullets that won't influence
# the embedding anyway.
MAX_TEXT_CHARS = 2000

# Number of worker processes fastembed uses for tokenization + ONNX
# inference. None = single-threaded (no multiprocessing), 0 = use all CPU
# cores, N>0 = use N workers. Data-parallel via multiprocessing has
# model-load overhead per worker (each loads its own copy of the ONNX
# model into RAM), so 2-4 is usually the sweet spot for bge-small.
#
# Note: multiprocessing requires OS-level semaphore support, which some
# sandboxed environments block. If you see PermissionError on
# multiprocessing.Lock, set this to None.
#
# Override via the INSIGHTTILES_EMBED_PARALLEL env var. None = "0", any
# positive int = that many workers.
EMBEDDING_PARALLEL = (
    None
    if os.environ.get("INSIGHTTILES_EMBED_PARALLEL", "0") == "0"
    else int(os.environ.get("INSIGHTTILES_EMBED_PARALLEL", "0"))
)


# ---------------------------------------------------------------------------
# Seed topics
# ---------------------------------------------------------------------------
#
# Chosen from the West Health Mosaic topic taxonomy
# (https://westhealthmosaic.com/all-topics), then validated against real
# keyword hit-counts across all three evidence sources (see design.md's
# Future Scope note for the follow-up: replace this hand-curated list with
# per-source topic modeling). Keywords are phrases, not bare words, to
# avoid over-broad matches (e.g. bare "enrolled" or "medicare" match nearly
# everything; "enrollment grew" / "premium contribution" do not).
#
# CDC (28 records) only has signal in the first three topics — that is
# CDC's actual role in this pipeline: flavoring on health-status topics,
# not a spine source for financial/coverage topics.
SEED_TOPICS: dict[str, list[str]] = {
    "Health Status of Older Adults": [
        "health status",
        "fair or poor health",
        "life expectancy",
        "difficulty with self care",
        "leading causes of death",
        "mortality rate",
    ],
    "Chronic Conditions": [
        "chronic condition",
        "chronic disease",
        "diabetes",
        "hypertension",
        "arthritis",
        "obesity",
    ],
    "Public Health": [
        "public health",
        "vaccination",
        "vaccine coverage",
        "life expectancy",
        "mortality rate",
    ],
    "Premium Burden": [
        "premium burden",
        "premium contribution",
        "premium increase",
        "premium subsidy",
        "premium share",
        "spend on premiums",
        "premium payment",
    ],
    "Spending Growth": [
        "spending growth",
        "spending increase",
        "projected spending",
        "spending trend",
        "growth in spending",
        "spending is projected",
        "spending is expected to grow",
    ],
    "Enrollment Trends": [
        "enrollment grew",
        "enrollment increased",
        "enrollment declined",
        "enrollment trend",
        "open enrollment",
        "sign-up period",
        "rise in enrollment",
        "enrollment has grown",
        "projected enrollment",
        "enrollment is expected",
        "enrollment growth",
    ],
}


# ---------------------------------------------------------------------------
# Lazy-loaded singletons (so importing this module is cheap and tests can
# monkeypatch the underlying clients without paying the model-load cost).
# ---------------------------------------------------------------------------

_embedding_model = None
_qdrant_client = None


def _get_embedding_model():
    """Lazy-load the fastembed TextEmbedding model from local files."""
    global _embedding_model
    if _embedding_model is None:
        from fastembed import TextEmbedding  # local import: keep top-level cheap

        if not EMBEDDING_MODEL_PATH.exists():
            raise FileNotFoundError(
                f"Embedding model not found at {EMBEDDING_MODEL_PATH}. "
                "See clusterer.py module docstring for download instructions."
            )
        logger.info(
            "loading embedding model: name=%s path=%s parallel=%s",
            EMBEDDING_MODEL_NAME,
            EMBEDDING_MODEL_PATH,
            EMBEDDING_PARALLEL if EMBEDDING_PARALLEL else "cpu_count",
        )
        t0 = time.perf_counter()
        _embedding_model = TextEmbedding(
            model_name=EMBEDDING_MODEL_NAME,
            specific_model_path=str(EMBEDDING_MODEL_PATH),
            threads=EMBEDDING_PARALLEL,
        )
        logger.info("embedding model loaded in %.2fs", time.perf_counter() - t0)
    return _embedding_model


def _get_qdrant_client():
    """Lazy-init the local Qdrant client (on-disk, no server)."""
    global _qdrant_client
    if _qdrant_client is None:
        from qdrant_client import QdrantClient  # local import

        QDRANT_STORAGE_PATH.mkdir(parents=True, exist_ok=True)
        logger.info("opening local Qdrant at %s", QDRANT_STORAGE_PATH)
        _qdrant_client = QdrantClient(path=str(QDRANT_STORAGE_PATH))
    return _qdrant_client


# ---------------------------------------------------------------------------
# Embedding cache
# ---------------------------------------------------------------------------
#
# Embedding is the slow step (~0.1s/text on CPU). We cache by evidence_id
# in a dedicated Qdrant collection so re-runs only embed new/changed
# records. The cache is keyed by a stable integer hash of evidence_id
# (Qdrant point IDs must be integers or UUIDs, not arbitrary strings).

def _stable_point_id(evidence_id: str) -> int:
    """Deterministic 63-bit integer ID for a given evidence_id string."""
    import hashlib

    digest = hashlib.sha1(evidence_id.encode("utf-8")).digest()
    # Take the first 8 bytes and mask to signed 63-bit to fit Qdrant's
    # integer ID range on all platforms.
    return int.from_bytes(digest[:8], "big") & 0x7FFFFFFFFFFFFFFF


def _ensure_cache_collection(client) -> None:
    """Create the embedding cache collection if it doesn't exist."""
    from qdrant_client.models import Distance, VectorParams

    if not client.collection_exists(EMBEDDING_CACHE_COLLECTION):
        logger.info("creating Qdrant collection: %s", EMBEDDING_CACHE_COLLECTION)
        client.create_collection(
            collection_name=EMBEDDING_CACHE_COLLECTION,
            vectors_config=VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE),
        )


def _cached_evidence_ids(client) -> set[str]:
    """Return the set of evidence_ids whose embeddings are already cached."""
    cached: set[str] = set()
    offset = None
    while True:
        records, offset = client.scroll(
            collection_name=EMBEDDING_CACHE_COLLECTION,
            limit=1000,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        for record in records:
            payload = record.payload or {}
            eid = payload.get("evidence_id")
            if eid:
                cached.add(eid)
        if offset is None:
            break
    return cached


def _embed_and_cache(records: list[dict[str, Any]]) -> None:
    """Embed records that aren't already in the cache, then upsert."""
    from qdrant_client.models import PointStruct

    if not records:
        return

    client = _get_qdrant_client()
    _ensure_cache_collection(client)
    cached = _cached_evidence_ids(client)

    to_embed = [r for r in records if r["evidence_id"] not in cached]
    logger.info(
        "embedding cache: %d records total, %d already cached, %d to embed",
        len(records),
        len(cached),
        len(to_embed),
    )
    if not to_embed:
        return

    model = _get_embedding_model()
    texts = [(r.get("exact_text", "") or "")[:MAX_TEXT_CHARS] for r in to_embed]
    logger.info(
        "embedding %d texts (parallel=%s, batch_size=64, max_chars=%d)",
        len(texts),
        EMBEDDING_PARALLEL if EMBEDDING_PARALLEL else "cpu_count",
        MAX_TEXT_CHARS,
    )
    t0 = time.perf_counter()
    # fastembed.embed returns a generator; we iterate with progress
    # logging instead of list()-ing, so we can see the embedding step
    # moving on long batches (2280+ texts takes ~5min, no visibility
    # without progress).
    vectors = []
    total = len(texts)
    last_log = t0
    for done, vec in enumerate(model.embed(texts, batch_size=64, parallel=EMBEDDING_PARALLEL), 1):
        vectors.append(vec)
        now = time.perf_counter()
        # Log every 5s (or every 100 texts, whichever comes first).
        if now - last_log >= 5.0 or done == total or done % 100 == 0:
            elapsed = now - t0
            rate = done / elapsed if elapsed > 0 else 0.0
            remaining = (total - done) / rate if rate > 0 else 0.0
            logger.info(
                "embedding progress: %d/%d (%.1f%%) elapsed=%.1fs rate=%.1f/s eta=%.1fs",
                done,
                total,
                100.0 * done / total,
                elapsed,
                rate,
                remaining,
            )
            last_log = now
    elapsed = time.perf_counter() - t0
    rate = len(texts) / elapsed if elapsed > 0 else 0.0
    logger.info(
        "embedding done: %d vectors in %.2fs (%.1f texts/sec)",
        len(vectors),
        elapsed,
        rate,
    )

    points = [
        PointStruct(
            id=_stable_point_id(r["evidence_id"]),
            vector=vec.tolist() if hasattr(vec, "tolist") else list(vec),
            payload={"evidence_id": r["evidence_id"]},
        )
        for r, vec in zip(to_embed, vectors)
    ]
    logger.info("upserting %d points into %s", len(points), EMBEDDING_CACHE_COLLECTION)
    client.upsert(collection_name=EMBEDDING_CACHE_COLLECTION, points=points, wait=True)


# ---------------------------------------------------------------------------
# Topic-pool clustering
# ---------------------------------------------------------------------------


def _keyword_prefilter(
    evidence_records: list[dict[str, Any]], keywords: list[str]
) -> list[dict[str, Any]]:
    """Return records whose exact_text contains at least one keyword phrase."""
    lowered_keywords = [k.lower() for k in keywords]
    return [
        record
        for record in evidence_records
        if any(kw in (record.get("exact_text", "") or "").lower() for kw in lowered_keywords)
    ]


def _size_capped_greedy_cluster(
    pool: list[dict[str, Any]],
    min_similarity: float,
    max_size: int,
) -> list[list[int]]:
    """Group pool indices into size-capped clusters by greedy similarity merge.

    For each record in the pool, queries the embedding cache for its
    nearest neighbors above `min_similarity`, then greedily merges the
    most similar pairs into clusters, refusing any merge that would push
    a cluster past `max_size`. That directly prevents chaining: a few
    weak bridging pairs can no longer transitively pull hundreds of
    unrelated records into one blob.

    Returns:
        A list of index groups (each a list of positions into `pool`),
        including singleton groups for records that never matched a peer
        above `min_similarity`. Callers filter singletons out.
    """
    client = _get_qdrant_client()
    n = len(pool)

    # Collect candidate edges (i, j, similarity) from each record's
    # nearest-neighbor search. We dedupe so each pair is considered once.
    edges: dict[tuple[int, int], float] = {}
    logger.debug("querying nearest neighbors for %d pool records", n)
    for i, record in enumerate(pool):
        point_id = _stable_point_id(record["evidence_id"])
        # limit=max_size so we get enough neighbors to fill a cluster
        # without dragging in weak long-tail matches.
        hits = client.query_points(
            collection_name=EMBEDDING_CACHE_COLLECTION,
            query=point_id,
            using="",
            limit=max_size,
            with_payload=False,
            with_vectors=False,
            score_threshold=min_similarity,
        )
        for hit in hits.points:
            if hit.id == point_id:
                continue
            # Reverse-lookup: hit.id -> pool index.
            j = _point_id_to_index.get(hit.id)
            if j is None or j == i:
                continue
            pair = (min(i, j), max(i, j))
            if pair not in edges or hit.score > edges[pair]:
                edges[pair] = hit.score

    sorted_edges = sorted(edges.items(), key=lambda kv: -kv[1])
    logger.debug("collected %d candidate edges above threshold %.2f", len(sorted_edges), min_similarity)

    parent = list(range(n))
    size = [1] * n

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    merges = 0
    for (i, j), _sim in sorted_edges:
        root_i, root_j = find(i), find(j)
        if root_i == root_j:
            continue
        if size[root_i] + size[root_j] > max_size:
            continue
        if size[root_i] < size[root_j]:
            root_i, root_j = root_j, root_i
        parent[root_j] = root_i
        size[root_i] += size[root_j]
        merges += 1

    logger.debug("performed %d merges (size cap=%d)", merges, max_size)

    groups: dict[int, list[int]] = defaultdict(list)
    for i in range(n):
        groups[find(i)].append(i)
    return list(groups.values())


# Reverse-lookup table from Qdrant point ID back to pool index. Rebuilt
# per call to _size_capped_greedy_cluster so it stays scoped to the
# current pool.
_point_id_to_index: dict[int, int] = {}


def cluster(evidence_records: list[dict[str, Any]]) -> list[Cluster]:
    """Topic-overlap clustering with vector-store sub-clustering.

    For each seed topic: build a keyword-matched candidate pool, embed
    the pool (cached), then sub-cluster by nearest-neighbor similarity
    with a size cap, so each emitted Cluster is a small, coherent group
    of records rather than an entire keyword-matched pool.

    Args:
        evidence_records: Verbatim records produced by the adapters.

    Returns:
        A list of Clusters, each with 2+ evidence_ids (see module
        docstring for the revised invariants: not every input record
        necessarily appears in a Cluster, and a record may appear in more
        than one).
    """
    if not evidence_records:
        logger.info("cluster: empty input, returning []")
        return []

    logger.info("cluster: starting on %d evidence records", len(evidence_records))
    t_total = time.perf_counter()

    # Build the union of all topic pools first, so we only embed records
    # that actually need an embedding. Embedding the full corpus is
    # wasteful: at ~0.1s/text, 33k records would take ~55 minutes, while
    # the topic pools together cover only ~2.5k records (~13x less work).
    all_keywords = [kw for kws in SEED_TOPICS.values() for kw in kws]
    records_to_embed = _keyword_prefilter(evidence_records, all_keywords)
    logger.info(
        "cluster: %d records match at least one seed-topic keyword (%.1f%% of corpus)",
        len(records_to_embed),
        100 * len(records_to_embed) / max(len(evidence_records), 1),
    )
    _embed_and_cache(records_to_embed)

    all_clusters: list[Cluster] = []
    global _point_id_to_index

    for topic, keywords in SEED_TOPICS.items():
        pool = _keyword_prefilter(evidence_records, keywords)
        logger.info("topic '%s': pool size=%d", topic, len(pool))
        if len(pool) < 2:
            continue

        _point_id_to_index = {
            _stable_point_id(r["evidence_id"]): i for i, r in enumerate(pool)
        }

        groups = _size_capped_greedy_cluster(pool, SIMILARITY_THRESHOLD, MAX_CLUSTER_SIZE)
        non_trivial = [g for g in groups if len(g) >= 2]
        logger.info(
            "topic '%s': %d groups, %d non-trivial clusters",
            topic,
            len(groups),
            len(non_trivial),
        )
        for group in non_trivial:
            evidence_ids = [str(pool[i]["evidence_id"]) for i in group]
            all_clusters.append(Cluster(candidate_topic=topic, evidence_ids=evidence_ids))

    logger.info(
        "cluster: done in %.2fs, %d clusters emitted",
        time.perf_counter() - t_total,
        len(all_clusters),
    )
    return all_clusters


# Default clusterer the orchestrator will pick up in task 6.1. Exposed as a
# module attribute (not a constant import) so tests can monkeypatch it.
DEFAULT_CLUSTERER: Clusterer = cluster  # type: ignore[assignment]
