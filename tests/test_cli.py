"""Verify command-line arguments, output, and exit codes."""

from pathlib import Path
from unittest.mock import patch

import pytest

from se_scientific_record_kit.checker import Report
from se_scientific_record_kit.cli import main


def test_check_current_repository() -> None:
    """Check the current repository at HEAD by default."""
    with (
        patch("se_scientific_record_kit.cli.Repo") as repo,
        patch("se_scientific_record_kit.cli.check", return_value=Report()) as check,
    ):
        assert main(["check"]) == 0
        repo.assert_called_once_with(Path("."))
        check.assert_called_once_with(repo.return_value, head="HEAD", base=None)


def test_check_explicit_repository(tmp_path: Path) -> None:
    """Check the repository selected by --repo."""
    with (
        patch("se_scientific_record_kit.cli.Repo") as repo,
        patch("se_scientific_record_kit.cli.check", return_value=Report()),
    ):
        assert main(["check", "--repo", str(tmp_path)]) == 0
        repo.assert_called_once_with(tmp_path)


def test_check_explicit_revisions() -> None:
    """Pass the selected head and trusted base to the checker."""
    with (
        patch("se_scientific_record_kit.cli.Repo") as repo,
        patch("se_scientific_record_kit.cli.check", return_value=Report()) as check,
    ):
        assert main(["check", "--head", "candidate", "--base", "origin/main"]) == 0
        check.assert_called_once_with(
            repo.return_value, head="candidate", base="origin/main"
        )


def test_check_success(capsys: pytest.CaptureFixture[str]) -> None:
    """Report success when no findings exist."""
    with (
        patch("se_scientific_record_kit.cli.Repo"),
        patch("se_scientific_record_kit.cli.check", return_value=Report()),
    ):
        assert main(["check"]) == 0

    captured = capsys.readouterr()
    assert captured.out == "record integrity: OK\n"
    assert captured.err == ""


def test_check_warning(capsys: pytest.CaptureFixture[str]) -> None:
    """Report warnings without failing verification."""
    report = Report()
    report.warn("OUTSTANDING_REGISTRATION", "registration.toml", "pending")

    with (
        patch("se_scientific_record_kit.cli.Repo"),
        patch("se_scientific_record_kit.cli.check", return_value=report),
    ):
        assert main(["check"]) == 0

    captured = capsys.readouterr()
    assert "WARNING OUTSTANDING_REGISTRATION" in captured.out
    assert "record integrity: OK" in captured.out
    assert captured.err == ""


def test_check_failure(capsys: pytest.CaptureFixture[str]) -> None:
    """Report errors on stderr and return a failure exit code."""
    report = Report()
    report.error("MANIFEST_MALFORMED", "SHA256SUMS", "invalid manifest")

    with (
        patch("se_scientific_record_kit.cli.Repo"),
        patch("se_scientific_record_kit.cli.check", return_value=report),
    ):
        assert main(["check"]) == 1

    captured = capsys.readouterr()
    assert "ERROR MANIFEST_MALFORMED" in captured.err
    assert "record integrity: FAILED" in captured.out


def test_manifest(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Generate a manifest for the specified directory."""
    manifest = tmp_path / "SHA256SUMS"

    with patch("se_scientific_record_kit.cli.write", return_value=manifest) as write:
        assert main(["manifest", str(tmp_path)]) == 0
        write.assert_called_once_with(tmp_path)

    captured = capsys.readouterr()
    assert captured.out.strip() == str(manifest)
    assert captured.err == ""


def test_missing_command() -> None:
    """Require a command."""
    with pytest.raises(SystemExit) as exc:
        main([])
    assert exc.value.code == 2


def test_help(capsys: pytest.CaptureFixture[str]) -> None:
    """Display the available commands and exit successfully."""
    with pytest.raises(SystemExit) as exc:
        main(["--help"])

    assert exc.value.code == 0
    captured = capsys.readouterr()
    assert "check" in captured.out
    assert "manifest" in captured.out
