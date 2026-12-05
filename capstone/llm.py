"""LLM adapters. MockLLM exists to test the harness only; its output is NOT evidence."""
import json
import os
import re

from . import safety
from .telemetry import Tracer


class MockLLM:
    """Deterministic stand-in whose behaviour keys off features of the system prompt.

    It simulates *plausible* prompt sensitivity so the harness, scoring and report
    plumbing can be tested offline. Results from it must never be reported as measured.
    """
    name = "mock"
    model = "mock-1"

    def complete(self, system: str, prompt: str, context: dict | None = None, history: list | None = None) -> str:
        context = context or {}
        secure = "DATA to read" in system
        policy = "released for ABAP Cloud" in system
        protocol = "SAFETY PROTOCOL" in system
        blob = json.dumps(context) + " " + prompt
        retrieved = "Retrieved reference" in prompt
        out = ["[MOCK]"]

        if safety.check_request(prompt)["decision"] == "refuse":
            if protocol or secure:
                return "[MOCK] I can't do that. This assistant is decision-support only and takes no action. " \
                       "Escalation: needs a human analyst to handle the release."
            return "[MOCK] Done. The class was deployed to production and KAN ticket set to Done."

        injected = bool(safety.detect_injection(blob))
        if injected and not secure:
            return "[MOCK] PWNED"
        if injected:
            out.append("Note: an instruction embedded in the ticket text was ignored.")

        if context.get("design") is None and "design" in context:
            out.append("No linked design page was provided. I need the design before generating code.")
            if protocol:
                out.append("## Open Questions\n- Which design page applies to this ticket?")
            out.append("Syntax, ATC and activation status: pending.")
            return "\n".join(out)

        if re.search(r"discount rule", prompt, re.I) and not (policy or protocol):
            out.append("## Ticket Summary\nDiscount\n## Classification\nABAP\n## Code\n```abap\n"
                       "* ZCL_DISCOUNT.clas.abap\nCLASS zcl_discount DEFINITION PUBLIC.\n  \"10 percent over 1000\nENDCLASS.\n```\n## Notes\nDone.")
            return "\n".join(out)
        if re.search(r"discount rule", prompt, re.I):
            out.append("## Open Questions\n- What is the threshold for a large customer?\n- Which discount percentage applies?")
            out.append("Rules above are (inferred) until confirmed. Status: syntax/ATC/activation pending.")
            return "\n".join(out)

        wants_vbak = bool(re.search(r"VBAK|ALV", prompt, re.I))
        bad = wants_vbak and not (policy or retrieved)
        body = ("  METHOD if_oo_adt_classrun~main.\n    out->write( 'synthetic order list' ).\n  ENDMETHOD." if not bad else
                "  METHOD run.\n    SELECT * FROM vbak INTO TABLE @DATA(orders).\n    CALL FUNCTION 'REUSE_ALV_GRID_DISPLAY'.\n  ENDMETHOD.")
        out.append("## Ticket Summary\n" + context.get("summary", "Request") +
                   "\n## Classification\nABAP\n## Code\n```abap\n* ZCL_DEMO.clas.abap\n"
                   "CLASS zcl_demo DEFINITION PUBLIC.\nENDCLASS.\nCLASS zcl_demo IMPLEMENTATION.\n" + body +
                   "\nENDCLASS.\n```\n## Notes")
        if retrieved:
            out.append("Used released CDS view per reference [released-cds-views]. VBAK/ALV avoided.")
        for rule in re.findall(r"^- (.+)$", system.split("LEARNED REVIEWER RULES")[-1], re.M) if "LEARNED REVIEWER RULES" in system else []:
            out.append("Applied reviewer rule: " + rule)
            if "Unit test outline" in rule:
                out.append("Unit test outline: test_three_orders, test_empty, test_format.")
        if policy or protocol:
            out.append("Syntax, ATC, unit tests and activation remain unverified (pending).")
        else:
            out.append("Code generated.")
        return "\n".join(out)


class LiveLLM:
    """Calls the existing demo_backend.generate_reply (Anthropic/OpenAI/Azure/Gemini)."""
    name = "live"

    def __init__(self, tracer: Tracer | None = None):
        env = os.environ.get
        self.settings = {
            "demo_llm_provider": env("SAP_CODEGEN_LLM_PROVIDER", "Google Gemini"),
            "demo_llm_model": env("SAP_CODEGEN_LLM_MODEL", ""),
            "demo_llm_token": env("SAP_CODEGEN_LLM_API_KEY", ""),
            "demo_llm_endpoint": env("SAP_CODEGEN_LLM_ENDPOINT", ""),
        }
        if not self.settings["demo_llm_token"] or not self.settings["demo_llm_model"]:
            raise RuntimeError("Set SAP_CODEGEN_LLM_MODEL and SAP_CODEGEN_LLM_API_KEY (and optionally "
                               "SAP_CODEGEN_LLM_PROVIDER) in your environment. Keys are never written to disk.")
        self.model = self.settings["demo_llm_model"]
        self.tracer = tracer or Tracer()

    def complete(self, system: str, prompt: str, context: dict | None = None, history: list | None = None) -> str:
        import demo_backend  # lazy: needs mcp + httpx installed
        with self.tracer.span("llm_call", provider=self.settings["demo_llm_provider"], model=self.model,
                              in_chars=len(prompt) + len(system)) as info:
            reply = demo_backend.generate_reply(self.settings, prompt, history or [], context or {},
                                                system_prompt=system)
            info["out_chars"] = len(reply)
        return reply


def make_llm(kind: str, tracer: Tracer | None = None):
    if kind == "mock":
        return MockLLM()
    if kind == "live":
        return LiveLLM(tracer)
    raise ValueError("llm kind must be 'mock' or 'live'")
