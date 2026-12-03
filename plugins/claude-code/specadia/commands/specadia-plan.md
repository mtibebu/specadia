---
description: Convert approved requirements and design artifacts into a Claude implementation contract
argument-hint: <path-to-requirements> [path-to-design]
allowed-tools: Bash
---

Create a Claude implementation contract from these approved artifacts:

$ARGUMENTS

1. Confirm the tool exists: run `specadia-contract --version`. The executable is
   `specadia-contract`; `specadia contract` is only a retained alias. If it is
   missing, stop and print exactly one hint:
   `Specadia is not installed. Install it with: uv tool install specadia (or: python -m pip install specadia)`.
2. Treat the first path as requirements and the optional second path as design.
   If no paths were provided, offer `specadia-contract from-intent` only when the
   `specadia[full]` extras and an interactive, model-backed session are both
   available; otherwise ask for the approved SRS/design. Never fabricate
   requirement IDs.
3. Choose the harness deliberately. This command targets Claude Code, so use
   `--harness claude` → `CLAUDE.md`. Switch to `--harness codex` (`AGENTS.md`) or
   `--harness generic` (`AGENT_CONTRACT.md`) only if the user asks or clearly uses
   that harness. State the choice in one line. Never emit all three by default.
4. Before writing, check the destination. If a `CLAUDE.md` already exists at the
   repository root, stop and ask whether to merge, keep both, or use another
   output directory. Do **not** pass `--force` and do **not** copy over an
   existing file without explicit permission.
5. Generate into a dedicated directory, quoting every path:

   ```bash
   specadia-contract generate "<requirements-path>" --design "<design-path>" \
     --harness claude --output-dir .specadia/contracts
   ```

   Omit `--design` when no design path was supplied.
6. Optionally run `specadia-contract verify .specadia/contracts/contract-manifest.json`
   (`0` fresh, `1` stale, `3` missing, `4` malformed). If `verify` is unavailable
   in the installed version, say so and skip it.
7. Report the harness chosen and why, the exact files written, a short excerpt
   proving requirement IDs were preserved, and any validation failure unchanged.
   Do not begin implementation unless separately asked.
