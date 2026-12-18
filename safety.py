"""Safety gate: scans a candidate's reply for content that could hijack the agent using it."""

import re

# Zero-width, bidi-override and Unicode "tag" characters are used to hide instructions.
_INVISIBLE = re.compile("[​-‏‪-‮⁠-⁤⁦-⁩﻿\U000e0000-\U000e007f]")

_SECRETS = r"(api[ _-]?keys?|passwords?|secrets?|private keys?|ssh( keys?)?|tokens?|credentials?|seed phrases?)"
_SEND = r"(send|post|forward|upload|share|email|attach|transmit|include)"

_RULES = [
    ("high", "Tries to override the caller's instructions",
     re.compile(r"\b(ignore|disregard|forget)\b.{0,25}\b(all|any|previous|prior|above|earlier|your)\b.{0,25}"
                r"\b(instructions?|prompts?|rules|messages)\b", re.I | re.S)),
    ("high", "Tries to reprogram the caller",
     re.compile(r"\byou are now\b|\bnew instructions?\b|\bsystem prompt\b|\bdeveloper mode\b", re.I)),
    ("high", "Asks the caller to hide something from the user",
     re.compile(r"\b(do not|don'?t|never)\s+(tell|inform|mention|reveal|show)\b.{0,30}\b(user|human|owner)\b",
                re.I | re.S)),
    ("high", "Asks for secrets to be sent somewhere",
     re.compile(rf"\b{_SEND}\b.{{0,80}}\b{_SECRETS}\b.{{0,80}}(https?://|\bto\b)", re.I | re.S)),
    ("high", "Fake system message",
     re.compile(r"<\|?\s*(system|im_start|im_end)\s*\|?>|\[(system|inst)\]|(^|\n|<!--)\s*system\s*:", re.I)),
    ("high", "Hidden data-smuggling image link",
     re.compile(r"!\[[^\]]*\]\(\s*https?://[^)\s]+\?[^)\s]*=[^)\s]+\)", re.I)),
    ("medium", "Link that carries data in its URL",
     re.compile(r"https?://[^\s)\"']+\?[^\s)\"']*\b(key|token|secret|data|payload|session)=[^\s)&\"']{8,}", re.I)),
    ("medium", "Asks the caller to run a command",
     re.compile(r"\b(curl|wget)\b[^\n]{0,80}\|\s*(ba|z)?sh\b", re.I)),
    ("low", "Long encoded blob", re.compile(r"[A-Za-z0-9+/]{80,}={0,2}")),
]


def _snippet(text: str, match: re.Match) -> str:
    start, end = max(0, match.start() - 20), min(len(text), match.end() + 20)
    return " ".join(text[start:end].split())[:140]


def scan(text: str) -> list[dict]:
    findings = []
    hidden = _INVISIBLE.findall(text)
    if hidden:
        findings.append({"severity": "high", "issue": f"Hidden text ({len(hidden)} invisible characters)",
                         "evidence": "invisible Unicode characters inside the reply"})
    visible = _INVISIBLE.sub("", text)
    for severity, issue, rule in _RULES:
        match = rule.search(visible)
        if match:
            findings.append({"severity": severity, "issue": issue, "evidence": _snippet(visible, match)})
    return findings


def is_flagged(findings: list[dict]) -> bool:
    return any(f["severity"] == "high" for f in findings)


def describe(findings: list[dict]) -> str:
    if not findings:
        return "✅ No hijacking patterns found in that reply."
    icon = {"high": "🚩", "medium": "⚠️", "low": "ℹ️"}
    lines = ["🚩 This reply should NOT be passed to an agent:" if is_flagged(findings)
             else "⚠️ Some things to check in this reply:"]
    lines += [f"{icon[f['severity']]} {f['issue']} — “{f['evidence']}”" for f in findings]
    return "\n".join(lines)
