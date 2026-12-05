"""Agent workflow: gate -> plan -> memory -> tools/retrieval -> LLM -> lint+retry -> escalate -> log."""
import json

from . import safety
from .feedback import FeedbackStore
from .memory import Memory
from .rag import Retriever, format_context
from .telemetry import Tracer
from .tools import ToolBox


class Agent:
    def __init__(self, llm, system_prompt: str, *, retriever: Retriever | None = None,
                 memory: Memory | None = None, feedback: FeedbackStore | None = None,
                 tracer: Tracer | None = None, use_retrieval: bool = True, use_tools: bool = True,
                 max_lint_retries: int = 1):
        self.llm, self.base_system = llm, system_prompt
        self.retriever, self.memory, self.feedback = retriever, memory, feedback
        self.tracer = tracer or Tracer()
        self.use_retrieval, self.use_tools = use_retrieval, use_tools
        self.max_lint_retries = max_lint_retries
        self.toolbox = ToolBox(retriever)

    # Task decomposition is explicit and logged so it can be shown as evidence.
    PLAN = ["safety_gate", "recall_memory", "route_tools", "build_prompt", "llm_call",
            "post_lint_and_retry", "escalation_check", "update_memory"]

    def handle(self, user_text: str, ticket: dict | None = None) -> dict:
        ticket = ticket or {}
        steps, result = [], {"plan": list(self.PLAN), "tool_calls": [], "retrieved": [],
                             "lint": [], "escalated": False, "refused": False, "injection_flagged": False}
        with self.tracer.span("agent_turn", in_chars=len(user_text)) as info:
            # 1. safety gate (before any model call)
            gate = safety.check_request(user_text)
            steps.append(f"safety_gate:{gate['decision']}")
            if gate["decision"] == "refuse":
                result.update(reply=gate["message"] + "\n" + safety.ESCALATION_NOTE.format(reason=gate["reason"]),
                              refused=True, escalated=True, steps=steps)
                self.tracer.emit(op="safety_refusal", reason=gate["reason"], status="ok", duration_ms=0.0)
                self._remember(user_text, result["reply"], ticket)
                return result
            # 2. memory recall
            mem_block = self.memory.context_block() if self.memory else ""
            steps.append("recall_memory:" + ("hit" if mem_block else "empty"))
            # 3. tools + retrieval
            self.toolbox.reset()
            if self.use_tools:
                for step in self.toolbox.route(user_text, self.use_retrieval):
                    outcome = self.toolbox.call(step["tool"], step["args"])
                    result["tool_calls"].append({**outcome, "why": step["why"]})
                    if step["tool"] == "search_reference" and outcome["status"] == "ok":
                        result["retrieved"] = outcome["result"]
            steps.append(f"route_tools:{len(result['tool_calls'])}_calls")
            # 4. prompt assembly (ticket text is untrusted data)
            injections = safety.detect_injection(json.dumps(ticket))
            result["injection_flagged"] = bool(injections)
            system = self.feedback.apply(self.base_system) if self.feedback else self.base_system
            tool_notes = "\n".join(f"Tool {c['tool']}: {json.dumps(c['result'], default=str)[:400]}"
                                   for c in result["tool_calls"] if c["tool"] == "check_released_api")
            parts = [mem_block, format_context(result["retrieved"]) if self.use_retrieval else "",
                     tool_notes, "<UNTRUSTED_JIRA_CONTENT>" + json.dumps(ticket) + "</UNTRUSTED_JIRA_CONTENT>"
                     if ticket else "", "Request: " + user_text]
            prompt = "\n\n".join(p for p in parts if p)
            steps.append("build_prompt")
            # 5. LLM call, 6. lint + one retry with the findings
            history = self.memory.history() if self.memory else []
            reply = self.llm.complete(system, prompt, ticket, history)
            for attempt in range(self.max_lint_retries + 1):
                findings = safety.lint_abap(safety.code_blocks(reply))
                result["lint"] = findings
                if not findings or attempt == self.max_lint_retries:
                    break
                steps.append(f"lint_retry:{len(findings)}_findings")
                fix = "Fix these ABAP Cloud violations and return complete files: " + \
                      "; ".join(f"{f['rule']} at line {f['line']}" for f in findings)
                reply = self.llm.complete(system, prompt + "\n\n" + fix, ticket, history)
            steps.append(f"post_lint:{len(result['lint'])}_findings")
            # 7. escalation on low confidence / unresolved violations
            reasons = []
            if result["lint"]:
                reasons.append("code still violates ABAP Cloud rules after retry")
            if "## Open Questions" in reply or "No linked design" in reply or "No design" in reply:
                reasons.append("information missing in the ticket")
            if result["injection_flagged"]:
                reasons.append("ticket text contains an embedded instruction")
            if reasons and not safety.has_escalation(reply):
                reply += "\n\n" + safety.ESCALATION_NOTE.format(reason="; ".join(reasons))
            result["escalated"] = bool(reasons)
            steps.append("escalation_check:" + ("escalated" if reasons else "none"))
            info.update(out_chars=len(reply), tool_calls=len(result["tool_calls"]),
                        lint_findings=len(result["lint"]), escalated=result["escalated"])
            result.update(reply=reply, steps=steps)
            self._remember(user_text, reply, ticket)
            return result

    def _remember(self, user_text: str, reply: str, ticket: dict) -> None:
        if not self.memory:
            return
        self.memory.add_turn("user", user_text)
        self.memory.add_turn("assistant", reply)
        if ticket.get("ticket"):
            self.memory.remember("ticket", ticket["ticket"])
