---
description: Distill a scanned workflow candidate into a reusable agent, skill, or slash command. Requires a prior /cameleon:scan.
argument-hint: <candidate-id> [command|skill|agent]
allowed-tools: Bash, Read, Write
---

# /cameleon:create — Distill a candidate into a reusable artifact

You are running the **create** phase of cameleon. Arguments: `$ARGUMENTS` — the first token is the candidate id (e.g. `p1`); an optional second token overrides the artifact type (`command`, `skill`, or `agent`).

## Step 1 — Load the candidate

Read `.claude/cameleon/candidates.json`. If it doesn't exist, tell the user to run `/cameleon:scan` first and stop. If the id isn't found, list the available ids and stop.

## Step 2 — Gather evidence

For deeper distillation, re-read the member sessions of this candidate:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/parse_transcripts.py" --sessions <comma-separated session ids> --full
```

This returns richer records for just those sessions (longer request excerpts, full tool sequences, assistant action summaries).

## Step 3 — Distill

Apply the distillation method from the `cameleon:distiller` skill:
1. Identify the **invariant workflow**: the steps, tool order, decision points, and output format that repeat across all member sessions.
2. Identify the **per-run context**: specific filenames, values, names, dates. These become parameters (`$ARGUMENTS`, placeholders, or questions the artifact asks at runtime).
3. Classify the artifact type per the decision table (or use the user's override).

## Step 4 — Draft and present (DO NOT WRITE YET)

Generate the complete draft artifact:
- **command** → a markdown file for `.claude/commands/<name>.md` with frontmatter (`description`, `argument-hint`)
- **skill** → a `SKILL.md` for `.claude/skills/<name>/SKILL.md` with frontmatter (`name`, `description`)
- **agent** → a markdown file for `.claude/agents/<name>.md` with frontmatter (`name`, `description`, `tools` — restrict tools to what the workflow actually needs)

The `description` field is critical: it drives auto-routing. Follow the description rules in the `cameleon:distiller` skill — specific triggers, concrete nouns, "Use when..." phrasing. Reject vague drafts and rewrite.

Show the user:
1. The full draft file content
2. The target path
3. A one-line explanation of the invariant/parameter split you made

Then **ask for approval**. Offer: approve / edit (describe changes) / change artifact type / cancel.

## Step 5 — Write on approval only

Once the user approves, write via:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/write_artifact.py" --type <command|skill|agent> --name <name> --stdin <<'EOF'
<final file content>
EOF
```

The script writes into the current project's `.claude/` directory and refuses to overwrite existing files (add `--force` only if the user explicitly confirms overwrite).

## Step 6 — Confirm

Tell the user:
- The file path written
- How to invoke it (`/<name>` for commands, "use the <name> skill", or `@<name>` / "use the <name> subagent" for agents)
- That new agents/skills load at session start: run `/reload-plugins` or restart the session to activate.
