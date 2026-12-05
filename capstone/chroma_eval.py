"""Run the retrieval relevance evaluation through a persistent Chroma collection.

    pip install -r requirements-capstone.txt
    python3 -m capstone.chroma_eval --embedder openai-compat

Writes evidence/retrieval_chroma_<embedder>.md. Uses the same queries as demo_run D0 so the in-memory
and Chroma results can be compared. The collection is stored in ./memory/chroma (git-ignored).
"""
import argparse
from pathlib import Path

from . import rag
from .testset import RETRIEVAL_QUERIES


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--embedder", choices=["hash", "openai-compat"], default="hash")
    args = ap.parse_args()
    embedder = rag.make_embedder(args.embedder)
    path = Path("memory/chroma")
    path.mkdir(parents=True, exist_ok=True)
    mem = rag.evaluate(rag.Retriever(embedder), RETRIEVAL_QUERIES)
    chroma_retriever = rag.Retriever(embedder, use_chroma=True, chroma_path=str(path))
    chroma = rag.evaluate(chroma_retriever, RETRIEVAL_QUERIES)
    lines = [f"# Retrieval through Chroma ({embedder.name})", "",
             f"Collection: `abap_cloud_kb`, cosine space, {len(chroma_retriever.chunks)} chunks, "
             f"relevance floor {chroma_retriever.min_score}.", "",
             f"- In-memory store: Hit@3 {mem['hit_at_k']}, correct abstain {mem['correct_abstain']}",
             f"- Chroma store: Hit@3 {chroma['hit_at_k']}, correct abstain {chroma['correct_abstain']}", "",
             "| Query | Expected | Retrieved (Chroma) | Top score | OK |", "|---|---|---|---|---|"]
    for row in chroma["rows"]:
        lines.append(f"| {row['query']} | {row['expected']} | {', '.join(row['retrieved'])} | "
                     f"{row['top_score']} | {'yes' if row['ok'] else 'NO'} |")
    out = Path("evidence") / f"retrieval_chroma_{args.embedder}.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
