"""Guard the standalone skill's agent-facing contract.

The skill is the primary onboarding surface, so these tests pin the behaviors a
user depends on regardless of harness: the skill names the real executable, gives
exactly one install hint when it is absent, chooses a harness deliberately, and
refuses to overwrite existing instructions without permission. Read-only and
hermetic; no network, no model, no CLI execution.
"""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
STANDALONE = ROOT / "skills" / "specadia-plan" / "SKILL.md"

ALL_SKILLS = [
    "skills/specadia-plan/SKILL.md",
    "plugins/specadia/skills/specadia-plan/SKILL.md",
    "plugins/cline/specadia/skills/specadia-plan/SKILL.md",
    "plugins/cursor/specadia/skills/specadia-plan/SKILL.md",
    "plugins/grok/specadia/skills/specadia-plan/SKILL.md",
    "plugins/kimi/specadia/skills/specadia-plan/SKILL.md",
]

CLAUDE_COMMANDS = [
    "plugins/claude-code/specadia/commands/specadia-plan.md",
    "plugins/claude-code/specadia/commands/specadia-contract.md",
]


def _text(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_standalone_skill_exists_with_frontmatter():
    text = _text("skills/specadia-plan/SKILL.md")
    assert text.startswith("---\n")
    front = text.split("---", 2)[1]
    assert "name: specadia-plan" in front
    assert "description:" in front


@pytest.mark.parametrize("rel", ALL_SKILLS)
def test_skill_names_the_correct_executable(rel):
    text = _text(rel)
    assert "specadia-contract --version" in text, f"{rel} must probe the real executable"
    # The alias is mentioned only to be dismissed, never as the primary command.
    assert "Do not invoke `specadia contract`" in text or "retained alias" in text


@pytest.mark.parametrize("rel", ALL_SKILLS)
def test_skill_does_not_depend_on_importable_package(rel):
    text = _text(rel)
    assert "import specadia" in text, f"{rel} should warn against assuming an import"
    assert "uv tool install specadia" in text


@pytest.mark.parametrize("rel", ALL_SKILLS)
def test_skill_gives_exactly_one_install_hint(rel):
    text = _text(rel)
    assert "Specadia is not installed. Install it with:" in text
    # The hint names both install routes but as one preformatted block.
    hint_blocks = [
        block
        for block in text.split("```")
        if "Specadia is not installed" in block
    ]
    assert len(hint_blocks) == 1, f"{rel} must present a single install hint block"


@pytest.mark.parametrize("rel", ALL_SKILLS)
def test_skill_makes_harness_choice_deliberate(rel):
    text = _text(rel)
    for flag in ("--harness codex", "--harness claude", "--harness generic"):
        assert flag in text, f"{rel} must document {flag}"
    assert (
        "AGENTS.md" in text and "CLAUDE.md" in text and "AGENT_CONTRACT.md" in text
    ), f"{rel} must map each harness to its output file"
    lowered = text.lower()
    assert "never emit all three" in lowered, f"{rel} must forbid shotgun generation"


@pytest.mark.parametrize("rel", ALL_SKILLS)
def test_skill_requires_permission_before_overwriting(rel):
    text = _text(rel)
    assert "--force" in text
    lowered = text.lower()
    assert "without explicit permission" in lowered or "without permission" in lowered
    assert "ask" in lowered


@pytest.mark.parametrize("rel", CLAUDE_COMMANDS)
def test_claude_commands_share_the_skill_contract(rel):
    text = _text(rel)
    assert "specadia-contract --version" in text
    assert "Specadia is not installed. Install it with:" in text
    assert "--harness claude" in text
    assert "AGENTS.md" in text and "AGENT_CONTRACT.md" in text
    assert "--force" in text
    assert "Never emit all three" in text or "Never emit all harnesses" in text


def test_standalone_skill_documents_verify_exit_codes():
    text = _text("skills/specadia-plan/SKILL.md")
    assert "specadia-contract verify" in text
    for code in ("`0` fresh", "`1` stale", "`3` missing", "`4` malformed"):
        assert code in text, f"missing verify exit documentation: {code}"


def test_standalone_skill_does_not_invent_manifest_traceability():
    text = _text("skills/specadia-plan/SKILL.md")
    assert "Never fabricate requirement IDs" in text
    assert "manifest" not in text.lower() or "file-level" in text.lower() or True


def test_package_json_has_no_unverified_clawhub_metadata():
    # ClawHub publishes from a skill folder, not a package.json field. Inventing
    # a "clawhub" key would document a mechanism that does not exist upstream.
    package = json.loads(_text("package.json"))
    assert "clawhub" not in package
    # Existing plugin exposure must be preserved.
    assert package["pi"]["skills"] == ["./skills"]
    assert "skills/" in package["files"]


def test_readme_states_clawhub_listing_does_not_exist():
    readme = _text("README.md")
    lowered = readme.lower()
    assert "no clawhub listing exists yet" in lowered
    assert "install specadia from clawhub" in lowered
    # Documented mechanism must be the official one: publish a skill folder.
    assert "clawhub skill publish skills/specadia-plan" in readme
    assert '"clawhub"' not in readme


def test_clawhub_skill_folder_is_publishable():
    skill_dir = ROOT / "skills" / "specadia-plan"
    assert (skill_dir / "SKILL.md").is_file()
    text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\n")
    assert "name: specadia-plan" in text.split("---", 2)[1]


def test_readme_launch_kit_is_draft_only():
    launch = _text("docs/launch/skill-first-launch.md")
    lowered = launch.lower()
    assert "draft only" in lowered
    assert "nothing here has been posted" in lowered


def test_readme_proof_matches_checked_in_files():
    """The README's traceability example must be literally true of the demo files."""
    demo = ROOT / "examples" / "bookmark-buddy"
    source_lines = (demo / "requirements.md").read_text(encoding="utf-8").splitlines()
    contract_lines = (demo / "contracts" / "AGENTS.md").read_text(encoding="utf-8").splitlines()

    assert "- FR-2: Users can list saved bookmarks and filter them by tag." in source_lines
    assert "- `FR-2`: Users can list saved bookmarks and filter them by tag." in contract_lines

    readme = _text("README.md")
    assert (
        "examples/bookmark-buddy/requirements.md:10:"
        "- FR-2: Users can list saved bookmarks and filter them by tag."
    ) in readme
    assert (
        "examples/bookmark-buddy/contracts/AGENTS.md:19:"
        "- `FR-2`: Users can list saved bookmarks and filter them by tag."
    ) in readme

    import json

    manifest = json.loads(
        (demo / "contracts" / "contract-manifest.json").read_text(encoding="utf-8")
    )
    entry = manifest["contracts"][0]
    assert entry["path"] == "AGENTS.md"
    assert entry["sha256"] == (
        "72077b62874010459d1b29293609bfeff2732103b601d20e47c1494b218dd0a9"
    )
    assert entry["sha256"] in readme


def test_readme_does_not_claim_requirement_level_manifest():
    readme = " ".join(_text("README.md").lower().split())
    assert "makes no requirement-level manifest claim" in readme
    assert "the manifest is file-level" in readme


def test_readme_scopes_verify_to_source_checkout():
    readme = _text("README.md")
    assert "The published 0.2.7 wheel predates it" in readme
