"""Verify the CI freshness gate distinguishes fresh, stale, missing, malformed.

The gate reads ``contract-manifest.json`` written by ``specadia-contract
generate`` and re-hashes every recorded source and contract. These tests pin
the classification and exit codes that CI pipelines consume, plus the explicit
resolution behavior for basename-recorded paths: the first existing candidate
by path precedence wins, so a stale intended input is never masked by a
different file that happens to carry the old hash.
"""

import json
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from specadia.contracts.cli import app as contract_app
from specadia.contracts.freshness import check_freshness
from specadia.contracts.freshness import EXIT_CODES
from specadia.contracts.freshness import STATUS_FRESH
from specadia.contracts.freshness import STATUS_MALFORMED
from specadia.contracts.freshness import STATUS_MISSING
from specadia.contracts.freshness import STATUS_STALE

SRS = """# Inventory Service

## Purpose

Track stock across warehouses.

## Functional Requirements

- FR-1: Users can receive stock.
- FR-2: Users can transfer stock between warehouses.
"""

DESIGN = """# Inventory Service Design

## Architecture

Use a transactional service with a relational database.
"""

runner = CliRunner()


def _generate(tmp_path: Path, name: str = "out") -> Path:
  """Generate a contract bundle and return its output directory."""
  spec = tmp_path / "srs.md"
  design = tmp_path / "design.md"
  spec.write_text(SRS, encoding="utf-8")
  design.write_text(DESIGN, encoding="utf-8")
  out = tmp_path / name
  result = runner.invoke(
      contract_app,
      [
          "generate",
          str(spec),
          "--design",
          str(design),
          "--harness",
          "codex",
          "--output-dir",
          str(out),
      ],
  )
  assert result.exit_code == 0, result.output
  return out


def test_fresh_bundle_reports_fresh_and_exit_zero(tmp_path: Path):
  out = _generate(tmp_path)

  report = check_freshness(out / "contract-manifest.json")

  assert report.status == STATUS_FRESH
  assert report.ok
  assert report.exit_code == 0
  assert {check.kind for check in report.checks} == {"source", "contract"}
  assert all(check.ok for check in report.checks)


def test_changed_source_is_stale_and_exit_one(tmp_path: Path):
  out = _generate(tmp_path)
  (tmp_path / "srs.md").write_text(SRS + "\n- FR-3: Users can archive stock.\n", encoding="utf-8")

  report = check_freshness(out / "contract-manifest.json")

  assert report.status == STATUS_STALE
  assert report.exit_code == 1
  stale = [check for check in report.checks if check.status == STATUS_STALE]
  assert [check.recorded_path for check in stale] == ["srs.md"]
  # The contract output itself is untouched, so only the input is stale.
  assert any(check.kind == "contract" and check.ok for check in report.checks)


def test_hand_edited_contract_is_stale(tmp_path: Path):
  out = _generate(tmp_path)
  agents = out / "AGENTS.md"
  agents.write_text(agents.read_text(encoding="utf-8") + "\nExtra text.\n", encoding="utf-8")

  report = check_freshness(out / "contract-manifest.json")

  assert report.status == STATUS_STALE
  assert [check.recorded_path for check in report.checks if not check.ok] == ["AGENTS.md"]


def test_missing_manifest_is_missing_and_exit_three(tmp_path: Path):
  report = check_freshness(tmp_path / "absent" / "contract-manifest.json")

  assert report.status == STATUS_MISSING
  assert report.exit_code == 3
  assert report.checks == []
  assert "manifest not found" in report.problems[0]


def test_missing_recorded_artifact_is_missing(tmp_path: Path):
  out = _generate(tmp_path)
  (tmp_path / "design.md").unlink()

  report = check_freshness(out / "contract-manifest.json")

  assert report.status == STATUS_MISSING
  assert report.exit_code == 3
  missing = [check for check in report.checks if check.status == STATUS_MISSING]
  assert missing[0].recorded_path == "design.md"
  assert missing[0].actual_sha256 is None


@pytest.mark.parametrize(
    ("payload", "needle"),
    [
        ("{not json", "not valid JSON"),
        ("[]", "root must be a JSON object"),
        (json.dumps({"schema_version": "1.0"}), "must be a list"),
        (
            json.dumps(
                {
                    "schema_version": "1.0",
                    "sources": [{"kind": "spec", "path": "srs.md", "sha256": "nothex"}],
                    "contracts": [],
                }
            ),
            "invalid sha256",
        ),
        (
            # 64 hex characters followed by trailing junk: a prefix match would
            # accept this, so the digest check must be a full match.
            json.dumps(
                {
                    "schema_version": "1.0",
                    "sources": [
                        {"kind": "spec", "path": "srs.md", "sha256": "a" * 64 + "!"}
                    ],
                    "contracts": [],
                }
            ),
            "invalid sha256",
        ),
        (
            json.dumps({"schema_version": "99", "sources": [], "contracts": []}),
            "unsupported schema_version",
        ),
    ],
)
def test_malformed_manifest_is_malformed_and_exit_four(
    tmp_path: Path, payload: str, needle: str
):
  manifest = tmp_path / "contract-manifest.json"
  manifest.write_text(payload, encoding="utf-8")

  report = check_freshness(manifest)

  assert report.status == STATUS_MALFORMED
  assert report.exit_code == 4
  assert any(needle in problem for problem in report.problems)


def test_base_dir_resolves_basenames_when_manifest_moved(tmp_path: Path):
  out = _generate(tmp_path)
  moved = tmp_path / "shared"
  shutil.move(str(out), str(moved))

  report = check_freshness(moved / "contract-manifest.json", base_dir=tmp_path)
  assert report.status == STATUS_FRESH


def test_base_dir_is_authoritative_for_sources(tmp_path: Path):
  # The generation directory still holds a matching srs.md, so a hash-preferring
  # resolver would report fresh. --base-dir must win and surface the real drift.
  out = _generate(tmp_path)
  inputs = tmp_path / "inputs"
  inputs.mkdir()
  (inputs / "srs.md").write_text(
      SRS + "\n- FR-9: Users can reconcile counts.\n", encoding="utf-8"
  )
  (inputs / "design.md").write_text(DESIGN, encoding="utf-8")

  report = check_freshness(out / "contract-manifest.json", base_dir=inputs)

  assert report.status == STATUS_STALE
  source = next(check for check in report.checks if check.recorded_path == "srs.md")
  assert source.status == STATUS_STALE
  assert source.resolved_path == str((inputs / "srs.md").resolve())
  design = next(check for check in report.checks if check.recorded_path == "design.md")
  assert design.ok


def test_base_dir_does_not_relocate_contracts(tmp_path: Path):
  # Contracts are written beside the manifest. A shadow copy under --base-dir
  # must not be consulted, even when it still carries the recorded bytes.
  out = _generate(tmp_path)
  inputs = tmp_path / "inputs"
  inputs.mkdir()
  (inputs / "srs.md").write_text(SRS, encoding="utf-8")
  (inputs / "design.md").write_text(DESIGN, encoding="utf-8")
  shutil.copyfile(out / "AGENTS.md", inputs / "AGENTS.md")
  (out / "AGENTS.md").write_text(
      (out / "AGENTS.md").read_text(encoding="utf-8") + "\nHand edit.\n",
      encoding="utf-8",
  )

  report = check_freshness(out / "contract-manifest.json", base_dir=inputs)

  assert report.status == STATUS_STALE
  contract = next(check for check in report.checks if check.kind == "contract")
  assert contract.resolved_path == str((out / "AGENTS.md").resolve())


def test_basename_sources_resolve_beside_generation_not_manifest_dir(tmp_path: Path):
  # Generation writes the manifest into out/ while reading sources from tmp_path/,
  # so a bare "srs.md" must be found in tmp_path/ without any --base-dir.
  out = _generate(tmp_path)

  report = check_freshness(out / "contract-manifest.json")

  assert report.status == STATUS_FRESH
  source = next(check for check in report.checks if check.recorded_path == "srs.md")
  assert source.resolved_path == str((tmp_path / "srs.md").resolve())


def test_stale_source_is_not_masked_by_matching_shadow(tmp_path: Path):
  # out/ sits inside tmp_path, so the manifest's parent-parent candidate
  # (tmp_path/srs.md) is the intended source. A shadow beside the manifest still
  # holds the recorded bytes; the gate must report the intended source as stale.
  out = _generate(tmp_path)
  shutil.copyfile(tmp_path / "srs.md", out / "srs.md")
  (tmp_path / "srs.md").write_text(
      SRS + "\n- FR-7: Users can merge duplicate stock rows.\n", encoding="utf-8"
  )

  report = check_freshness(out / "contract-manifest.json")

  assert report.status == STATUS_STALE
  source = next(check for check in report.checks if check.recorded_path == "srs.md")
  assert source.status == STATUS_STALE
  assert source.resolved_path == str((tmp_path / "srs.md").resolve())
  # The contract output itself is untouched.
  assert all(check.ok for check in report.checks if check.kind == "contract")


def test_explicit_source_override_resolves_specific_entry(tmp_path: Path):
  out = _generate(tmp_path)
  relocated = tmp_path / "relocated"
  relocated.mkdir()
  (relocated / "srs.md").write_text(SRS, encoding="utf-8")

  report = check_freshness(
      out / "contract-manifest.json",
      overrides={"srs.md": str(relocated / "srs.md")},
  )

  assert report.status == STATUS_FRESH
  override = next(check for check in report.checks if check.recorded_path == "srs.md")
  assert override.resolved_path == str(relocated / "srs.md")


def test_invalid_override_is_malformed(tmp_path: Path):
  out = _generate(tmp_path)

  report = check_freshness(out / "contract-manifest.json", overrides=["srs.md"])

  assert report.status == STATUS_MALFORMED
  assert any("RECORDED_PATH=REAL_PATH" in problem for problem in report.problems)


def test_cli_verify_exit_codes_and_json(tmp_path: Path):
  out = _generate(tmp_path)
  manifest = out / "contract-manifest.json"

  fresh = runner.invoke(contract_app, ["verify", str(manifest)])
  assert fresh.exit_code == 0, fresh.output
  assert "fresh" in fresh.output

  payload = runner.invoke(contract_app, ["verify", str(manifest), "--json"])
  assert payload.exit_code == 0
  decoded = json.loads(payload.output)
  assert decoded["status"] == STATUS_FRESH
  assert decoded["ok"] is True
  assert decoded["manifest"] == str(manifest)

  (tmp_path / "srs.md").write_text(SRS + "\n- FR-4: Users can export.\n", encoding="utf-8")
  stale = runner.invoke(contract_app, ["verify", str(manifest)])
  assert stale.exit_code == EXIT_CODES[STATUS_STALE]
  assert "stale" in stale.output

  absent = runner.invoke(contract_app, ["verify", str(tmp_path / "nope.json")])
  assert absent.exit_code == EXIT_CODES[STATUS_MISSING]

  bad = tmp_path / "bad.json"
  bad.write_text("{oops", encoding="utf-8")
  malformed = runner.invoke(contract_app, ["verify", str(bad)])
  assert malformed.exit_code == EXIT_CODES[STATUS_MALFORMED]


def test_cli_verify_accepts_repeated_source_mapping(tmp_path: Path):
  out = _generate(tmp_path)
  elsewhere = tmp_path / "elsewhere"
  elsewhere.mkdir()
  (elsewhere / "srs.md").write_text(SRS, encoding="utf-8")
  (elsewhere / "design.md").write_text(DESIGN, encoding="utf-8")

  result = runner.invoke(
      contract_app,
      [
          "verify",
          str(out / "contract-manifest.json"),
          "--source",
          f"srs.md={elsewhere / 'srs.md'}",
          "--source",
          f"design.md={elsewhere / 'design.md'}",
      ],
  )

  assert result.exit_code == 0, result.output


def test_verify_is_exposed_on_public_module_and_help():
  from specadia.contracts import cli as public_cli

  assert hasattr(public_cli, "verify_contract_sources")
  help_result = runner.invoke(contract_app, ["--help"])
  assert "verify" in help_result.output
