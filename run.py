#!/usr/bin/env python3
"""PropGUNE - Proposal Grant UNified Editor.

Usage examples:
    python run.py smoke-test
    python run.py models
    python run.py edit -i proposal.md -c "Strengthen innovation claims"
    python run.py edit -i proposal.md -c @changes.txt -s style1.md style2.md
    python run.py edit -i proposal.md -c "Tighten language" --section "Objectives"
"""

import argparse
import sys
import time
from pathlib import Path


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_smoke_test(args):
    """Verify Ollama connection and model availability."""
    from rich.console import Console
    from propgune import client

    console = Console()
    cfg = client.load_config(args.config)

    console.print("\n[bold]PropGUNE Smoke Test[/bold]\n")

    # 1. Ollama reachable?
    if not client.is_available():
        console.print("[red]\u2717[/red] Ollama is not running. Start with: ollama serve")
        sys.exit(1)
    console.print("[green]\u2713[/green] Ollama is running")

    # 2. Required models pulled?
    available = client.list_models()
    needed = set()
    needed.add(cfg["models"]["editor"])
    needed.add(cfg["models"]["critic"])

    for model_name in sorted(needed):
        found = any(model_name in m for m in available)
        if found:
            console.print(f"[green]\u2713[/green] Model available: {model_name}")
        else:
            console.print(f"[red]\u2717[/red] Model not found: {model_name}")
            console.print(f"  Pull it with: ollama pull {model_name}")
            sys.exit(1)

    # 3. Quick generation round-trip
    console.print("\nTesting generation ... ", end="")
    start = time.time()
    try:
        response = client.chat(
            [{"role": "user", "content": "Reply with exactly: SMOKE TEST PASSED"}],
            model=cfg["models"]["editor"],
        )
        elapsed = time.time() - start
        console.print(f"[green]\u2713[/green] ({elapsed:.1f}s)")
        console.print(f"  Response: {response.strip()[:120]}")
    except Exception as e:
        console.print(f"[red]\u2717[/red] Generation failed: {e}")
        sys.exit(1)

    console.print("\n[bold green]All checks passed![/bold green]\n")


def cmd_models(args):
    """List locally available Ollama models."""
    from rich.console import Console
    from rich.table import Table
    from propgune import client

    console = Console()
    cfg = client.load_config(args.config)

    if not client.is_available():
        console.print("[red]Ollama is not running.[/red]")
        sys.exit(1)

    models = client.list_models()
    editor = cfg["models"]["editor"]
    critic = cfg["models"]["critic"]

    table = Table(title="Available Models")
    table.add_column("Model")
    table.add_column("Configured Role(s)")

    for m in models:
        roles = []
        if editor in m:
            roles.append("editor")
        if critic in m:
            roles.append("critic")
        table.add_row(m, ", ".join(roles) if roles else "")

    console.print(table)


def cmd_edit(args):
    """Edit a proposal document section by section."""
    from rich.console import Console
    from rich.panel import Panel
    from propgune import client, editor, document

    console = Console()
    cfg = client.load_config(args.config)

    # CLI overrides
    if args.model:
        cfg["models"]["editor"] = args.model
    if args.no_critic:
        cfg["pipeline"]["run_critic"] = False

    # Read changes (inline string or @filepath)
    changes = args.changes
    if changes.startswith("@"):
        changes_path = Path(changes[1:])
        if not changes_path.exists():
            console.print(f"[red]Changes file not found: {changes_path}[/red]")
            sys.exit(1)
        changes = changes_path.read_text().strip()

    # Input / output paths
    input_path = Path(args.input)
    if not input_path.exists():
        console.print(f"[red]Input file not found: {input_path}[/red]")
        sys.exit(1)

    if args.output:
        output_path = Path(args.output)
    else:
        output_path = input_path.with_stem(input_path.stem + "_revised")

    # Load style references
    style_text = None
    if args.style:
        parts = []
        for sp in args.style:
            p = Path(sp)
            if not p.exists():
                console.print(f"[red]Style file not found: {p}[/red]")
                sys.exit(1)
            parts.append(document.read_document(p))
        style_text = "\n\n---\n\n".join(parts)

    # Header
    console.print(
        Panel.fit(
            f"[bold]Input:[/bold]   {input_path}\n"
            f"[bold]Output:[/bold]  {output_path}\n"
            f"[bold]Editor:[/bold]  {cfg['models']['editor']}\n"
            f"[bold]Critic:[/bold]  {'enabled (' + cfg['models']['critic'] + ')' if cfg['pipeline']['run_critic'] else 'disabled'}\n"
            f"[bold]Changes:[/bold] {changes[:80]}{'...' if len(changes) > 80 else ''}",
            title="PropGUNE",
        )
    )

    # Parse document
    text = document.read_document(input_path)
    sections = document.parse_sections(text)
    console.print(f"\nParsed {len(sections)} sections.\n")

    # Section filter
    if args.section:
        filter_lower = args.section.lower()
        target_indices = {
            s.index for s in sections if filter_lower in s.heading.lower()
        }
        if not target_indices:
            console.print(
                f"[yellow]No sections match filter '{args.section}'. "
                f"Available headings:[/yellow]"
            )
            for s in sections:
                console.print(f"  {s.heading or '(preamble)'}")
            sys.exit(1)
    else:
        target_indices = {s.index for s in sections}

    # Process each section
    revised_sections = []
    total = len(sections)

    for section in sections:
        label = section.heading or "(preamble)"
        prefix = f"[{section.index + 1}/{total}]"

        # Skip if not in filter
        if section.index not in target_indices:
            console.print(f"  {prefix} {label:<50} [dim]skipped (filtered)[/dim]")
            revised_sections.append(section)
            continue

        # Skip very short sections (titles, blank sections)
        if len(section.body.strip()) < 20:
            console.print(f"  {prefix} {label:<50} [dim]skipped (short)[/dim]")
            revised_sections.append(section)
            continue

        console.print(f"  {prefix} {label:<50} ", end="")

        start = time.time()
        revised_body, verdict, critic_resp = editor.edit_section(
            section, changes, style_text=style_text, config=cfg
        )
        elapsed = time.time() - start

        verdict_fmt = {
            "PASS": "[green]PASS[/green]",
            "FAIL": "[red]FAIL[/red]",
            "VIOLATIONS": "[red]VIOLATIONS[/red]",
            "SKIPPED": "[dim]no critic[/dim]",
        }.get(verdict, verdict)

        console.print(f"done ({elapsed:.0f}s)  critic: {verdict_fmt}")

        if args.verbose and critic_resp:
            for line in critic_resp.strip().splitlines():
                console.print(f"      [dim]{line}[/dim]")

        if verdict in ("FAIL", "VIOLATIONS") and not args.verbose and critic_resp:
            # Show a short summary even without --verbose
            console.print(f"    [yellow]{critic_resp.strip()[:200]}[/yellow]")

        revised_sections.append(
            document.Section(
                heading=section.heading,
                level=section.level,
                body=revised_body,
                index=section.index,
            )
        )

    # Write output
    revised_doc = document.reassemble(revised_sections)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(revised_doc)

    console.print(f"\n[bold green]Done![/bold green] Output written to: {output_path}\n")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="PropGUNE - Proposal Grant UNified Editor",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--config",
        default=None,
        help="Path to config.yaml (default: config.yaml next to this script)",
    )

    sub = parser.add_subparsers(dest="command")

    # smoke-test
    sub.add_parser("smoke-test", help="Verify Ollama and model setup")

    # models
    sub.add_parser("models", help="List available Ollama models")

    # edit
    edit_p = sub.add_parser("edit", help="Edit a proposal document")
    edit_p.add_argument(
        "-i", "--input", required=True, help="Input markdown document"
    )
    edit_p.add_argument(
        "-c",
        "--changes",
        required=True,
        help="Requested changes (string or @file.txt to read from file)",
    )
    edit_p.add_argument(
        "-o", "--output", default=None, help="Output path (default: <input>_revised.md)"
    )
    edit_p.add_argument(
        "-s", "--style", nargs="+", help="Style reference document(s)"
    )
    edit_p.add_argument(
        "-m", "--model", default=None, help="Override editor model"
    )
    edit_p.add_argument(
        "--no-critic", action="store_true", help="Skip the critic review pass"
    )
    edit_p.add_argument(
        "--section",
        default=None,
        help="Only edit sections whose heading contains this string",
    )
    edit_p.add_argument(
        "--verbose", action="store_true", help="Show full critic responses"
    )

    args = parser.parse_args()

    if args.command == "smoke-test":
        cmd_smoke_test(args)
    elif args.command == "models":
        cmd_models(args)
    elif args.command == "edit":
        cmd_edit(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
