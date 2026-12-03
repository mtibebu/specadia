# Specadia

**From approved design to implementation-ready coding-agent contracts.**

Specadia is the public successor companion to
[README-MAS](https://github.com/NU-Academics/read-mas), the predecessor (upstream)
requirements-and-design system. READ-MAS produces requirements and system-design artifacts;
Specadia converts approved artifacts into deterministic, traceable contracts for coding-agent
harnesses and supplies thin plugin or skill adapters for those harnesses.

Specadia does not start an implementation agent and does not claim that generated code satisfies
the design. It prepares the handoff: harness instructions, source hashes, and requirement-level
traceability that reviewers can inspect before implementation begins.

## Start with the skill

The quickest way to use Specadia is to give a coding agent the skill, not to memorize CLI flags.
The skill teaches the agent to pick the right harness file, keep every requirement ID intact, and
refuse to clobber instructions a repository already owns.

| Harness | Install | Then ask for |
|---|---|---|
| Claude Code | `claude plugin marketplace add https://github.com/mtibebu/specadia.git` then `claude plugin install specadia@specadia --scope user` | `/specadia:specadia-plan <requirements> [design]` |
| Codex | `codex plugin marketplace add https://github.com/mtibebu/specadia.git` then `codex plugin add specadia@personal` | `$specadia-plan` |
| Cline, Cursor, Kimi, Grok | copy or link `plugins/<harness>/specadia/skills/specadia-plan/` into that harness's skills directory | `specadia-plan` |
| Anything else | use the standalone skill at [`skills/specadia-plan/SKILL.md`](skills/specadia-plan/SKILL.md) | point the agent at an SRS and optional design |

The skill always drives the same executable, `specadia-contract`, and chooses the harness file
deliberately:

- **Codex** → `AGENTS.md`
- **Claude Code** → `CLAUDE.md`
- **Any other or unknown harness** → `AGENT_CONTRACT.md` (`--harness generic`)

It never assumes the Python package is importable, never guesses a harness, and never overwrites
an existing `AGENTS.md` or `CLAUDE.md` in your repository without asking first.

## Quickstart (credential-free)

No account, no model, no network service — only PyPI and two local Markdown files. This exact
sequence is tested against the published `specadia` 0.2.7 in a clean `uv` environment.

```bash
# 1. Write an SRS with stable requirement IDs.
cat > requirements.md <<'EOF'
# Bookmark Buddy

## Functional Requirements

- FR-1: Users can save a bookmark with a URL, optional title, and tags.
- FR-2: Users can list saved bookmarks and filter them by tag.
EOF

# 2. Install and run without touching a global environment.
uvx --from specadia specadia-contract generate requirements.md \
  --harness codex \
  --output-dir contracts

# 3. Inspect the handoff.
cat contracts/AGENTS.md
cat contracts/contract-manifest.json
```

`uv` is optional. The equivalent `pip` path is:

```bash
python -m pip install specadia
specadia-contract generate requirements.md --harness codex --output-dir contracts
```

`generate` never modifies your sources and never edits a repository-root `AGENTS.md` or
`CLAUDE.md`. It writes into `--output-dir` (default `.specadia/contracts`) and refuses to
overwrite its own earlier output unless `--force` is passed. Review the result, then copy or merge
it into your repository on purpose.

## Proof: what traceability actually looks like

Requirement-level traceability lives in the generated Markdown, not in the manifest. The manifest
is file-level. Both are shown below from the checked-in
[Bookmark Buddy demo](examples/bookmark-buddy/README.md), which is itself verified by tests.

Requirement `FR-2` survives the conversion verbatim, so a reviewer can match it to the source:

```bash
$ grep -n 'FR-2' examples/bookmark-buddy/requirements.md examples/bookmark-buddy/contracts/AGENTS.md
examples/bookmark-buddy/requirements.md:10:- FR-2: Users can list saved bookmarks and filter them by tag.
examples/bookmark-buddy/contracts/AGENTS.md:19:- `FR-2`: Users can list saved bookmarks and filter them by tag.
```

The manifest separately records one SHA-256 per input and per output file — a digest you can
recompute, not a requirement table:

```json
"contracts": [
  {
    "harness": "codex",
    "path": "AGENTS.md",
    "sha256": "72077b62874010459d1b29293609bfeff2732103b601d20e47c1494b218dd0a9"
  }
]
```

So the two claims are distinct and both checkable: *this requirement text is preserved* (Markdown)
and *this exact artifact was produced from these exact inputs* (hashes). Specadia makes no
requirement-level manifest claim.

## Verify contracts in CI

A manifest is only useful if you can tell when it has drifted. `specadia-contract verify` re-hashes
every source and contract recorded in a manifest and exits with a status a CI job can act on.

```bash
specadia-contract verify contracts/contract-manifest.json
```

| Exit | Status | Meaning |
|---|---|---|
| `0` | `fresh` | Every recorded source and contract exists and matches its hash. |
| `1` | `stale` | Files exist but a hash differs — an input changed or a contract was edited. |
| `3` | `missing` | The manifest, or a recorded artifact, does not exist. |
| `4` | `malformed` | The manifest is unreadable, not JSON, or not the documented shape. |

Use `--json` for machine-readable output:

```bash
specadia-contract verify contracts/contract-manifest.json --json
```

Example CI step:

```yaml
- run: uvx --from specadia specadia-contract verify contracts/contract-manifest.json --json
```

Because generated manifests record bare basenames (so sharing one never leaks your checkout path),
`verify` resolves each source at the first existing path in a fixed order: the generation directory,
then the manifest's directory, then the working directory. It reports that first match honestly —
a stale intended source is stale even if some other copy still has the old bytes. Contracts always
resolve beside the manifest. When the layout is unusual, be explicit instead of relying on order:

```bash
specadia-contract verify shared/contract-manifest.json --base-dir path/to/inputs
specadia-contract verify contracts/contract-manifest.json \
  --source requirements.md=docs/requirements.md
```

> `verify` ships with the source checkout today. The published 0.2.7 wheel predates it, so pin the
> version you actually test: `uvx --from specadia specadia-contract verify ...` once a release
> includes it, or run it from this checkout with `uv run specadia-contract verify ...` now.

## Install

Specadia supports Python 3.12 and 3.13.

```bash
python -m pip install specadia
```

For a source checkout:

```bash
git clone https://github.com/mtibebu/specadia.git
cd specadia
uv python install 3.13
uv sync --all-extras
source .venv/bin/activate
```

`--all-extras` installs the `full`, `test`, and `dev` extras together. A bare
`python3.13` / `python -m pytest` / `python -m build` does **not** include `pytest`,
`build`, or `twine`, because those live only in the `test` and `dev` extras; you
must install the extras first (or use `uv run` as shown under
[Development](#development)).

A conventional venv fallback is also supported:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[full,test,dev]"
```

Use `.venv/bin/python` (or the activated env) consistently for all subsequent
`python` commands so `pytest`, `build`, and `twine` resolve from the same
environment.

`.python-version` selects a supported minor (3.12 or 3.13), not an exact patch, so pyenv/asdf/uv
resolve any installed patch of that minor.

The core wheel intentionally has no Google ADK dependency. It installs only deterministic
contract generation and diagnostics. Produce or approve requirements and designs separately,
then pass those files to Specadia.

## What it produces

Given an SRS Markdown file and an optional design Markdown file, Specadia emits:

- `AGENTS.md` for Codex;
- `CLAUDE.md` for Claude Code;
- `AGENT_CONTRACT.md` for a generic coding harness;
- `contract-manifest.json` with source and output SHA-256 hashes.

The repository also contains adapters for Claude Code, Codex, Cursor, Cline, Kimi, Grok, Devin,
GitHub Copilot, Factory Droid, Qwen Code, OpenCode, Pi, and Antigravity. The Python CLI remains the
canonical contract engine; adapters call or instruct that engine rather than duplicating it.

## Generate from natural-language intent

The `specadia-contract from-intent` command turns a natural-language product intent into an SRS
and system design through a human-in-the-loop (HITL) agent pipeline, then emits coding-agent
contracts from the approved artifacts. This path depends on the optional agent stack:

```bash
python -m pip install "specadia[full]"
specadia-contract from-intent "Build a todo app" --harness codex
```

Progress is staged through Collector, Analyzer, Specifier, Designer, and Documenter agents, with
interactive approval/refinement at each quality gate. Saved HITL runs can be listed and resumed:

```bash
specadia-contract runs --sessions-dir .specadia/sessions
specadia-contract from-intent "Build a todo app" --run-id todo --resume
```

The core wheel deliberately omits the agent stack, so `from-intent` is unavailable there. If a
core-only install (or the `.[test]` environment without `google-adk`) invokes `from-intent`, the
CLI fails cleanly with a single hint rather than a traceback:

```
Natural-language intent-to-contract requires the agent extras. Install with: pip install "specadia[full]"
```

The deterministic `generate` and `runs` commands remain dependency-free and work in the core wheel.

## Generate a contract

The canonical contract-generation command is `specadia-contract generate`:

```bash
specadia-contract generate requirements.md \
  --design design.md \
  --harness codex \
  --output-dir .specadia/contracts
```

Generate several harness formats in one run:

```bash
specadia-contract generate requirements.md \
  --design design.md \
  --harness codex \
  --harness claude \
  --harness generic
```

> Note: the primary CLI subcommand `specadia contract ...` is a retained alias that
> behaves identically to `specadia-contract generate ...`. Both resolve to the same
> `generate_contract` command and accept the same options.

Existing output files are preserved unless `--force` is supplied. Review generated instructions
before placing them at a target repository root. If a repository already has `AGENTS.md` or
`CLAUDE.md`, merge the instructions deliberately instead of overwriting project policy.

Useful checks:

```bash
specadia --version
specadia doctor --model ollama/qwen3 --no-network
specadia-contract --help
```

## Demo

See the [Bookmark Buddy demo](examples/bookmark-buddy/README.md) for a self-contained,
credential-free walkthrough of intent → contract and determinism checks.

[Watch the two-minute demo](examples/bookmark-buddy/assets/specadia-bookmark-buddy-demo.mp4).

## Harness adapters

### Claude Code

```bash
claude plugin marketplace add https://github.com/mtibebu/specadia.git
claude plugin install specadia@specadia --scope user
```

Use `/specadia:specadia-contract` with existing requirements and design artifacts.

### Codex

```bash
codex plugin marketplace add https://github.com/mtibebu/specadia.git
codex plugin add specadia@personal
```

Invoke `$specadia-plan` and provide the approved input artifact paths.

### Other adapters

Adapter manifests and skills live under [`plugins/`](plugins/) and the harness-specific hidden
directories at the repository root. Their installation formats differ, but they share the same
contract boundary: design artifacts in, reviewable harness instructions out.

Examples using repository coordinates:

```bash
qwen extensions install mtibebu/specadia:specadia
pi install git:github.com/mtibebu/specadia
```

## ClawHub

ClawHub is the public registry for OpenClaw skills and plugins. Its skill publish flow takes a
local folder that contains `SKILL.md`:

```bash
clawhub skill publish skills/specadia-plan --slug specadia-plan --name "Specadia Plan"
```

Specadia has such a folder: [`skills/specadia-plan/`](skills/specadia-plan/), a self-contained
`SKILL.md` with no bundled code. It needs no extra package metadata. No ClawHub listing exists yet,
so do not say "install Specadia from ClawHub" until a maintainer has published one.

What is ready today:

- the publishable `skills/specadia-plan/` folder (the layout `clawhub skill publish` expects);
- an executable-independent skill that resolves `specadia-contract` on `PATH` and prints a clear
  install hint when it is absent. It is also exposed to other harnesses through the existing
  `package.json` `files` and `pi.skills` entries, which are unrelated to ClawHub.

What still blocks a real listing (maintainer actions, not part of the code change):

1. Publish a release that contains `verify`, so the skill's CI guidance matches the wheel.
2. Run `clawhub login` and publish `skills/specadia-plan` with a pinned `--version`.
3. Verify `openclaw skills install` from a clean machine, then add the install line to the table
   above.

Launch copy and a feedback checklist live in
[`docs/launch/skill-first-launch.md`](docs/launch/skill-first-launch.md). They are drafts for
maintainers; nothing has been posted or sent.

## Development

Prefer uv so every command runs against the same managed interpreter with the
full set of extras (`full`, `test`, and `dev` — including `build` and `twine`):

```bash
uv python install 3.13
uv sync --all-extras
uv run python -m pytest -q
uv run python -m build
uv run python -m twine check dist/*
```

If your shell does not expand `dist/*` (or no artifacts exist yet), run `uv run python -m build`
first, then pass the matched files explicitly, e.g.
`uv run python -m twine check dist/*` or `uv run python -m twine check $(ls dist | sed 's#^#dist/#')`.

The conventional venv equivalent is `python -m pip install -e ".[full,test,dev]"` followed by
`python -m pytest -q`, `python -m build`, and `python -m twine check dist/*` — the uv-first path
above is preferred and must include `build`/`twine` via `--all-extras`.

CI tests Python 3.12 and 3.13, builds both distribution formats, checks wheel contents against an
allowlist, runs the installed core CLIs in an environment without Google ADK, and verifies that
generated contracts stay fresh against their manifest.

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution and release-check instructions,
[SECURITY.md](SECURITY.md) for private vulnerability reporting, and
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for community expectations.

## License

Apache License 2.0. See [LICENSE](LICENSE).
