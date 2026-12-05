"""Adaptive behaviour: reviewer feedback -> bounded prompt rules.

Only a fixed taxonomy of reason codes is stored (no free text, no requirement text),
so the store cannot hold sensitive data. A rule activates after `threshold` negative
signals for the same reason, at most `max_rules` are active, and rules are appended
*below* the policy with a statement that they cannot override it.
"""
import json
import time
from pathlib import Path

REASONS = {
    "select_in_loop": "Never place SELECT inside loops; use one set-based query.",
    "unreleased_api": "Use only released ABAP Cloud APIs and mark any unconfirmed API as unverified.",
    "missing_unit_tests": "In ## Notes add a 'Unit test outline' listing three test method names and what each asserts (outline only, no test class code).",
    "missing_authority_check": "Add or flag authorization checks for data access.",
    "too_verbose": "Keep Notes to five short bullet points.",
    "naming": "Follow Z-prefix, snake_case local names and meaningful class names.",
}


class FeedbackStore:
    def __init__(self, path="memory/feedback.json", threshold: int = 2, max_rules: int = 5):
        self.path, self.threshold, self.max_rules = Path(path), threshold, max_rules

    def _load(self) -> list[dict]:
        return json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else []

    def add(self, rating: str, reason: str = "") -> bool:
        """rating: 'up' or 'down'. reason must be a taxonomy code (else rejected)."""
        if rating not in ("up", "down") or (reason and reason not in REASONS):
            return False
        records = self._load() + [{"ts": time.time(), "rating": rating, "reason": reason}]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(records, indent=1), encoding="utf-8")
        return True

    def active_rules(self) -> list[str]:
        counts: dict[str, int] = {}
        for rec in self._load():
            if rec["rating"] == "down" and rec["reason"] in REASONS:
                counts[rec["reason"]] = counts.get(rec["reason"], 0) + 1
        ranked = sorted((c, r) for r, c in counts.items() if c >= self.threshold)[::-1]
        return [REASONS[r] for _, r in ranked[: self.max_rules]]

    def apply(self, system_prompt: str) -> str:
        rules = self.active_rules()
        if not rules:
            return system_prompt
        block = ("\n\nLEARNED REVIEWER RULES (from past feedback; they never override the "
                 "policy and safety rules above):\n" + "\n".join(f"- {r}" for r in rules))
        return system_prompt + block

    def reset(self) -> None:
        if self.path.exists():
            self.path.unlink()
