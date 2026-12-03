# Skill-first launch kit (draft, unpublished)

Status: **draft only.** Nothing here has been posted, emailed, or sent to anyone.
Maintainers own publication; this file exists so the copy and the readiness
checks are reviewable in one place.

## Positioning (one line each)

- **Short:** Turn an approved SRS and design into a traceable agent contract — from your coding
  agent, in two commands, with no account and no model.
- **For maintainers:** Specadia is the deterministic handoff between "we approved this design" and
  "the coding agent started building," with requirement IDs and SHA-256 hashes you can check.
- **Anti-claim:** Specadia does not implement the design and does not prove the code matches it.
  It produces reviewable instructions and a manifest.

## Announcement draft (short)

> Specadia 0.2.7 is a deterministic handoff from approved requirements to coding-agent contracts.
>
> Give your agent the `specadia-plan` skill and it will pick the right file — `AGENTS.md` for Codex,
> `CLAUDE.md` for Claude Code, `AGENT_CONTRACT.md` otherwise — preserve your `FR-*`/`NFR-*` IDs, and
> never overwrite instructions your repo already owns.
>
> No account, no model, no network:
>
> ```bash
> uvx --from specadia specadia-contract generate requirements.md --harness codex
> ```
>
> Every run writes a manifest with a SHA-256 per input and output. `specadia-contract verify`
> (source checkout; ships in the next release) turns that manifest into a CI drift gate.
>
> Demo: two minutes, credential-free — [Bookmark Buddy](examples/bookmark-buddy/README.md).

## Do not claim

- ❌ "Available on ClawHub" — no listing exists yet.
- ❌ "Requirement-level manifest" — the manifest is file-level; requirement traceability is in the
  generated Markdown.
- ❌ "`verify` works on the published wheel" — 0.2.7 predates the command.
- ❌ "Guarantees the implementation matches the design."

## Pre-publish checklist

Code (this branch):

- [x] `specadia-contract verify` classifies fresh / stale / missing / malformed with distinct exits.
- [x] Freshness tests cover every status, basename resolution, and explicit source mapping.
- [x] README quickstart tested against published `specadia` 0.2.7 in a clean `uv` environment.
- [x] Requirement-ID preservation shown from real files (`FR-2`), separate from manifest hashes.
- [x] Skill names the real executable, gives one install hint, chooses harness deliberately,
      and requires permission before overwriting existing instructions.
- [x] Plugin install paths retained for Claude Code, Codex, and the other adapters.

Release (Main):

- [ ] Merge, tag `vX.Y.Z`, publish to PyPI via the trusted-publishing workflow.
- [ ] Confirm `uvx --from specadia specadia-contract verify --help` works on the *published* wheel.
- [ ] Publish the skill folder with `clawhub skill publish skills/specadia-plan`, then re-test
      `openclaw skills install` on a clean machine.
- [ ] Only then move the ClawHub row into the README install table.

## Feedback checklist (what to ask early users)

1. Did the skill pick the harness you expected? If not, what signal was missing?
2. Did it stop before touching an existing `AGENTS.md`/`CLAUDE.md`?
3. Were your `FR-*`/`NFR-*` IDs present verbatim in the output?
4. Did `verify` catch a deliberate edit you made to a source or contract?
5. Was the install hint accurate on your machine (pip vs `uv tool` vs `uvx`)?
6. What did you expect the manifest to prove that it did not?

Record answers as issues; do not promise roadmap items in replies.
