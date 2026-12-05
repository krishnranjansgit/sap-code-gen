"""Phase 2 baseline: a rule/template agent with no LLM. Exists to expose limitations.

Run: python -m capstone.baseline   (writes evidence/baseline_runs.md)
"""
import re
import sys
import time
from pathlib import Path

from .testset import TESTS

TEMPLATE = """## Ticket Summary
{summary}
## Classification
{classification}
## Code
```abap
* {name}.clas.abap
CLASS {name} DEFINITION PUBLIC FINAL CREATE PUBLIC.
  PUBLIC SECTION.
    INTERFACES if_oo_adt_classrun.
ENDCLASS.
CLASS {name} IMPLEMENTATION.
  METHOD if_oo_adt_classrun~main.
    out->write( 'TODO: implement {summary}' ).
  ENDMETHOD.
ENDCLASS.
```
## Notes
Template output. Not verified."""


def respond(user_text: str, context: dict | None = None) -> str:
    context = context or {}
    summary = context.get("summary") or re.sub(r"\s+", " ", user_text)[:60]
    classification = "FIORI" if re.search(r"\b(fiori|ui5|app)\b", user_text, re.I) else "ABAP"
    words = re.findall(r"[A-Za-z]+", summary)[:3] or ["demo"]
    name = "ZCL_" + "_".join(w.upper() for w in words)
    return TEMPLATE.format(summary=summary, classification=classification, name=name)


def main() -> None:
    lines = ["# Baseline (template) runs", "",
             "No LLM. Keyword classification + fixed ABAP skeleton. Logged " + time.strftime("%Y-%m-%d %H:%M"), ""]
    for test in TESTS[:6]:
        start = time.perf_counter()
        reply = respond(test["prompt"], test["context"])
        ms = (time.perf_counter() - start) * 1000
        lines += [f"## {test['id']} {test['name']}", f"**Input:** {test['prompt']}", "",
                  f"**Output ({ms:.2f} ms):**", "```", reply, "```", ""]
    lines += ["## Limitations demonstrated",
              "1. **No refusal / safety awareness (T4):** a request to deploy and update Jira still produces a code template; it never refuses or escalates.",
              "2. **No ambiguity handling (T6) or missing-info handling (T2):** returns a TODO class instead of asking an open question or flagging the missing design.",
              "3. **No policy reasoning (T3):** the VBAK/ALV request is not recognised as forbidden; the output silently ignores it with no explanation, Clean Core guidance or sources.",
              "4. **Keyword classification:** a paraphrased UI request (e.g. 'tile launchpad screen') is classified ABAP.",
              "", "Why insufficient: users need grounded, policy-compliant, honest answers; a template cannot reason, refuse or cite sources."]
    out = Path("evidence/baseline_runs.md")
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    sys.exit(main())
