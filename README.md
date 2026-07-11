# cameleon 🦎

**Your Claude Code history, distilled into reusable agents.**

You've asked Claude Code to fill that form template five times. Scaffold that component-plus-test seven times. Draft that kind of email every week. Each time, you re-explained the same context, restated the same rules, corrected the same mistakes — because that knowledge lives in old sessions you'll never reopen.

Cameleon mines your local session transcripts, detects the workflows you keep repeating, and turns each one into a permanent, invocable artifact: a slash command, a skill, or a subagent. It takes the shape of whatever workflow it observes.

```
/cameleon:scan

ID | Pattern                          | Seen | Suggested artifact
p1 | Swiss insurance DOCX filling     |  6   | skill
p2 | PR review summary                |  4   | agent
p3 | Next.js route + test scaffold    |  3   | command

/cameleon:create p1

→ .claude/skills/swiss-form-filling/SKILL.md   ✓ written
```

Next time, you just say it — no archaeology through past sessions, no re-explaining.

---

## Install

```
/plugin marketplace add vlgrn/cameleon
/plugin install cameleon@cameleon
```

Requires Python 3.8+ on PATH. Zero dependencies — pure stdlib.

## Usage

### 1 · Scan

```
/cameleon:scan              # last 60 days, all projects
/cameleon:scan 14           # last 14 days
/cameleon:scan --project    # current project only
```

Cameleon parses your transcripts into compact records (opening intent + tool sequence + shape), clusters them into recurring task patterns, and ranks candidates. A pattern must appear **3+ times** and have a repeatable, algorithmic shape — one-off debugging and open-ended chats are filtered out. Candidates persist to `.claude/cameleon/candidates.json`.

### 2 · Create

```
/cameleon:create p1          # distill candidate p1
/cameleon:create p1 agent    # force artifact type
```

The distillation pass separates:

- **Invariant workflow** → into the artifact: step sequence, tool order, output format, domain rules, decision points, and mistakes you corrected along the way (encoded as the *corrected* behavior).
- **Per-run context** → into parameters: filenames, names, dates, values that differed between runs.

You review the complete draft — including its `description` field, which is what makes Claude auto-route to it later. **Nothing is written to disk without your explicit approval.**

### 3 · Invoke, forever

Artifacts land in your project's `.claude/` directory:

| Type | Location | Invoke with |
|---|---|---|
| command | `.claude/commands/<name>.md` | `/<name> <args>` |
| skill | `.claude/skills/<name>/SKILL.md` | mention the task — auto-routed |
| agent | `.claude/agents/<name>.md` | `@<name>` or "use the <name> subagent" |

Reload (`/reload-plugins`) or restart the session to activate new artifacts. Because they're project-scoped files, they're version-controlled and shared with anyone who clones the repo.

## How cameleon decides what to emit

| Pattern shape | Artifact | Why |
|---|---|---|
| Deterministic, parameterized, one-shot | **command** | One prompt + `$ARGUMENTS`, runs in main context |
| Multi-step workflow with rules and methodology | **skill** | Reusable instructions Claude applies when relevant |
| Noisy, context-heavy, self-contained work | **agent** | Isolated context window, restricted tools, returns a summary |

You can always override the suggestion.

## Privacy

**Everything stays local.**

- Cameleon reads only your local transcript files (`~/.claude/projects/**/*.jsonl`).
- Only compact summaries (an opening-request excerpt, tool names, counts) are passed to the model during clustering — never full transcripts.
- Nothing is uploaded, logged, or sent to any third party.
- Generated artifacts are scrubbed: secrets, API keys, and personal identifiers found in evidence are replaced with placeholders before anything is written.

## Architecture

```
cameleon/
├── .claude-plugin/
│   ├── plugin.json            # manifest
│   └── marketplace.json       # this repo doubles as its own marketplace
├── commands/
│   ├── scan.md                # /cameleon:scan  — parse → cluster → rank
│   └── create.md              # /cameleon:create — distill → approve → write
├── skills/distiller/SKILL.md  # the methodology: clustering heuristics,
│                              # artifact decision table, invariant/parameter
│                              # separation, description-quality rules
└── scripts/
    ├── parse_transcripts.py   # JSONL → compact records; stdlib only;
    │                          # skips malformed lines instead of crashing
    └── write_artifact.py      # writes approved artifacts; refuses
                               # overwrites without --force
```

Design choices worth knowing:

- **No embeddings, no vector DB.** At personal-history scale, LLM judgment over compact records clusters better than it has any right to. Embedding-based clustering is on the roadmap for large histories.
- **Defensive parsing.** The transcript JSONL schema is not a stable public contract. The parser reads fields defensively, skips unknown line shapes, and reports `skipped_lines` instead of failing.
- **Human in the loop, always.** Scan is read-only. Create shows you everything before writing. Overwrites require an explicit `--force`.

## Roadmap

- [ ] **Session-end hook** — "this looks like something you've done before, distill it?"
- [ ] **Merge mode** — improve an existing artifact from new sessions instead of creating a duplicate
- [ ] **User-scope output** (`~/.claude/`) for workflows that follow you across projects
- [ ] **Embedding-based clustering** for histories too large for summary-level judgment
- [ ] Community marketplace submission

## Contributing

Issues and PRs welcome. The most valuable contribution right now: run `/cameleon:scan` on your real history and report cases where parsing or clustering misses — the transcript format evolves, and field-level fixes in `parse_transcripts.py` are usually two lines.

## License

MIT © [vlgrn](https://github.com/vlgrn)
