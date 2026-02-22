"""
rag.py – Lightweight RAG system for Polytopia game rules.

Chunks spec documents from specs/, embeds via Gemini Embedding API,
and retrieves relevant rule chunks for strategic priorities.
"""

import json
import math
import os
import re
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

import config

EMBED_API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/{}:embedContent"
)

# ── Chunking ──────────────────────────────────────────────────────────────────

_MIN_CHUNK_LEN = 20    # discard chunks shorter than this
_MAX_CHUNK_LEN = 2000  # split oversized chunks at paragraph boundaries


def _split_by_headings(text, source_file):
    """Split markdown text into chunks by any heading level (# through ####).

    Chunks that exceed _MAX_CHUNK_LEN are further split at paragraph
    boundaries (double newlines) to keep each chunk a reasonable size.
    """
    lines = text.split("\n")
    chunks = []
    section = "Introduction"
    buf = []

    for line in lines:
        match = re.match(r"^#{1,4}\s+(.+)$", line.strip())
        if match:
            _flush_chunk(chunks, buf, section, source_file)
            section = match.group(1).strip()
            buf = []
        else:
            buf.append(line)

    _flush_chunk(chunks, buf, section, source_file)
    return chunks


def _flush_chunk(chunks, lines, section, source):
    """Append a chunk if it has enough content. Split large chunks."""
    body = "\n".join(lines).strip()
    if not body or len(body) <= _MIN_CHUNK_LEN:
        return

    # If small enough, emit as-is
    if len(body) <= _MAX_CHUNK_LEN:
        chunks.append({
            "text": "## {}\n\n{}".format(section, body),
            "source": source,
            "section": section,
        })
        return

    # Split large chunks at paragraph boundaries
    paragraphs = re.split(r"\n\n+", body)
    part_buf = []
    part_len = 0
    part_num = 1

    for para in paragraphs:
        if part_len + len(para) > _MAX_CHUNK_LEN and part_buf:
            _emit_part(chunks, part_buf, section, source, part_num)
            part_num += 1
            part_buf = []
            part_len = 0
        part_buf.append(para)
        part_len += len(para) + 2  # account for "\n\n"

    if part_buf:
        _emit_part(chunks, part_buf, section, source, part_num)


def _emit_part(chunks, paragraphs, section, source, part_num):
    """Emit a numbered sub-chunk."""
    label = "{} (part {})".format(section, part_num) if part_num > 1 else section
    body = "\n\n".join(paragraphs).strip()
    if body and len(body) > _MIN_CHUNK_LEN:
        chunks.append({
            "text": "## {}\n\n{}".format(label, body),
            "source": source,
            "section": label,
        })


def chunk_specs(specs_dir):
    """Load all .md files from specs_dir and split into chunks.

    Returns:
        list[dict]: Each dict has keys: text, source, section.
    """
    specs_dir = os.path.abspath(specs_dir)
    all_chunks = []
    for filename in sorted(os.listdir(specs_dir)):
        if filename.endswith(".md"):
            path = os.path.join(specs_dir, filename)
            with open(path, "r", encoding="utf-8") as f:
                all_chunks.extend(_split_by_headings(f.read(), filename))
    return all_chunks


# ── Embedding ─────────────────────────────────────────────────────────────────


def embed_text(api_key, text, model=None):
    """Embed a single text string via Gemini Embedding API.

    Returns:
        list[float] (768-dim vector), or None on failure.
    """
    model = model or config.EMBEDDING_MODEL
    url = EMBED_API_URL.format(model) + "?key=" + api_key
    payload = {
        "model": "models/" + model,
        "content": {"parts": [{"text": text}]},
    }

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return body["embedding"]["values"]
    except urllib.error.HTTPError as exc:
        err = exc.read().decode("utf-8", errors="replace")
        print("  ⚠ Embedding API error {}: {}".format(exc.code, err[:300]))
    except (KeyError, TypeError):
        print("  ⚠ Unexpected embedding response")
    except Exception as exc:
        print("  ⚠ Embedding error: {}".format(exc))
    return None


def _vec_norm(v):
    """Euclidean norm of a vector."""
    return math.sqrt(sum(x * x for x in v))


def _cosine_similarity(a, norm_a, b, norm_b):
    """Cosine similarity using pre-computed norms."""
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (norm_a * norm_b)


# ── Index ─────────────────────────────────────────────────────────────────────


def build_index(api_key, specs_dir):
    """Build the RAG index: chunk specs, embed all chunks (in parallel).

    Caches embeddings to state/rag_cache.json. Pre-computes vector norms
    for O(1) cosine similarity during retrieval.

    Returns:
        list[dict]: Each dict has keys: text, source, section, embedding, norm.
    """
    chunks = chunk_specs(specs_dir)
    cache_path = config.RAG_CACHE_FILE

    # Load cached embeddings
    cached = _load_cache(cache_path)

    # Determine which chunks need embedding
    to_embed = []
    for chunk in chunks:
        key = _cache_key(chunk)
        if key not in cached:
            to_embed.append(chunk)

    # Embed uncached chunks in parallel
    if to_embed:
        print("  Embedding {} new chunks...".format(len(to_embed)))
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = {
                pool.submit(embed_text, api_key, c["text"]): c
                for c in to_embed
            }
            for future in as_completed(futures):
                chunk = futures[future]
                try:
                    vec = future.result()
                    if vec is not None:
                        cached[_cache_key(chunk)] = vec
                except Exception as exc:
                    print("  ⚠ Embed failed for {}/{}: {}".format(
                        chunk["source"], chunk["section"], exc))

    # Build index with norms
    index = []
    for chunk in chunks:
        vec = cached.get(_cache_key(chunk))
        if vec is not None:
            chunk["embedding"] = vec
            chunk["norm"] = _vec_norm(vec)
            index.append(chunk)

    # Save updated cache
    _save_cache(cache_path, index)

    print("  ✓ RAG index: {} chunks ready".format(len(index)))
    return index


def _cache_key(chunk):
    return "{}::{}".format(chunk["source"], chunk["section"])


def _load_cache(path):
    """Load embedding cache from disk. Returns dict: cache_key → embedding."""
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {
            "{}::{}".format(e["source"], e["section"]): e["embedding"]
            for e in data
        }
    except Exception:
        return {}


def _save_cache(path, index):
    """Persist embeddings to disk."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    data = [
        {"source": c["source"], "section": c["section"], "embedding": c["embedding"]}
        for c in index
    ]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)


# ── Retrieval ─────────────────────────────────────────────────────────────────


def retrieve(api_key, query, index, top_k=None):
    """Retrieve top-K most relevant chunks for a query.

    Uses pre-computed norms for efficient cosine similarity.

    Returns:
        list[tuple[dict, float]]: (chunk, similarity_score), sorted by relevance.
    """
    top_k = top_k or config.RAG_TOP_K

    query_vec = embed_text(api_key, query)
    if query_vec is None:
        return []

    query_norm = _vec_norm(query_vec)
    scored = [
        (chunk, _cosine_similarity(query_vec, query_norm, chunk["embedding"], chunk["norm"]))
        for chunk in index
    ]
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:top_k]


def augment_priorities(api_key, priorities, index):
    """Augment each priority with relevant game rules via RAG (in parallel).

    Returns:
        list[dict]: Original priorities with added "relevant_rules" field.
    """
    def _augment_one(priority):
        query = priority.get("text", "")
        results = retrieve(api_key, query, index)
        augmented = dict(priority)
        augmented["relevant_rules"] = [
            {
                "rule": chunk["text"],
                "source": chunk["source"],
                "section": chunk["section"],
                "relevance": round(score, 3),
            }
            for chunk, score in results
        ]
        return augmented

    n = len(priorities)
    augmented = [None] * n

    with ThreadPoolExecutor(max_workers=n) as pool:
        futures = {pool.submit(_augment_one, p): i for i, p in enumerate(priorities)}
        for future in as_completed(futures):
            idx = futures[future]
            try:
                augmented[idx] = future.result()
            except Exception as exc:
                print("  ⚠ RAG augment failed for priority {}: {}".format(idx, exc))
                fallback = dict(priorities[idx])
                fallback["relevant_rules"] = []
                augmented[idx] = fallback

    return augmented
