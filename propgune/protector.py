"""Protect immutable content spans from modification.

Strategy (\"verify\" mode):
  1. Extract protected values from the original text.
  2. Send the original text as-is to the LLM (no masking) so the model
     retains semantic context (e.g. it sees "$1,245,000" not a placeholder).
  3. Add an explicit instruction listing values that must not change.
  4. After editing, check that every protected value still appears.
"""

import re
from dataclasses import dataclass


@dataclass
class ProtectedSpan:
    value: str
    pattern_name: str


def extract_protected(text, config):
    """Find all unique protected values in *text*.

    Returns:
        List of ProtectedSpan objects (deduplicated by value).
    """
    seen = set()
    spans = []

    # Regex-based patterns from config
    for name, pattern in config.get("protected_patterns", {}).items():
        try:
            for m in re.finditer(pattern, text):
                val = m.group(0)
                if val not in seen:
                    seen.add(val)
                    spans.append(ProtectedSpan(value=val, pattern_name=name))
        except re.error:
            pass  # Skip invalid patterns silently

    # Exact-string matches from config
    for exact in config.get("protected_strings", []):
        if exact in text and exact not in seen:
            seen.add(exact)
            spans.append(ProtectedSpan(value=exact, pattern_name="exact_string"))

    return spans


def check_violations(revised_text, spans):
    """Check whether any protected values are missing from *revised_text*.

    Returns:
        List of human-readable violation strings (empty means clean).
    """
    violations = []
    for span in spans:
        if span.value not in revised_text:
            violations.append(f"Missing {span.pattern_name}: '{span.value}'")
    return violations


def format_protection_instruction(spans):
    """Build a prompt fragment listing values the editor must preserve.

    Returns an empty string when there is nothing to protect.
    """
    if not spans:
        return ""

    lines = [
        "",
        "IMPORTANT - The following values MUST appear exactly as shown in your "
        "revision. Do not round, reformat, or omit any of them:",
    ]
    for span in spans:
        lines.append(f"  - {span.value}")
    return "\n".join(lines)
