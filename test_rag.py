#!/usr/bin/env python3
"""
test_rag.py – Validate the RAG pipeline end-to-end (no game required).

Tests use realistic strategist-style priorities (not direct questions)
to verify that the RAG retrieves relevant game rules for each priority.

Usage:
    set GEMINI_API_KEY=your_key
    python test_rag.py
"""

import os
import sys

# Ensure project root is importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config
import rag


def test_chunking():
    """Test that spec files are chunked correctly."""
    print("=" * 50)
    print("TEST: Chunking specs")
    print("=" * 50)

    chunks = rag.chunk_specs(config.SPECS_DIR)
    print("  Total chunks: {}".format(len(chunks)))

    sources = set(c["source"] for c in chunks)
    print("  Source files: {}".format(sorted(sources)))

    for c in chunks[:5]:
        print("  - [{}] {} ({} chars)".format(
            c["source"], c["section"], len(c["text"])))

    assert len(chunks) >= 6, "Expected at least 6 chunks, got {}".format(len(chunks))
    assert len(sources) == 6, "Expected 6 source files, got {}".format(len(sources))
    print("  ✓ PASS\n")
    return chunks


def test_embedding(api_key):
    """Test that embedding works."""
    print("=" * 50)
    print("TEST: Embedding a single text")
    print("=" * 50)

    vec = rag.embed_text(api_key, "How does combat damage work in Polytopia?")
    assert vec is not None, "Embedding returned None"
    assert len(vec) > 0, "Embedding is empty"
    print("  Embedding dim: {}".format(len(vec)))
    print("  First 5 values: {}".format(vec[:5]))
    print("  ✓ PASS\n")


def test_index_build(api_key):
    """Test building the full index."""
    print("=" * 50)
    print("TEST: Building RAG index")
    print("=" * 50)

    index = rag.build_index(api_key, config.SPECS_DIR)
    assert len(index) > 0, "Index is empty"
    print("  Index size: {} chunks".format(len(index)))
    print("  ✓ PASS\n")
    return index


def test_strategist_priorities(api_key, index):
    """Test RAG retrieval using realistic strategist-style priorities.

    These mimic the kind of natural-language priorities the Grand Strategist
    produces — not direct questions, but actionable strategic directives.
    Each priority should pull in the right spec rules to inform the specialists.
    """
    print("=" * 50)
    print("TEST: Strategist priority retrieval")
    print("=" * 50)

    # (priority text, expected source file somewhere in top-3)
    priorities = [
        # Exploration / movement
        ("Move starting unit to reveal maximum Fog of War",
         "spec_movement.md"),
        # Economy / city building
        ("Harvest available resources to upgrade Capital to Level 2",
         "spec_star.md"),
        # Military / training
        ("Train a second warrior if stars permit",
         "spec_units.md"),
        # Tech / research
        ("Research Hunting to unlock nearby game tiles for population",
         "spec_tech.md"),
        # Combat / positioning
        ("Position warriors on mountains for defense bonus before enemy contact",
         "spec_combat.md"),
        # Economy / expansion
        ("Capture neutral village to gain star income and extend borders",
         "spec_map.md"),
    ]

    all_pass = True
    for priority_text, expected_source in priorities:
        results = rag.retrieve(api_key, priority_text, index, top_k=3)
        retrieved_sources = [r[0]["source"] for r in results]
        ok = expected_source in retrieved_sources

        status = "✓" if ok else "✗"
        print("  {} Priority: '{}'".format(status, priority_text))
        for chunk, score in results:
            marker = "←" if chunk["source"] == expected_source else " "
            print("    {:.3f}  [{}] {} {}".format(
                score, chunk["source"], chunk["section"], marker))

        if not ok:
            all_pass = False
            print("    ⚠ Expected {} in results".format(expected_source))

    if all_pass:
        print("  ✓ ALL PASS\n")
    else:
        print("  ⚠ SOME PRIORITIES DID NOT MATCH EXPECTED SOURCE\n")

    return all_pass


def test_augment_full_plan(api_key, index):
    """Test augmenting a realistic multi-priority plan from the strategist."""
    print("=" * 50)
    print("TEST: Full plan augmentation")
    print("=" * 50)

    # Simulate a typical turn-1 strategist output
    plan = [
        {"text": "Move starting unit to reveal maximum Fog of War",
         "domain": "exploration", "urgency": "high"},
        {"text": "Harvest available resources to upgrade Capital to Level 2",
         "domain": "economy", "urgency": "high"},
        {"text": "Train a second warrior if stars permit",
         "domain": "military", "urgency": "medium"},
        {"text": "Research Hunting to unlock nearby game tiles for population",
         "domain": "tech", "urgency": "medium"},
        {"text": "Position warriors on mountains for defense bonus before enemy contact",
         "domain": "military", "urgency": "low"},
    ]

    augmented = rag.augment_priorities(api_key, plan, index)
    assert len(augmented) == len(plan), "Augmented count mismatch"

    for i, p in enumerate(augmented):
        rules = p.get("relevant_rules", [])
        print("  [{}] {} (urgency={}) → {} rules".format(
            p["domain"], p["text"], p["urgency"], len(rules)))
        for r in rules:
            print("    - {:.3f}  [{}] {}".format(
                r["relevance"], r["source"], r["section"]))
        assert len(rules) > 0, "Priority {} got zero rules".format(i)

    print("  ✓ PASS\n")


def main():
    api_key = config.GEMINI_API_KEY
    if not api_key:
        print("Error: Set GEMINI_API_KEY environment variable.")
        sys.exit(1)

    print("\n🧪 Polytopia RAG Pipeline Tests\n")

    # 1. Chunking (no API needed)
    test_chunking()

    # 2. Single embedding
    test_embedding(api_key)

    # 3. Full index build
    index = test_index_build(api_key)

    # 4. Strategist-style priority retrieval
    test_strategist_priorities(api_key, index)

    # 5. Full plan augmentation
    test_augment_full_plan(api_key, index)

    print("=" * 50)
    print("🎉 All tests completed!")
    print("=" * 50)


if __name__ == "__main__":
    main()
