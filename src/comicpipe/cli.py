from __future__ import annotations

import argparse
from pathlib import Path

from comicpipe.classify import MANGA, WEBTOON, WESTERN
from comicpipe.orchestrator import process_library
from comicpipe.validate import Finding, validate_run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="comicpipe", description="Comic panel pipeline")
    sub = parser.add_subparsers(dest="command", required=True)
    run_p = sub.add_parser("run", help="Process a library directory of comics")
    run_p.add_argument("library", help="Directory of books (folders or CBZ/CBR/PDF/EPUB files)")
    run_p.add_argument("--work", default=".work", help="Working directory for page images")
    run_p.add_argument("--out", default="out", help="Output directory for manifests/ACBF/CBZ")
    run_p.add_argument("--lane", choices=[WESTERN, WEBTOON, MANGA],
                       help="Force a lane instead of auto-classifying")
    run_p.add_argument("--threshold", type=float, default=0.6,
                       help="Confidence threshold below which a page is flagged for review")
    run_p.add_argument("--mode", choices=["human", "llm"], default="human")

    val_p = sub.add_parser("validate", help="Structurally validate an output directory")
    val_p.add_argument("out", help="Output directory produced by `comicpipe run`")
    val_p.add_argument("--mode", choices=["human", "llm"], default="human")

    args = parser.parse_args(argv)

    if args.command == "run":
        report = process_library(
            Path(args.library), Path(args.work), Path(args.out), args.threshold, args.lane
        )
        print(report.render(args.mode))
        return 1 if report.has_failures() else 0

    if args.command == "validate":
        findings = validate_run(Path(args.out))
        print(render_findings(findings, args.mode))
        return 1 if any(f.severity == "error" for f in findings) else 0
    return 0


def render_findings(findings: list[Finding], mode: str) -> str:
    errors = [f for f in findings if f.severity == "error"]
    if mode == "llm":
        if not errors:
            return "validate: 0 errors"
        return "\n".join(f"{f.book_id}: {f.code} — {f.message}" for f in errors)
    if not findings:
        return "validate: OK (0 findings)"
    lines = [f"validate: {len(errors)} errors, {len(findings) - len(errors)} warnings"]
    current = None
    for f in findings:
        if f.book_id != current:
            current = f.book_id
            lines.append(f"[{f.book_id}]")
        lines.append(f"    {f.severity.upper()} {f.code}: {f.message}")
    return "\n".join(lines)
