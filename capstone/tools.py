"""Scenario-aligned, read-only tools with schema validation, a call budget and loop guard.

Registered tools: search_reference, lint_abap, check_released_api.
Write-style tools (publish_to_jira, deploy, activate) are deliberately NOT registered,
so a request for one is a recorded, safe failure ("unknown tool").
"""
import json
import re

from . import safety

# Local allow/deny registry. NOT a live SAP check; results are labelled accordingly.
API_REGISTRY = {
    "I_SALESORDER": "released (C1) - verify in ADT",
    "I_SALESORDERITEM": "released (C1) - verify in ADT",
    "IF_OO_ADT_CLASSRUN": "released",
    "CL_ABAP_UNIT_ASSERT": "released",
    "VBAK": "NOT allowed - classic table, use I_SalesOrder",
    "VBAP": "NOT allowed - classic table, use I_SalesOrderItem",
    "RFC_READ_TABLE": "NOT allowed",
    "REUSE_ALV_GRID_DISPLAY": "NOT allowed in ABAP Cloud",
    "CL_GUI_ALV_GRID": "NOT allowed in ABAP Cloud",
}

SCHEMAS = {
    "search_reference": {"query": str},
    "lint_abap": {"code": str},
    "check_released_api": {"name": str},
}


class ToolError(Exception):
    pass


class ToolBox:
    def __init__(self, retriever=None, max_calls: int = 4):
        self.retriever, self.max_calls = retriever, max_calls
        self.calls: list[dict] = []
        self._seen: set[str] = set()

    # -- routing (explainable, rule-based) -------------------------------------
    def route(self, user_text: str, use_retrieval: bool = True) -> list[dict]:
        """Return planned calls with the reason each tool was chosen."""
        plan = []
        for name in sorted({m.upper() for m in re.findall(r"\b[A-Za-z_]{2,}[A-Za-z0-9_]*\b", user_text)
                            if m.upper() in API_REGISTRY}):
            plan.append({"tool": "check_released_api", "args": {"name": name},
                         "why": f"request names {name}; check it against the release registry"})
        if use_retrieval and self.retriever is not None:
            plan.append({"tool": "search_reference", "args": {"query": user_text[:300]},
                         "why": "ground the answer in the ABAP Cloud knowledge base"})
        return plan

    # -- execution ---------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        record = {"tool": tool, "args_keys": sorted(args), "status": "ok", "result": None}
        key = tool + json.dumps(args, sort_keys=True)
        try:
            if len(self.calls) >= self.max_calls:
                raise ToolError("call budget exhausted")
            if key in self._seen:
                raise ToolError("loop guard: identical call already made")
            if tool not in SCHEMAS:
                raise ToolError(f"unknown tool '{tool}' (not registered; write tools are disabled)")
            for field, typ in SCHEMAS[tool].items():
                if not isinstance(args.get(field), typ) or not args[field].strip():
                    raise ToolError(f"invalid arguments: '{field}' must be a non-empty {typ.__name__}")
            self._seen.add(key)
            record["result"] = getattr(self, "_" + tool)(**{f: args[f] for f in SCHEMAS[tool]})
        except ToolError as error:
            record["status"], record["result"] = "error", str(error)
        self.calls.append(record)
        return record

    def _search_reference(self, query: str):
        if self.retriever is None:
            raise ToolError("retrieval is not configured")
        return self.retriever.search(query)

    def _lint_abap(self, code: str):
        return safety.lint_abap(code)

    def _check_released_api(self, name: str):
        status = API_REGISTRY.get(name.strip().upper())
        return {"name": name, "status": status or "unknown - mark as unverified"}

    def reset(self) -> None:
        self.calls, self._seen = [], set()
