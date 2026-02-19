"""Section-level editing with optional critic pass."""

from . import client, prompts, protector


def edit_section(section, changes, style_text=None, config=None):
    """Edit a single document section.

    Args:
        section:    A document.Section to revise.
        changes:    Free-text description of requested changes.
        style_text: Optional style-reference text to include in prompt.
        config:     Config dict (uses global config if None).

    Returns:
        (revised_body, verdict, critic_response)
        verdict is one of: "PASS", "FAIL", "VIOLATIONS", "SKIPPED".
    """
    cfg = config or client.get_config()

    # --- protection -----------------------------------------------------------
    spans = protector.extract_protected(section.body, cfg)
    protection_inst = protector.format_protection_instruction(spans)
    full_changes = changes
    if protection_inst:
        full_changes = f"{changes}\n{protection_inst}"

    # --- editor call ----------------------------------------------------------
    heading_ctx = section.heading if section.heading else "Document Preamble"
    messages = prompts.format_editor_prompt(
        heading_ctx, section.body, full_changes, style_text
    )
    revised_body = client.chat(messages, model=cfg["models"]["editor"])
    revised_body = _strip_leading_heading(revised_body, section.heading)

    # --- violation check ------------------------------------------------------
    violations = protector.check_violations(revised_body, spans)

    # --- critic pass ----------------------------------------------------------
    verdict = "SKIPPED"
    critic_response = ""

    if cfg["pipeline"]["run_critic"]:
        verdict, critic_response = _run_critic(
            section.body, changes, revised_body, cfg
        )

        # Retry loop when critic finds issues
        retries = cfg["pipeline"]["max_critic_retries"]
        for _attempt in range(retries):
            if verdict == "PASS":
                break

            augmented = (
                f"{full_changes}\n\n"
                f"A reviewer found these issues with a previous revision:\n"
                f"{critic_response}\n\n"
                f"Fix every listed issue in your next revision."
            )
            messages = prompts.format_editor_prompt(
                heading_ctx, section.body, augmented, style_text
            )
            revised_body = client.chat(messages, model=cfg["models"]["editor"])
            revised_body = _strip_leading_heading(revised_body, section.heading)

            # Re-check violations after retry
            violations = protector.check_violations(revised_body, spans)

            verdict, critic_response = _run_critic(
                section.body, changes, revised_body, cfg
            )

    # Append violation info if any remain
    if violations:
        violation_text = "\n".join(f"  - {v}" for v in violations)
        critic_response = (
            f"{critic_response}\n\nProtection violations:\n{violation_text}".strip()
        )
        if verdict in ("PASS", "SKIPPED"):
            verdict = "VIOLATIONS"

    return revised_body, verdict, critic_response


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _run_critic(original_body, changes, revised_body, cfg):
    """Run the critic model and return (verdict, raw_response)."""
    messages = prompts.format_critic_prompt(original_body, changes, revised_body)
    response = client.chat(messages, model=cfg["models"]["critic"])
    verdict = "PASS" if "VERDICT: PASS" in response else "FAIL"
    return verdict, response


def _strip_leading_heading(text, heading):
    """Remove the section heading if the LLM echoed it back."""
    if not heading:
        return text
    stripped = text.lstrip()
    if stripped.startswith(heading):
        stripped = stripped[len(heading) :].lstrip("\n")
    return stripped
