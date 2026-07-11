#!/usr/bin/env python3
"""
cameleon — parse_transcripts.py

Reads local Claude Code session transcripts (~/.claude/projects/**/*.jsonl)
and emits compact JSON records to stdout, one array for all sessions.

Design constraints:
- stdlib only (json, glob, pathlib, argparse, datetime, os, sys)
- NEVER crash on malformed/unknown lines: skip and count them
- Transcript schema is not a stable public contract: read fields defensively

Usage:
  parse_transcripts.py --since 60                 # compact records, last 60 days
  parse_transcripts.py --since 60 --project-only  # restrict to current project
  parse_transcripts.py --sessions id1,id2 --full  # rich records for given sessions
"""

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

MAX_REQUEST_CHARS_COMPACT = 280
MAX_REQUEST_CHARS_FULL = 2000
MAX_ACTIONS_FULL = 40
MAX_FILES_WRITTEN = 8

# Tools whose input names a file the session produced/modified. What a session
# *outputs* is often a stronger clustering signal than its opening message.
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}


def claude_projects_dir() -> Path:
    base = os.environ.get("CLAUDE_CONFIG_DIR")
    root = Path(base) if base else Path.home() / ".claude"
    return root / "projects"


def encode_project_path(cwd: str) -> str:
    """Claude Code encodes the project path as a directory name by replacing
    path separators (and some chars) with '-'. We only need it for --project-only
    matching, so a permissive comparison is fine."""
    return cwd.replace("/", "-").replace("\\", "-").replace(":", "-").replace(".", "-")


def safe_get(d, *keys, default=None):
    cur = d
    for k in keys:
        if not isinstance(cur, dict) or k not in cur:
            return default
        cur = cur[k]
    return cur


def extract_text(content) -> str:
    """Message content can be a plain string or a list of typed blocks."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                t = block.get("text")
                if isinstance(t, str):
                    parts.append(t)
        return "\n".join(parts)
    return ""


def extract_tool_uses(content):
    """Yield tool names (and inputs) from assistant content blocks."""
    if not isinstance(content, list):
        return
    for block in content:
        if isinstance(block, dict) and block.get("type") == "tool_use":
            name = block.get("name")
            if isinstance(name, str):
                yield name, block.get("input")


def parse_timestamp(raw):
    if not isinstance(raw, str):
        return None
    try:
        # tolerate trailing 'Z'
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def parse_session_file(path: Path, full: bool):
    """Parse one JSONL session file into a record. Returns (record, skipped_lines)."""
    session_id = path.stem
    first_user_request = None
    tool_sequence = []
    files_written = []
    actions = []  # full mode: brief assistant action notes
    n_turns = 0
    first_ts = None
    last_ts = None
    cwd = None
    skipped = 0

    try:
        fh = path.open("r", encoding="utf-8", errors="replace")
    except OSError:
        return None, 1

    with fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                skipped += 1
                continue
            if not isinstance(ev, dict):
                skipped += 1
                continue

            ts = parse_timestamp(ev.get("timestamp"))
            if ts:
                if first_ts is None:
                    first_ts = ts
                last_ts = ts
            if cwd is None and isinstance(ev.get("cwd"), str):
                cwd = ev["cwd"]

            ev_type = ev.get("type")
            msg = ev.get("message")
            role = safe_get(msg, "role") if isinstance(msg, dict) else None

            if ev_type == "user" or role == "user":
                n_turns += 1
                content = safe_get(msg, "content", default=ev.get("content"))
                text = extract_text(content).strip()
                # Skip tool_result-only user events and meta/command noise
                if text and not text.startswith("<") and first_user_request is None:
                    first_user_request = text
            elif ev_type == "assistant" or role == "assistant":
                n_turns += 1
                content = safe_get(msg, "content", default=ev.get("content"))
                for tool_name, tool_input in extract_tool_uses(content):
                    tool_sequence.append(tool_name)
                    if tool_name in WRITE_TOOLS and isinstance(tool_input, dict):
                        fp = tool_input.get("file_path") or tool_input.get("notebook_path")
                        if isinstance(fp, str) and fp:
                            base = os.path.basename(fp)
                            if base and base not in files_written and len(files_written) < MAX_FILES_WRITTEN:
                                files_written.append(base)
                    if full and len(actions) < MAX_ACTIONS_FULL:
                        hint = ""
                        if isinstance(tool_input, dict):
                            for key in ("file_path", "path", "command", "pattern", "url", "description"):
                                v = tool_input.get(key)
                                if isinstance(v, str) and v:
                                    hint = v[:120]
                                    break
                        actions.append({"tool": tool_name, "hint": hint})

    if first_user_request is None and not tool_sequence:
        return None, skipped  # empty / unusable session

    limit = MAX_REQUEST_CHARS_FULL if full else MAX_REQUEST_CHARS_COMPACT
    record = {
        "session_id": session_id,
        "project": path.parent.name,
        "cwd": cwd,
        "first_user_request": (first_user_request or "")[:limit],
        "tool_sequence": tool_sequence if full else compress_sequence(tool_sequence),
        "files_written": files_written,
        "n_turns": n_turns,
        "started_at": first_ts.isoformat() if first_ts else None,
        "ended_at": last_ts.isoformat() if last_ts else None,
    }
    if full:
        record["actions"] = actions
    return record, skipped


def compress_sequence(seq):
    """Collapse consecutive duplicates: [Read,Read,Edit,Edit,Edit,Bash] -> ['Read x2','Edit x3','Bash']"""
    out = []
    for name in seq:
        if out and out[-1][0] == name:
            out[-1][1] += 1
        else:
            out.append([name, 1])
    return [f"{n} x{c}" if c > 1 else n for n, c in out]


def main():
    ap = argparse.ArgumentParser(description="Parse Claude Code session transcripts into compact records.")
    ap.add_argument("--since", type=int, default=60, help="Only sessions modified in the last N days (default 60)")
    ap.add_argument("--project-only", action="store_true", help="Restrict to transcripts of the current working project")
    ap.add_argument("--sessions", type=str, default=None, help="Comma-separated session ids to parse (ignores --since)")
    ap.add_argument("--full", action="store_true", help="Emit rich records (longer excerpts, action list)")
    args = ap.parse_args()

    projects_dir = claude_projects_dir()
    if not projects_dir.is_dir():
        print(json.dumps({"error": f"projects dir not found: {projects_dir}", "records": []}))
        return 0

    wanted_ids = None
    if args.sessions:
        wanted_ids = {s.strip() for s in args.sessions.split(",") if s.strip()}

    cutoff = datetime.now(timezone.utc) - timedelta(days=args.since)
    project_filter = encode_project_path(os.getcwd()) if args.project_only else None

    records = []
    total_skipped = 0
    files_scanned = 0

    for jsonl in sorted(projects_dir.glob("*/*.jsonl")):
        if wanted_ids is not None and jsonl.stem not in wanted_ids:
            continue
        if wanted_ids is None:
            try:
                mtime = datetime.fromtimestamp(jsonl.stat().st_mtime, tz=timezone.utc)
            except OSError:
                continue
            if mtime < cutoff:
                continue
            if project_filter and project_filter not in jsonl.parent.name:
                continue
        files_scanned += 1
        record, skipped = parse_session_file(jsonl, full=args.full)
        total_skipped += skipped
        if record:
            records.append(record)

    records.sort(key=lambda r: r.get("started_at") or "", reverse=True)
    print(json.dumps(
        {"files_scanned": files_scanned, "skipped_lines": total_skipped, "records": records},
        ensure_ascii=False,
    ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
