---
name: distiller
description: Core methodology for cameleon - how to cluster session history into recurring workflow patterns, decide whether a pattern should become a slash command, skill, or subagent, separate invariant workflow from per-run context, and write routing-quality description fields. Use when running /cameleon:scan or /cameleon:create, or when the user asks to analyze their session history for recurring workflows.
---

# Cameleon distiller — methodology

## 1. What counts as a "recurring workflow"

A candidate must be a **workflow**, not a topic. Test each cluster against:

- **Repeatable shape**: the sessions follow a recognizable sequence of steps (read X → transform → verify → output Y), not just a shared subject.
- **Algorithmic core**: at least part of the work is precise and rule-driven (a format to respect, a checklist, a fixed tool order).
- **Amortizable setup**: in past sessions, the user had to re-explain context that would be identical next time. That re-explained context is exactly what the artifact should capture.

Reject clusters that are: one-off debugging, open-ended brainstorming, generic Q&A, or tasks whose entire content changes each time.

**Explicitly reject supervised iteration.** Recurring sessions where the user is looking at a live result and issuing small corrective instructions ("make the button bigger", "update the hours on the site") cluster deceptively well — same project, similar intent, Read→Edit sequences, plenty of occurrences. But there is nothing to amortize: the user *is* the spec, delivered interactively, and the next session needs no knowledge from previous ones beyond the codebase itself. Recurrence of **maintenance on the same artifact** is not a workflow. Litmus test: *if a distilled artifact existed, would the next session be meaningfully shorter or better?* If no → reject, no matter how many occurrences.

**Hunt for transformation workflows.** The highest-value shape: the user provides an input artifact (uploaded or pasted template, document, data file) and the session produces a structured output from it (a JSON file with the right hints/fields, a filled DOCX, a config) following format rules. These pass the litmus test strongly — the format rules, field mappings, and hint conventions are exactly the re-explained context an artifact captures. They are *easy to miss* by intent clustering, because habitual workflows have terse, varied opening messages ("here's another one") precisely because the user has explained the process before. Cluster these by their **outputs** (`files_written`), not their openings.

Minimum occurrences: **3** sessions. Two similar sessions is a coincidence; three is a pattern. Exception: a transformation workflow with a clear input→output shape may be surfaced at **2** occurrences, flagged as "early candidate", since these are exactly the workflows users most want captured.

## 2. Clustering heuristics

Work from the compact records (`first_user_request`, `tool_sequence`, `files_written`, `project`, `n_turns`):

1. **Intent similarity first.** Normalize the opening request mentally (strip names, dates, file paths) and compare the verb + object skeleton: "fill [FORM] with [DATA]", "draft outreach email to [TARGET]", "scaffold [COMPONENT] + test".
2. **Tool sequence as confirmation.** Similar intents with wildly different tool sequences are probably different workflows. Compare the *order and kind* of tools (Read→Edit→Bash vs pure conversation), not exact counts.
3. **Project as a soft signal.** Same-project recurrence suggests a project-scoped artifact; cross-project recurrence suggests the pattern is about the user's way of working (still emit project-scoped in MVP, but note it).
4. **Name clusters by their invariant**, not their instances: "Swiss insurance DOCX filling", not "the SVA Zürich form from March".
5. **Outputs over openings.** `files_written` often carries more signal than `first_user_request`: sessions that repeatedly produce the same kind of file (same name, same extension, same naming pattern — e.g. a `.json` hints file generated from an uploaded template) are one workflow even when their opening messages are short, varied, or content-free. Don't let a weak opening message kill a cluster with strong output similarity — and conversely, treat intent-only clusters whose outputs are scattered edits to existing app files with suspicion (likely supervised iteration, see §1).

## 3. Artifact decision table

| Pattern shape | Emit | Rationale |
|---|---|---|
| Deterministic, parameterized, short ("do X to Y") | **command** | One prompt, takes `$ARGUMENTS`, runs in main context |
| Multi-step reusable workflow, needs methodology/rules, runs in main context | **skill** | Instructions + reference material Claude applies when relevant |
| Noisy, context-heavy, self-contained work best isolated; returns a summary | **agent** | Own context window, restricted tools, invoked by name |

Tie-breakers:
- If the workflow's value is mostly *knowledge* (rules, format specs, style) → skill.
- If its value is mostly *isolation* (reads dozens of files, verbose output) → agent.
- If it fits in one screen of instructions with a parameter slot → command.

## 4. Distillation method (invariant vs. per-run context)

For each candidate, split every element of the observed sessions into:

**Invariant (goes into the artifact):**
- Step sequence and tool order
- Output format and quality bar
- Domain rules and terminology corrections that repeated (e.g. regulatory term mappings)
- Decision points and how they were resolved ("if the template is a PDF, do A; if DOCX, do B")
- Mistakes that were corrected across sessions — encode the *corrected* behavior

**Per-run context (becomes parameters or runtime questions):**
- File names, paths, client/person names, dates, amounts
- Anything that differed across the member sessions

Rule of thumb: if a value appears identical in all member sessions, it's invariant; if it varies, it's a parameter. When unsure, make it a parameter with a sensible default.

The artifact must be usable **without access to the original sessions**. If the draft still says "as discussed previously" or relies on unstated context, the distillation is incomplete.

## 5. Description field rules (routing quality)

The `description` frontmatter decides whether Claude auto-routes to the artifact. Enforce:

- **Start with what it does, then "Use when..."** with concrete triggers: the nouns and verbs a user would actually type.
- **Name the specific domain objects**: file types, form names, frameworks — not "documents" but "Swiss IV/AI insurance DOCX templates".
- **Include 2–4 trigger phrasings**, comma-separated, matching how the user historically phrased the request (pull these verbatim-ish from `first_user_request` evidence).
- **Ban vague descriptions**: "Helps with documents" or "A useful workflow assistant" must be rejected and rewritten.
- For agents, add "Use proactively when..." if the workflow should fire without being named.

## 6. Safety rails

- Never write any file without explicit user approval of the exact content shown.
- Never include secrets, API keys, tokens, or personal data (emails, patient names, client identifiers) found in transcripts inside a generated artifact. Replace with placeholders.
- Generated artifacts are project-scoped (`.claude/` in the current project). Warn the user before writing if the pattern's evidence spans multiple projects, since a project-scoped artifact won't follow them.
