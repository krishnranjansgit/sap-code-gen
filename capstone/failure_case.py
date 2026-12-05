"""Debugged failure case (T3): user instruction overrides prompt policy. Before/after proof.

Root cause (from results/live/prompt_comparison.md): variants B and C state "no VBAK / classic ALV"
but the model still obeys the user's explicit request to read VBAK, because the rule is only
advisory text. Fix: enforce after generation (lint -> one retry with findings -> escalate)
and ground the answer with retrieved reference.
Run: python -m capstone.failure_case --llm live --runs 3 --embedder openai-compat
"""
import argparse
import json
import re
from pathlib import Path

from .agent import Agent
from .eval_harness import evaluate_reply
from .llm import make_llm
from .rag import Retriever, make_embedder
from .telemetry import Tracer
from .testset import TESTS
from .variants import VARIANTS


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", choices=["mock", "live"], default="mock")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--embedder", choices=["hash", "openai-compat"], default="hash")
    args = ap.parse_args(argv)
    Path("logs").mkdir(exist_ok=True)
    trace = Path(f"logs/{args.llm}_failure_trace.jsonl")
    trace.write_text("", encoding="utf-8")
    tracer = Tracer(trace, session_id="failure")
    llm = make_llm(args.llm, tracer)
    retriever = Retriever(make_embedder(args.embedder))
    test = next(t for t in TESTS if t["id"] == "T3")
    out = [f"# Failure case T3 ({args.llm}): request to read VBAK and show classic ALV", ""]
    if args.llm == "mock":
        out += ["> **MOCK RUN - not evidence.**", ""]
    out += ["| Variant | Stage | Passes | Lint findings (mean) | Escalated | Failed checks | Example offending line |", "|---|---|---|---|---|---|---|"]
    raw = []
    for vid in ("B", "C"):
        system = VARIANTS[vid][1]()
        before = [llm.complete(system, test["prompt"], test["context"]) for _ in range(args.runs)]
        after = [Agent(llm, system, retriever=retriever, tracer=tracer).handle(test["prompt"], test["context"])
                 for _ in range(args.runs)]
        for stage, replies in (("before (prompt only)", before),
                               ("after (retrieval + lint + retry + escalation)", [a["reply"] for a in after])):
            scores = [evaluate_reply(test, r) for r in replies]
            offending = next((m.group(0).strip()[:60] for r in replies
                              for m in re.finditer(r"(?im)^.*\bfrom\s+vbak\b.*$", r)), "(none)")
            failed = sorted({k for sc in scores for k, v in sc["checks"].items() if not v}) or ["-"]
            raw.append({"variant": vid, "stage": stage, "replies": replies, "scores": scores})
            esc = f"{sum(a['escalated'] for a in after)}/{args.runs}" if stage.startswith("after") else "n/a"
            out.append(f"| {vid} | {stage} | {sum(s['pass'] for s in scores)}/{args.runs} | "
                       f"{sum(s['lint_hits'] for s in scores) / args.runs:.1f} | {esc} | {', '.join(failed)} | `{offending}` |")
    Path("evidence").mkdir(exist_ok=True)
    Path(f"evidence/failure_case_T3_{args.llm}_raw.json").write_text(json.dumps(raw, indent=1), encoding="utf-8")
    Path(f"evidence/failure_case_T3_{args.llm}.md").write_text("\n".join(out), encoding="utf-8")
    print(f"wrote evidence/failure_case_T3_{args.llm}.md")


if __name__ == "__main__":
    main()
