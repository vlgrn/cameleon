#!/usr/bin/env python3
"""
cameleon — write_artifact.py

Writes an approved artifact into the current project's .claude/ directory.
Refuses to overwrite unless --force. Content is read from stdin.

Usage:
  write_artifact.py --type command --name fill-iv-form --stdin < draft.md
  write_artifact.py --type skill   --name swiss-forms  --stdin < draft.md
  write_artifact.py --type agent   --name pr-summarizer --stdin < draft.md --force
"""

import argparse
import re
import sys
from pathlib import Path

VALID_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{1,63}$")


def target_path(artifact_type: str, name: str) -> Path:
    root = Path.cwd() / ".claude"
    if artifact_type == "command":
        return root / "commands" / f"{name}.md"
    if artifact_type == "skill":
        return root / "skills" / name / "SKILL.md"
    if artifact_type == "agent":
        return root / "agents" / f"{name}.md"
    raise ValueError(f"unknown artifact type: {artifact_type}")


def main():
    ap = argparse.ArgumentParser(description="Write a cameleon-generated artifact into ./.claude/")
    ap.add_argument("--type", required=True, choices=["command", "skill", "agent"])
    ap.add_argument("--name", required=True, help="kebab-case artifact name")
    ap.add_argument("--stdin", action="store_true", help="read file content from stdin (required)")
    ap.add_argument("--force", action="store_true", help="allow overwriting an existing file")
    args = ap.parse_args()

    if not VALID_NAME.match(args.name):
        print(f"ERROR: invalid name '{args.name}' — use kebab-case (lowercase letters, digits, hyphens).", file=sys.stderr)
        return 1

    if not args.stdin:
        print("ERROR: pass --stdin and pipe the file content.", file=sys.stderr)
        return 1

    content = sys.stdin.read()
    if not content.strip():
        print("ERROR: empty content on stdin, refusing to write an empty artifact.", file=sys.stderr)
        return 1
    if not content.lstrip().startswith("---"):
        print("WARNING: content has no YAML frontmatter; routing (description) may not work.", file=sys.stderr)

    path = target_path(args.type, args.name)
    if path.exists() and not args.force:
        print(f"ERROR: {path} already exists. Re-run with --force to overwrite.", file=sys.stderr)
        return 2

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    print(f"WROTE {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
