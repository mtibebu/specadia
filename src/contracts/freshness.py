"""Verify that generated contracts still match their sources and manifest.

`specadia-contract generate` records the SHA-256 of every input and output in
``contract-manifest.json``. This module turns that record into a reproducible
CI gate: every recorded artifact is re-hashed and compared, and the result is
classified so a pipeline can tell a stale contract from a missing or corrupt
manifest.

Distinctions that callers depend on:

``fresh``
    All recorded sources and contracts exist and hash to the manifest value.
``stale``
    All recorded artifacts exist but at least one hash differs, i.e. the inputs
    changed after generation (or the contract was hand-edited).
``missing``
    The manifest itself, or at least one recorded artifact, does not exist.
``malformed``
    The manifest is unreadable, not JSON, or does not have the documented shape.

Paths recorded by the generator are deliberately reduced to basenames so that
manifests shared with coding agents never leak local checkout layouts. A bare
recorded path is therefore *not* reliably relative to the manifest directory:
the generator runs with the inputs in one directory and writes the manifest to
another. Resolution is per artifact kind, and the first *existing* candidate wins
by path precedence. A later candidate whose hash happens to match is never
chosen over an earlier one, because doing so would report a stale intended input
as fresh whenever an unrelated shadow copy happens to carry the old bytes.

Sources resolve in this order:

1. an explicit ``--source RECORDED=REAL_PATH`` override (applies to sources
   and contracts);
2. ``--base-dir`` when supplied, which is authoritative: no other directory is
   consulted for sources;
3. otherwise the manifest directory's parent, then the manifest directory
   itself, then the working directory. The first two cover the common layouts
   where ``generate`` writes ``<inputs>/<out>/contract-manifest.json`` or runs
   from the inputs directory.

Absent an override, contracts resolve only beside the manifest, because
``generate`` writes them there. ``--base-dir`` deliberately does not relocate
contracts; use ``--source BASENAME=REAL_PATH`` if a contract was moved.

If the selected candidate's hash does not match, the artifact is ``stale`` even
if another candidate elsewhere still holds the recorded bytes.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from dataclasses import field
from pathlib import Path

SUPPORTED_SCHEMA_VERSION = "1.0"

STATUS_FRESH = "fresh"
STATUS_STALE = "stale"
STATUS_MISSING = "missing"
STATUS_MALFORMED = "malformed"

# Exit codes chosen to avoid 2, which Click reserves for CLI usage errors.
EXIT_CODES = {
    STATUS_FRESH: 0,
    STATUS_STALE: 1,
    STATUS_MISSING: 3,
    STATUS_MALFORMED: 4,
}

_SHA256 = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class ArtifactCheck:
  """One recorded artifact compared against its manifest hash."""

  kind: str
  recorded_path: str
  resolved_path: str
  expected_sha256: str
  actual_sha256: str | None
  status: str

  @property
  def ok(self) -> bool:
    return self.status == STATUS_FRESH

  def to_dict(self) -> dict[str, object]:
    return {
        "kind": self.kind,
        "path": self.recorded_path,
        "resolved_path": self.resolved_path,
        "expected_sha256": self.expected_sha256,
        "actual_sha256": self.actual_sha256,
        "status": self.status,
    }


@dataclass(frozen=True)
class FreshnessReport:
  """Aggregate freshness verdict for one manifest."""

  manifest_path: str
  status: str
  checks: list[ArtifactCheck] = field(default_factory=list)
  problems: list[str] = field(default_factory=list)

  @property
  def ok(self) -> bool:
    return self.status == STATUS_FRESH

  @property
  def exit_code(self) -> int:
    return EXIT_CODES[self.status]

  def to_dict(self) -> dict[str, object]:
    return {
        "manifest": self.manifest_path,
        "status": self.status,
        "ok": self.ok,
        "problems": list(self.problems),
        "checks": [check.to_dict() for check in self.checks],
    }

  def to_lines(self) -> list[str]:
    """Render a compact human-readable report for CLI output."""
    if self.status == STATUS_FRESH:
      sources = sum(1 for check in self.checks if check.kind == "source")
      contracts = sum(1 for check in self.checks if check.kind == "contract")
      return [
          f"fresh: {sources} source(s) and {contracts} contract(s) match "
          f"{self.manifest_path}"
      ]

    lines = [f"{self.status}: {self.manifest_path}"]
    lines.extend(f"  - {problem}" for problem in self.problems)
    for check in self.checks:
      if check.status == STATUS_FRESH:
        continue
      lines.append(f"  - {check.kind} {check.recorded_path}: {check.status}")
      if check.actual_sha256 is None:
        lines.append(f"      resolved: {check.resolved_path} (not found)")
      else:
        lines.append(f"      expected: {check.expected_sha256}")
        lines.append(f"      actual:   {check.actual_sha256}")
    return lines


def _sha256_file(path: Path) -> str:
  digest = hashlib.sha256()
  with path.open("rb") as handle:
    for chunk in iter(lambda: handle.read(1024 * 1024), b""):
      digest.update(chunk)
  return digest.hexdigest()


def _parse_overrides(overrides: list[str] | dict[str, str] | None) -> dict[str, Path]:
  """Parse ``RECORDED=REAL_PATH`` overrides (list or mapping form)."""
  parsed: dict[str, Path] = {}
  if not overrides:
    return parsed
  items = overrides.items() if isinstance(overrides, dict) else (
      _split_override(value) for value in overrides
  )
  for recorded, real in items:
    parsed[recorded] = Path(real).expanduser().resolve()
  return parsed


def _split_override(value: str) -> tuple[str, str]:
  if "=" not in value:
    raise ValueError(
        f"Invalid override {value!r}; expected RECORDED_PATH=REAL_PATH"
    )
  recorded, real = value.split("=", 1)
  if not recorded or not real:
    raise ValueError(
        f"Invalid override {value!r}; expected RECORDED_PATH=REAL_PATH"
    )
  return recorded, real


def _candidates(
    kind: str,
    recorded: str,
    manifest: Path,
    base_dir: Path | None,
    overrides: dict[str, Path],
) -> list[Path]:
  """Return ordered candidate locations for one recorded path.

  The list is precedence-ordered. Callers select the first candidate that
  exists; they must not search later candidates for a hash match.
  """
  if recorded in overrides:
    return [overrides[recorded]]
  recorded_path = Path(recorded)
  if recorded_path.is_absolute():
    return [recorded_path]
  if kind == "contract":
    # Contracts are written beside the manifest by design.
    return [(manifest.parent / recorded_path).resolve()]
  if base_dir is not None:
    # An explicit base directory is the authoritative source location.
    return [(base_dir / recorded_path).resolve()]
  roots = [manifest.parent.parent, manifest.parent, Path.cwd()]
  seen: list[Path] = []
  for root in roots:
    candidate = (Path(root) / recorded_path).resolve()
    if candidate not in seen:
      seen.append(candidate)
  return seen


def _malformed(report_path: Path, problems: list[str]) -> FreshnessReport:
  return FreshnessReport(
      manifest_path=str(report_path),
      status=STATUS_MALFORMED,
      problems=problems,
  )


def _entries(
    payload: dict[str, object],
    key: str,
    kind: str,
    problems: list[str],
) -> list[tuple[str, str]]:
  """Validate one manifest section and return ``(recorded_path, sha256)`` pairs."""
  raw = payload.get(key)
  if not isinstance(raw, list):
    problems.append(f"'{key}' must be a list")
    return []
  entries: list[tuple[str, str]] = []
  for index, entry in enumerate(raw):
    if not isinstance(entry, dict):
      problems.append(f"{key}[{index}] must be an object")
      continue
    recorded = entry.get("path")
    digest = entry.get("sha256")
    if not isinstance(recorded, str) or not recorded:
      problems.append(f"{key}[{index}] is missing a non-empty 'path'")
      continue
    if not isinstance(digest, str) or not _SHA256.fullmatch(digest.lower()):
      problems.append(f"{key}[{index}] '{recorded}' has an invalid sha256")
      continue
    if kind == "source" and not isinstance(entry.get("kind"), str):
      problems.append(f"{key}[{index}] '{recorded}' is missing 'kind'")
      continue
    if kind == "contract" and not isinstance(entry.get("harness"), str):
      problems.append(f"{key}[{index}] '{recorded}' is missing 'harness'")
      continue
    entries.append((recorded, digest.lower()))
  return entries


def check_freshness(
    manifest_path: Path | str,
    *,
    base_dir: Path | str | None = None,
    overrides: list[str] | dict[str, str] | None = None,
) -> FreshnessReport:
  """Compare every artifact recorded in ``manifest_path`` with its hash.

  Args:
    manifest_path: Path to ``contract-manifest.json``.
    base_dir: Authoritative directory for resolving recorded *sources*. It does
      not relocate contracts, which always resolve beside the manifest. Recorded
      paths may be bare basenames, so pass this explicitly when sources live
      somewhere other than the generation directory.
    overrides: ``RECORDED=REAL_PATH`` pairs that resolve specific entries
      regardless of ``base_dir``.
  """
  manifest = Path(manifest_path).expanduser()
  if not manifest.is_file():
    return FreshnessReport(
        manifest_path=str(manifest),
        status=STATUS_MISSING,
        problems=[f"manifest not found: {manifest}"],
    )

  try:
    payload = json.loads(manifest.read_text(encoding="utf-8"))
  except (OSError, UnicodeDecodeError) as error:
    return _malformed(manifest, [f"cannot read manifest: {error}"])
  except json.JSONDecodeError as error:
    return _malformed(manifest, [f"manifest is not valid JSON: {error}"])

  if not isinstance(payload, dict):
    return _malformed(manifest, ["manifest root must be a JSON object"])

  problems: list[str] = []
  schema = payload.get("schema_version")
  if schema != SUPPORTED_SCHEMA_VERSION:
    problems.append(
        f"unsupported schema_version {schema!r}; expected {SUPPORTED_SCHEMA_VERSION!r}"
    )

  sources = _entries(payload, "sources", "source", problems)
  contracts = _entries(payload, "contracts", "contract", problems)
  if not sources and not contracts:
    problems.append("manifest records no sources or contracts")
  if problems:
    return _malformed(manifest, problems)

  try:
    resolved_overrides = _parse_overrides(overrides)
  except ValueError as error:
    return _malformed(manifest, [str(error)])

  root = Path(base_dir).expanduser().resolve() if base_dir else None
  checks: list[ArtifactCheck] = []
  for kind, entries in (("source", sources), ("contract", contracts)):
    for recorded, expected in entries:
      checks.append(
          _check_entry(
              kind=kind,
              recorded=recorded,
              expected=expected,
              manifest=manifest,
              base_dir=root,
              overrides=resolved_overrides,
          )
      )

  if any(check.status == STATUS_MISSING for check in checks):
    status = STATUS_MISSING
  elif any(check.status == STATUS_STALE for check in checks):
    status = STATUS_STALE
  else:
    status = STATUS_FRESH

  return FreshnessReport(
      manifest_path=str(manifest),
      status=status,
      checks=checks,
  )


def _check_entry(
    *,
    kind: str,
    recorded: str,
    expected: str,
    manifest: Path,
    base_dir: Path | None,
    overrides: dict[str, Path],
) -> ArtifactCheck:
  """Resolve one entry by path precedence and compare its hash."""
  candidates = _candidates(kind, recorded, manifest, base_dir, overrides)
  existing = [path for path in candidates if path.is_file()]
  if not existing:
    return ArtifactCheck(
        kind=kind,
        recorded_path=recorded,
        resolved_path=str(candidates[0]),
        expected_sha256=expected,
        actual_sha256=None,
        status=STATUS_MISSING,
    )

  path = existing[0]
  actual = _sha256_file(path)
  return ArtifactCheck(
      kind=kind,
      recorded_path=recorded,
      resolved_path=str(path),
      expected_sha256=expected,
      actual_sha256=actual,
      status=STATUS_FRESH if actual == expected else STATUS_STALE,
  )
