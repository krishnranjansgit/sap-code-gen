# Capstone extensions: run instructions

Python 3.10+ (project target 3.13). From the repo root:

```sh
python3 -m unittest capstone.tests.test_capstone -v          # 19 offline tests
python3 -m capstone.baseline                                  # Phase 2: evidence/baseline_runs.md
python3 -m capstone.eval_harness --llm mock --runs 3          # harness self-test (NOT evidence)
python3 -m capstone.demo_run --llm mock                       # plumbing check (NOT evidence)
```

Real evidence (uses your key; never written to disk or logs):

```sh
export SAP_CODEGEN_LLM_PROVIDER="Google Gemini"   # or Anthropic / OpenAI / Azure OpenAI
export SAP_CODEGEN_LLM_MODEL="<your model>"
export SAP_CODEGEN_LLM_API_KEY="<your key>"
python3 -m pip install -r requirements.txt
python3 -m capstone.eval_harness --llm live --runs 3          # results/live/prompt_comparison.md|csv
python3 -m capstone.demo_run --llm live --embedder openai-compat   # evidence/demo_live.md, logs/live_trace.jsonl
python3 -m capstone.failure_case --llm live --runs 3 --embedder openai-compat   # T3 before/after
python3 -m capstone.telemetry logs/live_trace.jsonl           # latency / error table
python3 -m capstone.eval_harness --llm live --rescore         # re-score saved outputs, no API calls
```

| Phase | Module |
|---|---|
| 2 Baseline | `capstone/baseline.py` |
| 3 Prompt variants + comparison | `capstone/variants.py`, `capstone/eval_harness.py` |
| 4 Retrieval | `capstone/rag.py`, `capstone/kb/*.md` (optional Chroma: `requirements-capstone.txt`) |
| 5 Tools + guardrails | `capstone/tools.py` |
| 6 Planning + memory | `capstone/agent.py`, `capstone/memory.py` |
| 7 Adaptive behaviour | `capstone/feedback.py` |
| 8 Logging / latency | `capstone/telemetry.py` |
| 9 Safety + evaluation | `capstone/safety.py`, `capstone/testset.py` |

Notes: the `hash` embedder is lexical and offline; use `--embedder openai-compat` for semantic
embeddings. The Chroma backend was run live (`python3 -m capstone.chroma_eval --embedder openai-compat`, output in `evidence/retrieval_chroma_openai-compat.md`).
Variant C is B + developer role focus + an explicit safety protocol.
