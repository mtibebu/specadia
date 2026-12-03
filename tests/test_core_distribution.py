import subprocess
import sys

from typer.testing import CliRunner

from specadia.cli import app
from specadia.contracts.cli import app as contract_app


def test_core_cli_imports_without_google_adk():
  probe = subprocess.run(
      [
          sys.executable,
          "-c",
          "import sys; import specadia.cli; assert 'google.adk' not in sys.modules",
      ],
      check=False,
      capture_output=True,
      text=True,
  )
  assert probe.returncode == 0, probe.stderr
  result = CliRunner().invoke(app, ["--help"])
  assert result.exit_code == 0, result.output
  assert "contract" in result.output
  assert "doctor" in result.output


def test_contract_cli_exposes_contract_commands():
  result = CliRunner().invoke(contract_app, ["--help"])
  assert result.exit_code == 0, result.output
  assert "generate" in result.output
  assert "from-intent" in result.output
  assert "runs" in result.output


def test_contract_cli_and_pipeline_import_without_google_adk():
  probe = subprocess.run(
      [
          sys.executable,
          "-c",
          (
              "import sys; import specadia.contracts.cli; "
              "import specadia._contracts.specadia_pipeline; "
              "assert 'google.adk' not in sys.modules; "
              "assert 'google' not in sys.modules"
          ),
      ],
      check=False,
      capture_output=True,
      text=True,
  )
  assert probe.returncode == 0, probe.stderr


def test_freshness_module_is_dependency_free():
  """The freshness gate must work in the core wheel, with no optional imports."""
  import ast
  from pathlib import Path

  from specadia.contracts.freshness import check_freshness

  assert callable(check_freshness)
  source = (Path(__file__).resolve().parent.parent / "src" / "contracts" / "freshness.py").read_text(
      encoding="utf-8"
  )
  imported: set[str] = set()
  for node in ast.walk(ast.parse(source)):
    if isinstance(node, ast.Import):
      imported.update(alias.name.partition(".")[0] for alias in node.names)
    elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
      imported.add(node.module.partition(".")[0])
  assert imported <= {"__future__", "hashlib", "json", "re", "dataclasses", "pathlib"}, imported
