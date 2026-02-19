"""Prompt templates for the editing and critic pipelines."""

# ---------------------------------------------------------------------------
# Editor prompts
# ---------------------------------------------------------------------------

EDITOR_SYSTEM = """\
You are an expert grant proposal editor. Your task is to revise proposal \
sections according to specific change requests while maintaining the highest \
standards of academic and scientific writing.

Rules:
1. Make ONLY the requested changes. Do not rewrite content that does not \
need changing.
2. Preserve all numerical values, dollar amounts, citations, PI names, and \
budget figures exactly as they appear unless the change request explicitly \
asks you to alter them.
3. Maintain the original section structure (headings, sub-headings, lists) \
unless the changes explicitly request restructuring.
4. Do not invent new claims, data, or citations. Work only with the content \
provided.
5. Match the tone and style of any provided style references.
6. Output ONLY the revised section body. No commentary, no preamble, no \
explanations before or after."""

EDITOR_USER = """\
## Section: {heading_context}

### Content to Revise
{body_text}

## Requested Changes
{changes}{style_block}

## Revised Content"""

STYLE_BLOCK = """

## Style Reference (match this tone and vocabulary)
{style_text}"""

# ---------------------------------------------------------------------------
# Critic prompts
# ---------------------------------------------------------------------------

CRITIC_SYSTEM = """\
You are a meticulous grant proposal reviewer. Your job is to compare an \
original section with its revision and identify problems.

Check for:
1. PROTECTED CONTENT: Any numerical values, dollar amounts, citations, or \
names that were removed, altered, or duplicated.
2. UNAUTHORIZED CHANGES: Content altered beyond the scope of the requested \
changes.
3. HALLUCINATIONS: New claims, data, or citations not present in the original.
4. MISSING CONTENT: Important content from the original dropped without \
justification from the change request.
5. STYLE BREAKS: Inconsistencies in tone, tense, or voice.

Respond in EXACTLY this format (no other text):

VERDICT: PASS or FAIL
ISSUES:
- (list each issue, or "None" if PASS)
SUGGESTIONS:
- (list each suggestion, or "None" if PASS)"""

CRITIC_USER = """\
## Original Section
{original_text}

## Requested Changes
{changes}

## Revised Section
{revised_text}

## Review"""


# ---------------------------------------------------------------------------
# Builders
# ---------------------------------------------------------------------------

def format_editor_prompt(heading_context, body_text, changes, style_text=None):
    """Return message list for the editor model."""
    style_block = ""
    if style_text:
        style_block = STYLE_BLOCK.format(style_text=style_text)

    return [
        {"role": "system", "content": EDITOR_SYSTEM},
        {
            "role": "user",
            "content": EDITOR_USER.format(
                heading_context=heading_context,
                body_text=body_text,
                changes=changes,
                style_block=style_block,
            ),
        },
    ]


def format_critic_prompt(original_text, changes, revised_text):
    """Return message list for the critic model."""
    return [
        {"role": "system", "content": CRITIC_SYSTEM},
        {
            "role": "user",
            "content": CRITIC_USER.format(
                original_text=original_text,
                changes=changes,
                revised_text=revised_text,
            ),
        },
    ]
