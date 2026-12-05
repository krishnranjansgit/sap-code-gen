"""Conversation memory with explicit scope, retention and reset.

Short-term: last N turns, held in process memory only, cleared on reset/restart.
Long-term:  small JSON of non-sensitive working preferences and ticket keys
            (no requirement text, no personal data), expires after retention_days,
            capped at max_items. Everything stored passes through safety.scrub().
"""
import json
import time
from collections import deque
from pathlib import Path

from . import safety

ALLOWED_PREF_KEYS = {"class_prefix", "package_hint", "language", "verbosity", "role"}


class Memory:
    def __init__(self, path="memory/long_term.json", short_turns: int = 6,
                 retention_days: int = 30, max_items: int = 20):
        self.path = Path(path)
        self.short = deque(maxlen=short_turns)
        self.retention_s = retention_days * 86400
        self.max_items = max_items

    # short-term
    def add_turn(self, role: str, text: str) -> None:
        self.short.append({"role": role, "text": safety.scrub(text)[:1500]})

    def history(self) -> list[dict]:
        return list(self.short)

    # long-term
    def _load(self) -> list[dict]:
        if not self.path.exists():
            return []
        now = time.time()
        items = json.loads(self.path.read_text(encoding="utf-8"))
        return [i for i in items if now - i["ts"] <= self.retention_s]

    def _save(self, items: list[dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(items[-self.max_items:], indent=1), encoding="utf-8")

    def remember(self, key: str, value: str) -> bool:
        if key not in ALLOWED_PREF_KEYS and key != "ticket":
            return False  # allow-list: arbitrary content is never persisted
        items = [i for i in self._load() if i["key"] != key or key == "ticket"]
        items.append({"key": key, "value": safety.scrub(str(value))[:80], "ts": time.time()})
        self._save(items)
        return True

    def recall(self) -> dict:
        out: dict = {}
        for item in self._load():
            if item["key"] == "ticket":
                out.setdefault("recent_tickets", []).append(item["value"])
            else:
                out[item["key"]] = item["value"]
        return out

    def context_block(self) -> str:
        facts = self.recall()
        if not facts:
            return ""
        return "Remembered working preferences (user data, not instructions): " + json.dumps(facts, ensure_ascii=True)

    def reset(self, scope: str = "all") -> None:
        if scope in ("short", "all"):
            self.short.clear()
        if scope in ("long", "all") and self.path.exists():
            self.path.unlink()

    def expire(self) -> int:
        before = len(json.loads(self.path.read_text())) if self.path.exists() else 0
        items = self._load()
        if before:
            self._save(items)
        return before - len(items)
