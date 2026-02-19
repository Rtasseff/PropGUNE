"""Document parsing - split markdown into editable sections."""

import re
from dataclasses import dataclass


@dataclass
class Section:
    """One section of a markdown document."""

    heading: str   # Full heading line, e.g. "## 1. Objectives" ("" for preamble)
    level: int     # Heading depth 1-6 (0 for preamble)
    body: str      # All text under this heading (up to the next heading)
    index: int     # Ordinal position in the document

    @property
    def full_text(self):
        if self.heading:
            return f"{self.heading}\n\n{self.body}".strip()
        return self.body.strip()


def parse_sections(text):
    """Split markdown text into a list of Sections.

    Content before the first heading becomes a preamble section with heading="".
    """
    heading_re = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)
    matches = list(heading_re.finditer(text))

    if not matches:
        return [Section(heading="", level=0, body=text.strip(), index=0)]

    sections = []

    # Preamble (text before the first heading)
    preamble = text[: matches[0].start()].strip()
    if preamble:
        sections.append(Section(heading="", level=0, body=preamble, index=0))

    for i, match in enumerate(matches):
        level = len(match.group(1))
        heading = match.group(0)
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        sections.append(
            Section(heading=heading, level=level, body=body, index=len(sections))
        )

    return sections


def reassemble(sections):
    """Reassemble sections back into a single markdown document."""
    return "\n\n".join(s.full_text for s in sections)


def read_document(path):
    """Read a text/markdown file and return its content."""
    with open(path, "r") as f:
        return f.read()
