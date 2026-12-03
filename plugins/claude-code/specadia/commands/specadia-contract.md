---
description: Generate a Claude implementation contract from an existing SRS and optional design
argument-hint: <path-to-srs> [path-to-design]
allowed-tools: Bash
---

Generate a Claude Code implementation contract from the documents named in:

$ARGUMENTS

1. Confirm the tool exists: run `specadia-contract --version`. The executable is
   `specadia-contract`; `specadia contract` is only a retained alias. If it is
   missing, stop and print exactly one hint:
   `Specadia is not installed. Install it with: uv tool install specadia (or: python -m pip install specadia)`.
2. Treat the first path as the SRS and the optional second path as the design
   document. Do not fabricate requirement IDs; traceability depends on IDs the
   documents already carry.
3. Choose the harness deliberately. This command targets Claude Code, so use
   `--harness claude` → `CLAUDE.md`. Switch to `--harness codex` → `AGENTS.md` or
   `--harness generic` → `AGENT_CONTRACT.md` only if the user asks or clearly uses
   that harness. State the choice in one line. Never emit all harnesses.
4. Before writing, check the destination. If a `CLAUDE.md` already exists at the
   repository root, stop and ask whether to merge, keep both, or use another
   output directory. Do not overwrite existing output and do not pass `--force`
   without explicit permission.
5. Generate:

   ```bash
   specadia-contract generate "<path-to-srs>" --harness claude \
     --design "<path-to-design>" --output-dir .specadia/contracts
   ```

   Omit `--design` when no design path was supplied.
6. Optionally run `specadia-contract verify .specadia/contracts/contract-manifest.json`
   (`0` fresh, `1` stale, `3` missing, `4` malformed). If `verify` is unavailable
   in the installed version, say so and skip it.
7. Summarize the output contract and traceability artifacts, including their
   paths and a short excerpt proving requirement IDs were preserved.
