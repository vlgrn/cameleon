---
description: Scan past Claude Code sessions for recurring workflows worth turning into reusable agents, skills, or commands.
allowed-tools: Bash, Read, Write
---

# /cameleon:scan — Detect recurring workflows in session history

You are running the **scan** phase of cameleon. Your job: mine local session transcripts, cluster them into recurring task patterns, and present ranked candidates. This phase is **read-only with one exception**: you may write the candidates file at the end. Do NOT create any agents, skills, or commands in this phase.

## Step 1 — Parse transcripts

Run the bundled parser:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/parse_transcripts.py" --since 60
```

Optional: if the user passed arguments ($ARGUMENTS), interpret them:
- A number → override `--since` days (e.g. `/cameleon:scan 14`)
- `--project` → add the `--project-only` flag to restrict to the current project's transcripts

The script outputs a JSON array of compact session records: `{session_id, project, first_user_request, tool_sequence, files_written, n_turns, started_at, ended_at}`.

If the script errors or returns an empty array, tell the user plainly (likely causes: no transcripts yet, non-default `~/.claude` location) and stop.

## Step 2 — Cluster

Read the records and group sessions into recurring task patterns. Follow the clustering heuristics in the `cameleon:distiller` skill. Core signals:
- Similar opening intent (`first_user_request`)
- Similar tool sequences
- Similar outputs (`files_written`) — often the strongest signal; habitual workflows have terse, varied opening messages, so cluster by what sessions *produce*, not just how they start
- Same project is a supporting signal, not a requirement

Discard clusters with fewer than **3** member sessions (minimum occurrence threshold; a clear input→output transformation workflow may surface at 2, flagged "early candidate"). Discard clusters that are just generic conversation ("explain X", one-off debugging) — a good candidate is a *workflow*: a repeatable sequence with a recognizable shape and output.

Two filters from the distiller skill to apply deliberately:
- **Reject supervised iteration**: recurring small edits to the same artifact where the user watches the result and dictates changes (e.g. routine website copy tweaks). High occurrence count, but a distilled artifact wouldn't make the next session shorter — the user's live instructions *are* the spec.
- **Hunt transformation workflows**: user provides an input artifact (template, document, data file) → session produces a structured output (JSON with hints, filled form, config) under format rules. These are the top candidates even when their opening messages don't cluster.

## Step 3 — Rank and present

Present a table, ranked by (occurrences × workflow specificity):

| ID | Pattern | Seen | Suggested artifact | Why |
|----|---------|------|--------------------|-----|
| p1 | ... | 6 | skill | ... |

Use the artifact decision table from the `cameleon:distiller` skill to pick the suggested type (command / skill / agent).

## Step 4 — Persist candidates

Write the full candidate data (including member session ids and the evidence for each cluster) to `.claude/cameleon/candidates.json` in the current project:

```json
{
  "generated_at": "<ISO timestamp>",
  "scan_window_days": 60,
  "candidates": [
    {
      "id": "p1",
      "pattern": "short name",
      "description": "what this workflow does",
      "occurrences": 6,
      "session_ids": ["..."],
      "suggested_artifact": "skill",
      "evidence": ["representative first_user_request excerpts", "common tool sequence"]
    }
  ]
}
```

## Step 5 — Tell the user what's next

End by telling them: review the table, then run `/cameleon:create <id>` to distill a candidate into a reusable artifact.
