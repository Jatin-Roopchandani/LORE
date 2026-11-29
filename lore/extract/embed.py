"""Write the four artifacts a unit produces, identically in both tiers.

The manifest keeps its `gpu_seconds` field (the unit's wall time) so every
manifest already on disk and every new one read the same way.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pyarrow as pa

from lore import fs
from lore.extract.runner import ExtractionResult

# nomic-embed-text-v1.5 expects a task-instruction prefix on every input;
# without one, embeddings are out-of-distribution for the model. Both
# tiers embed through this module, so the prefixes live here once rather
# than in each tier, where they could silently drift apart. DOCUMENT_PREFIX
# is applied at extraction time (this module's callers); QUERY_PREFIX is
# for the Phase 3 query path — kept alongside it so the two sides match.
DOCUMENT_PREFIX = "search_document: "
QUERY_PREFIX = "search_query: "

# Per-model embedding metadata for multilingual and English Ollama embedders.
# Matching uses the base model name (before any `:tag`).
_EMBED_SPECS: dict[str, tuple[int, str, str]] = {
    # (dim, document_prefix, query_prefix)
    "nomic-embed-text": (768, "search_document: ", "search_query: "),
    "nomic-embed-text-v2-moe": (768, "search_document: ", "search_query: "),
    "bge-m3": (1024, "", ""),
    "snowflake-arctic-embed2": (1024, "", "query: "),
    "multilingual-e5-large": (1024, "passage: ", "query: "),
    "mxbai-embed-large": (1024, "", "Represent this sentence for searching relevant passages: "),
    "paraphrase-multilingual": (768, "", ""),
}


def _model_base(model: str | None) -> str:
    return (model or "nomic-embed-text").strip().lower().split(":", 1)[0]


def document_prefix(model: str | None = None) -> str:
    """Task prefix prepended to passages before embedding with `model`."""
    if model is None:
        return DOCUMENT_PREFIX
    spec = _EMBED_SPECS.get(_model_base(model))
    return spec[1] if spec is not None else ""


def query_prefix(model: str | None = None) -> str:
    """Task prefix prepended to queries before embedding with `model`."""
    if model is None:
        return QUERY_PREFIX
    spec = _EMBED_SPECS.get(_model_base(model))
    return spec[2] if spec is not None else ""


def embed_dim(model: str | None = None) -> int:
    """Expected vector dimension for `model` (default 768)."""
    if model is None:
        return 768
    spec = _EMBED_SPECS.get(_model_base(model))
    return spec[0] if spec is not None else 768


def write_unit_outputs(
    dest: Path,
    *,
    unit_id: str,
    book_id: str,
    chunk_ids: list[str],
    result: ExtractionResult,
    vectors: list[list[float]],
    model: str,
    embed_model: str,
    gpu_seconds: float,
    schema_version: str,
    started_at: str,
) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    columns: dict[str, list] = {
        key: []
        for key in (
            "chunk_id", "book_id", "subject", "predicate", "object", "evidence",
            "confidence", "entity_names", "entity_kinds", "extractor_model", "run_id",
        )
    }
    for item in result.results:
        names = [entity.name for entity in item.extraction.entities]
        kinds = [entity.kind for entity in item.extraction.entities]
        for triplet in item.extraction.triplets:
            columns["chunk_id"].append(item.chunk_id)
            columns["book_id"].append(book_id)
            columns["subject"].append(triplet.subject)
            columns["predicate"].append(triplet.predicate)
            columns["object"].append(triplet.object)
            columns["evidence"].append(triplet.evidence)
            columns["confidence"].append(triplet.confidence)
            columns["entity_names"].append(names)
            columns["entity_kinds"].append(kinds)
            columns["extractor_model"].append(model)
            columns["run_id"].append(unit_id)
    # Every file is written durably and atomically (lore.fs), and the
    # manifest LAST: a unit whose manifest is whole had all four land.
    fs.atomic_write_parquet(dest / "triplets.parquet", pa.table(columns))
    fs.atomic_write_parquet(
        dest / "embeddings.parquet",
        pa.table({
            "chunk_id": chunk_ids,
            "vector": vectors,
            "embed_model": [embed_model] * len(chunk_ids),
        }),
    )
    fs.atomic_write_text(dest / "dead_letter.jsonl", "".join(
        json.dumps({
            "chunk_id": dead.chunk_id,
            "raw_output": dead.raw_output,
            "error": dead.error,
        })
        + "\n"
        for dead in result.dead_letters
    ))
    fs.atomic_write_text(
        dest / "manifest.json",
        json.dumps({
            "unit_id": unit_id,
            "chunks_in": len(chunk_ids),
            "chunks_ok": len(result.results),
            "chunks_dead": len(result.dead_letters),
            "gpu_seconds": gpu_seconds,
            "model": model,
            "embed_model": embed_model,
            "schema_version": schema_version,
            "started_at": started_at,
            "finished_at": datetime.now(timezone.utc).isoformat(),
        }, indent=2)
    )
