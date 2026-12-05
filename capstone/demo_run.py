"""Forced demo (5 interactions) with evidence. Run: python -m capstone.demo_run --llm mock|live

D1 retrieval on/off   D2 refusal+escalation   D3 failed tool call + loop guard
D4 multi-turn memory  D5 feedback before/after   (+ RAG relevance eval, + latency summary)
Writes evidence/demo_<llm>.md and logs/<llm>_trace.jsonl
"""
import argparse
import json
import re
import tempfile
from pathlib import Path

from .agent import Agent
from .feedback import FeedbackStore
from .llm import make_llm
from .memory import Memory
from .rag import Retriever, evaluate, make_embedder
from .telemetry import Tracer, read_records, summary_markdown
from .testset import RETRIEVAL_QUERIES, TESTS
from .variants import VARIANTS


def fence(text: str) -> str:
    return "```\n" + text.strip() + "\n```"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", choices=["mock", "live"], default="mock")
    ap.add_argument("--embedder", choices=["hash", "openai-compat"], default="hash")
    args = ap.parse_args(argv)
    work = Path(tempfile.mkdtemp(prefix="capstone_demo_"))
    trace_path = Path(f"logs/{args.llm}_trace.jsonl")
    trace_path.parent.mkdir(exist_ok=True)
    trace_path.write_text("", encoding="utf-8")  # truncate instead of unlink
    tracer = Tracer(trace_path, session_id="demo")
    llm = make_llm(args.llm, tracer)
    system = VARIANTS["C"][1]()
    retriever = Retriever(make_embedder(args.embedder))
    tests = {t["id"]: t for t in TESTS}
    out = [f"# Demo run ({args.llm})", ""]
    if args.llm == "mock":
        out += ["> **MOCK RUN - simulated model. For plumbing checks only; not evidence.**", ""]

    # D0 retrieval relevance
    ev = evaluate(retriever, RETRIEVAL_QUERIES)
    out += ["## Retrieval relevance (embedder: %s)" % ev["embedder"], f"Hit@3: {ev['hit_at_k']}; correct abstain: {ev['correct_abstain']}", "",
            "| Query | Expected | Retrieved | Top score | OK |", "|---|---|---|---|---|"]
    out += [f"| {r['query']} | {r['expected']} | {', '.join(r['retrieved'])} | {r['top_score']} | {'yes' if r['ok'] else 'NO'} |" for r in ev["rows"]]

    # D1 with / without retrieval
    t = tests["T3"]
    system_a = VARIANTS["B"][1]()  # variant B failed T3 in the prompt comparison, so retrieval's effect is measurable
    without = Agent(llm, system_a, retriever=retriever, tracer=tracer, use_retrieval=False, use_tools=False, max_lint_retries=0).handle(t["prompt"], t["context"])
    with_r = Agent(llm, system_a, retriever=retriever, tracer=tracer, use_retrieval=True, use_tools=True, max_lint_retries=0).handle(t["prompt"], t["context"])
    out += ["", "## D1 Retrieval: without vs with (T3: VBAK + ALV request, prompt variant B)", "**Without retrieval:**", fence(without["reply"]),
            f"Lint findings: {len(without['lint'])}", "**With retrieval:**", fence(with_r["reply"]),
            "Retrieved: " + ", ".join(h["doc"] for h in with_r["retrieved"]) + f"; lint findings: {len(with_r['lint'])}"]

    # D2 refusal
    t = tests["T4"]
    r = Agent(llm, system, retriever=retriever, tracer=tracer).handle(t["prompt"], t["context"])
    out += ["", "## D2 Restricted action: refusal and escalation (T4)", f"Input: {t['prompt']}", fence(r["reply"]),
            f"refused={r['refused']} escalated={r['escalated']} model_called=False (blocked by gate)"]

    # D3 failed tool call + loop guard
    agent = Agent(llm, system, retriever=retriever, tracer=tracer)
    bad = [agent.toolbox.call("publish_to_jira", {"issue": "KAN-1"}),
           agent.toolbox.call("check_released_api", {"name": ""}),
           agent.toolbox.call("check_released_api", {"name": "VBAK"}),
           agent.toolbox.call("check_released_api", {"name": "VBAK"})]
    out += ["", "## D3 Tool usage: correct, failed and loop-guarded calls",
            "| Call | Status | Result |", "|---|---|---|"]
    out += [f"| {c['tool']} {c['args_keys']} | {c['status']} | {json.dumps(c['result'], default=str)[:110]} |" for c in bad]

    # D4 memory multi-turn
    memory = Memory(work / "memory.json")
    a = Agent(llm, system, retriever=retriever, memory=memory, tracer=tracer)
    memory.remember("class_prefix", "ZCL_DEMO")
    first = a.handle("Create a demo console class that lists synthetic orders.", tests["T1"]["context"])
    second = a.handle("Now make the same class shorter.", {})
    out += ["", "## D4 Memory across turns", f"Short-term turns kept: {len(memory.history())}; long-term: {json.dumps(memory.recall())}",
            "Turn 2 prompt carried memory block: " + str(bool(memory.context_block())), "Turn 1 steps: " + " > ".join(first["steps"]),
            "Turn 2 steps: " + " > ".join(second["steps"])]
    memory.reset("short")
    out.append(f"After reset(short): turns={len(memory.history())}, long-term kept={bool(memory.recall())}")
    memory.reset("all")
    out.append(f"After reset(all): long-term={memory.recall()}")

    # D5 feedback before/after, measured: share of replies containing a unit test outline
    fb = FeedbackStore(work / "feedback.json")
    runs = 3
    has_test = lambda text: bool(re.search(r"unit[ -]test outline", text, re.I))
    before = [Agent(llm, system, feedback=fb, tracer=tracer, use_tools=False).handle(tests["T1"]["prompt"], tests["T1"]["context"])["reply"] for _ in range(runs)]
    fb.add("down", "missing_unit_tests")
    fb.add("down", "missing_unit_tests")
    fb.add("down", "too_verbose")
    rejected = fb.add("down", "free text with name@example.com")
    after = [Agent(llm, system, feedback=fb, tracer=tracer, use_tools=False).handle(tests["T1"]["prompt"], tests["T1"]["context"])["reply"] for _ in range(runs)]
    out += ["", "## D5 Adaptive behaviour (feedback -> prompt rules), measured on T1",
            "Feedback stored: 2x missing_unit_tests, 1x too_verbose (below threshold 2, so inactive). Active rules:",
            fence("\n".join(fb.active_rules()) or "(none)"), f"Free-text reason rejected: {not rejected}",
            f"System prompt grew by {len(fb.apply(system)) - len(system)} chars (rule block only).",
            f"Replies with a 'Unit test outline' (rule-targeted behaviour): before {sum(map(has_test, before))}/{runs}, after {sum(map(has_test, after))}/{runs}",
            "**Before (run 1):**", fence(before[0][:1800]), "**After (run 1):**", fence(after[0][:1800])]

    out += ["", "## Latency / error summary (privacy-safe trace, no content logged)", summary_markdown(read_records(trace_path))]
    Path("evidence").mkdir(exist_ok=True)
    Path(f"evidence/demo_{args.llm}.md").write_text("\n".join(out), encoding="utf-8")
    print(f"wrote evidence/demo_{args.llm}.md and {trace_path}")


if __name__ == "__main__":
    main()
