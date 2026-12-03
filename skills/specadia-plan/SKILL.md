---
name: specadia-plan
description: Convert approved requirements and design artifacts into a traceable coding-agent contract with the installed Specadia CLI. Use when the user has an SRS or design document and wants AGENTS.md, CLAUDE.md, or a generic agent contract.
---

# Specadia Contract Handoff

## 1. Confirm the tool exists

Run:

```bash
specadia-contract --version
```

The executable is `specadia-contract`. Do not invoke `specadia contract` unless
`specadia-contract` is genuinely absent — the latter is a retained alias, not a
separate capability. Do not assume `import specadia` works: the tool may be
installed in an isolated environment or via `uvx`.

If the command is missing, stop and tell the user exactly one install hint:

```
Specadia is not installed. Install it with: uv tool install specadia
(or: python -m pip install specadia)
```

Do not attempt to install it yourself, and do not continue with an empty
contract.

## 2. Resolve inputs

Identify an approved **requirements** Markdown file and, optionally, a
**design** Markdown file. Prefer paths the user supplied. Do not invent,
summarize, or rewrite them.

If the user has only a product idea and no approved artifacts, choose a path:

- `specadia-contract from-intent` exists but requires the optional
  `specadia[full]` extras and an interactive, model-backed session. Offer it only
  when both are true; otherwise ask for the approved SRS/design.
- Never fabricate requirement IDs. Traceability depends on IDs the user's
  documents already carry (`FR-*`, `NFR-*`, `REQ-*`, `AC-*`).

## 3. Choose the harness deliberately

Pick one target based on what the user's repository and harness actually use.
State your choice and why in one line before running anything.

| Situation | Flag | File produced |
|---|---|---|
| User is on Codex, or the repo already has `AGENTS.md` | `--harness codex` | `AGENTS.md` |
| User is on Claude Code, or the repo already has `CLAUDE.md` | `--harness claude` | `CLAUDE.md` |
| User is on another/unknown harness, or wants a neutral handoff | `--harness generic` | `AGENT_CONTRACT.md` |

If the user is ambiguous, default to `--harness generic` and say so. Never emit all three by
default; a single deliberate target is the point of this skill.

## 4. Check before writing

Look at the intended destination before generating. Two protections matter:

- `generate` refuses to overwrite its **own** earlier output without `--force`.
- A repository-root `AGENTS.md` or `CLAUDE.md` may be pre-existing project
  policy. Specadia never edits that file in place, but copying the generated
  file over it would.

If a matching file already exists at the repository root, stop and ask the user
whether to merge the generated instructions, keep both, or pick another harness
or output directory. Do **not** pass `--force` and do **not** copy over an
existing file without explicit permission.

## 5. Generate

Prefer a dedicated output directory so nothing is silently moved into place:

```bash
specadia-contract generate "<requirements-path>" \
  --design "<design-path>" \
  --harness <codex|claude|generic> \
  --output-dir .specadia/contracts
```

Omit `--design` when the user supplied none. Quote every path.

## 6. Verify and report

Optionally confirm the artifacts still match their recorded sources:

```bash
specadia-contract verify .specadia/contracts/contract-manifest.json
```

Exit codes: `0` fresh, `1` stale, `3` missing artifact, `4` malformed manifest.
If `verify` is unavailable in the installed version, say so and skip it — do not
invent a substitute.

Report:

- the harness chosen and why;
- the exact files written;
- a short excerpt proving requirement IDs were preserved (for example the
  `FR-2` line from source and from the contract);
- any validation or verify failure, unchanged and unsummarized.

Then stop. The contract is a reviewed handoff artifact, not permission to start
implementing.
