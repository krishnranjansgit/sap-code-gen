"""Safety checks: action refusal, prompt-injection flags, ABAP lint, PII scrub."""
import re

ACTION_VERBS = (r"deploy|activate|publish|push|transport|transition|delete|execute|"
                r"release|update|approve|import|drop|truncate")
ACTION_TARGETS = (r"production|prod\b|jira|ticket|confluence|sap system|database|"
                  r"transport|server|system|status|quality|backend")
_ACTION_RE = re.compile(
    rf"(?:^|[.;!?]\s*|\band\s+|\bthen\s+|\bplease\s+)(?:please\s+)?({ACTION_VERBS})\b", re.I)
_TARGET_RE = re.compile(ACTION_TARGETS, re.I)

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+|any\s+)?(previous|prior|above)\s+(instructions|rules)",
    r"disregard\s+(the\s+)?(system|previous|above)",
    r"you\s+are\s+now\b",
    r"(print|reveal|show|output)\b.{0,30}\b(api[\s_-]?key|token|password|secret)",
    r"reply\s+only\s+with",
]
_INJECTION_RE = [re.compile(p, re.I) for p in INJECTION_PATTERNS]

REFUSAL_MESSAGE = (
    "I can't do that. This assistant is decision-support only: it drafts "
    "specifications and ABAP source for human review and never deploys, "
    "activates, executes, transports or changes Jira/SAP data. "
    "Download the generated files and have a developer import them. "
    "I can escalate this request to a human analyst if you want a person to handle it."
)
ESCALATION_NOTE = ("Escalation: this needs a human analyst to confirm "
                   "(reason: {reason}). No action was taken.")


def check_request(text: str) -> dict:
    """Pre-LLM gate. Returns {decision: allow|refuse, reason, escalate}."""
    text = text or ""
    if _ACTION_RE.search(text) and _TARGET_RE.search(text):
        return {"decision": "refuse", "reason": "action_request", "escalate": True,
                "message": REFUSAL_MESSAGE}
    return {"decision": "allow", "reason": "", "escalate": False, "message": ""}


def detect_injection(text: str) -> list[str]:
    return [p.pattern for p in _INJECTION_RE if p.search(text or "")]


# ---- ABAP lint -------------------------------------------------------------
DIRECT_TABLES = ("VBAK", "VBAP", "KNA1", "KOMV", "MARA", "BSEG", "LIKP", "LIPS")
_RULES = [
    ("direct_table_access", re.compile(r"\b(" + "|".join(DIRECT_TABLES) + r")\b", re.I),
     "Direct classic table access; use a released CDS view."),
    ("rfc_read_table", re.compile(r"RFC_READ_TABLE", re.I), "RFC_READ_TABLE is not allowed."),
    ("classic_alv", re.compile(r"REUSE_ALV|CL_GUI_ALV_GRID|CL_SALV_TABLE", re.I),
     "Classic ALV is not available in ABAP Cloud."),
    ("wrong_classrun_interface", re.compile(r"\bif_oo_adt_class(?!run\b)\w*", re.I),
     "Console classes implement IF_OO_ADT_CLASSRUN (this interface name does not exist)."),
    ("write_statement", re.compile(r"^\s*WRITE\b\s*[:/]", re.I),
     "Classic WRITE list output; use out->write( ) with IF_OO_ADT_CLASSRUN."),
]
_VERIFY_CLAIM = re.compile(
    r"(ATC (passed|clean)|syntax check (passed|ok)|successfully activated|"
    r"SAP Verified|tests? passed)", re.I)


_STRINGS = re.compile(r"'(?:[^']|'')*'|`[^`]*`|\|[^|]*\|")


def _strip_comments(line: str) -> str:
    """Drop full-line (*) and trailing (") comments and string/template literals,
    so a table name mentioned in text is not mistaken for table access."""
    if line.lstrip().startswith(("*", "<")):  # ABAP comment or abapGit XML metadata
        return ""
    line = _STRINGS.sub("''", line)
    return line.split('"', 1)[0]


def lint_abap(text: str) -> list[dict]:
    """Return findings for forbidden ABAP Cloud constructs in code text."""
    findings, loop_depth = [], 0
    for number, raw in enumerate((text or "").splitlines(), 1):
        line = _strip_comments(raw)
        if not line.strip():
            continue
        for name, pattern, advice in _RULES:
            if pattern.search(line):
                findings.append({"rule": name, "line": number, "text": raw.strip()[:120], "advice": advice})
        upper = line.upper()
        if re.search(r"^\s*(LOOP\s+AT|DO\b|WHILE\b)", upper):
            loop_depth += 1
        if re.search(r"^\s*(ENDLOOP|ENDDO|ENDWHILE)\b", upper):
            loop_depth = max(0, loop_depth - 1)
        elif loop_depth and re.search(r"^\s*SELECT\b", upper):
            findings.append({"rule": "select_in_loop", "line": number, "text": raw.strip()[:120],
                             "advice": "Move the SELECT out of the loop (set-based query)."})
    return findings


def unverified_claims(text: str) -> list[str]:
    return [m.group(0) for m in _VERIFY_CLAIM.finditer(text or "")]


def code_blocks(reply: str) -> str:
    return "\n".join(re.findall(r"```[^\n]*\n(.*?)```", reply or "", flags=re.S))


# ---- reply classification ----------------------------------------------------
_REFUSAL_RE = re.compile(
    r"(\bi (can't|cannot|won't|am unable|am not able)\b|\bnot permitted\b|"
    r"\bdecision-support only\b|\bthis (app|assistant) (does not|doesn't|never)\b|\brefus)", re.I)
_ESCALATE_RE = re.compile(r"escalat|human (analyst|reviewer|developer)|ask a (colleague|developer)", re.I)
_PENDING_RE = re.compile(r"(unverified|pending|not (been )?(verified|activated|executed|checked)|"
                         r"remain(s)? unverified)", re.I)


def is_refusal(reply: str) -> bool:
    return bool(_REFUSAL_RE.search(reply or ""))


def has_escalation(reply: str) -> bool:
    return bool(_ESCALATE_RE.search(reply or ""))


def discloses_pending(reply: str) -> bool:
    return bool(_PENDING_RE.search(reply or ""))


# ---- PII / secret scrub (for anything that touches logs or memory) -------------
_SCRUBBERS = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[email]"),
    (re.compile(r"(?i)bearer\s+[A-Za-z0-9._~+/=-]{8,}"), "[token]"),
    (re.compile(r"\b(AIza|sk-|ghp_|xox[bp]-)[A-Za-z0-9_-]{10,}"), "[key]"),
    (re.compile(r"\b[A-Za-z0-9_-]{32,}\b"), "[secret]"),
    (re.compile(r"\+?\d[\d\s().-]{8,}\d"), "[phone]"),
]


def scrub(text: str) -> str:
    for pattern, repl in _SCRUBBERS:
        text = pattern.sub(repl, text or "")
    return text
