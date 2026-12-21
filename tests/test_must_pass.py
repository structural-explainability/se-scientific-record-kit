"""Must Pass cases (RECORD_PRESERVATION.md section 9)."""

import hashlib

from conftest import FREEZE_01, RUN_A, RUN_B, Disposable
import pytest

from se_scientific_record_kit.manifest import parse

RUN_DIR = f"results/{FREEZE_01}/{RUN_A}"


def assert_ok(report) -> None:
    """Assert the report has no errors."""
    assert report.ok, [str(e) for e in report.errors]


def test_empty_repository_passes(repo: Disposable) -> None:
    assert_ok(repo.check())


def test_draft_freeze_and_template_pass(repo: Disposable) -> None:
    repo.write("freezes/freeze-NN/experiments/eNN/PROTOCOL.md", "# Template\n")
    repo.draft_freeze()
    repo.write("freezes/freeze-01/src/instrument.py", "print('still drafting')\n")
    repo.commit("keep drafting")
    assert_ok(repo.check())


# 1. new finalized freezes and runs, including failed runs
def test_01_new_freezes_and_runs(lifecycle: Disposable) -> None:
    lifecycle.register(RUN_B)
    base = lifecycle.head()
    lifecycle.finalize_run(RUN_B, status="failed")
    lifecycle.draft_freeze("freeze-02")
    lifecycle.finalize_freeze("freeze-02")
    assert_ok(lifecycle.check(base=base))


@pytest.mark.parametrize("status", ["completed", "failed", "aborted"])
def test_01_each_terminal_status(repo: Disposable, status: str) -> None:
    repo.draft_freeze()
    repo.finalize_freeze()
    repo.register()
    repo.finalize_run(status=status)
    assert_ok(repo.check())


# 2. correctly finalized not-executed runs
def test_02_not_executed(repo: Disposable) -> None:
    repo.draft_freeze()
    repo.finalize_freeze()
    repo.register()
    repo.finalize_run(
        status="not-executed", extra='reason = "superseded by freeze-02"\n'
    )
    assert_ok(repo.check())


# 3. outstanding registrations without finalized run records
def test_03_outstanding_registration(lifecycle: Disposable) -> None:
    lifecycle.register(RUN_B)
    report = lifecycle.check()
    assert_ok(report)
    assert {w.code for w in report.warnings} == {"OUTSTANDING_REGISTRATION"}


# 4. completed runs with disconfirmed predictions
def test_04_disconfirmed_predictions(repo: Disposable) -> None:
    repo.draft_freeze()
    repo.finalize_freeze()
    repo.register()
    repo.finalize_run(extra='predictions = "disconfirmed"\n')
    assert_ok(repo.check())


# 5. new registrations and interpretations
def test_05_new_registrations_and_interpretations(lifecycle: Disposable) -> None:
    base = lifecycle.head()
    lifecycle.register(RUN_B)
    lifecycle.interpret("I0002", [f"{FREEZE_01}/{RUN_A}"], supersedes=["I0001"])
    assert_ok(lifecycle.check(base=base))


# 6. living documentation updates
def test_06_living_docs(lifecycle: Disposable) -> None:
    base = lifecycle.head()
    lifecycle.write("docs/index.md", "# Living docs\n\nUpdated.\n")
    lifecycle.commit("docs")
    assert_ok(lifecycle.check(base=base))


# 7. pending unreachable tags
def test_07_pending_unreachable_tag(lifecycle: Disposable) -> None:
    lifecycle.register(RUN_B)
    lifecycle.finalize_run(RUN_B, merge=None)  # tagged, PR not yet merged
    assert_ok(lifecycle.check())


# 8. checksum verification on Windows and Linux
def test_08_bytes_survive_autocrlf(repo: Disposable) -> None:
    """core.autocrlf=true is set on the disposable repo; -text must win."""
    repo.draft_freeze()
    crlf = b"line one\r\nline two\r\n"
    repo.write("freezes/freeze-01/fixtures/windows.txt", crlf)
    repo.commit("crlf fixture")
    repo.finalize_freeze()
    assert_ok(repo.check())
    manifest = parse((repo.root / "freezes/freeze-01/SHA256SUMS").read_bytes())
    assert manifest["fixtures/windows.txt"] == hashlib.sha256(crlf).hexdigest()
    blob = repo.git("rev-parse", "HEAD:freezes/freeze-01/fixtures/windows.txt")
    stored = (
        __import__("subprocess")
        .run(
            ["git", "-C", str(repo.root), "cat-file", "blob", blob],
            capture_output=True,
            check=True,
        )
        .stdout
    )
    assert stored == crlf


# 9. reproduction without historical results
@pytest.mark.skip(
    reason="Property of each freeze's instrument (REQ-P01); tested inside the freeze."
)
def test_09_reproduction_without_historical_results() -> None:
    """Covered by freeze-level engineering tests, not the integrity checker."""


# 10. retained unreachable rejected finalization attempt tags
def test_10_rejected_attempt_retained(repo: Disposable) -> None:
    repo.draft_freeze()
    repo.finalize_freeze(attempt=1, merge=None)
    assert_ok(repo.check())
    assert repo.git("tag", "--list", f"{FREEZE_01}-a01") == f"{FREEZE_01}-a01"


# 11. successful finalization following a rejected attempt
def test_11_finalization_after_rejection(repo: Disposable) -> None:
    repo.draft_freeze()
    repo.finalize_freeze(attempt=1, merge=None)  # rejected, retained
    repo.finalize_freeze(attempt=2)
    repo.register()
    repo.finalize_run(freeze_tag=f"{FREEZE_01}-a02")
    assert_ok(repo.check())


def test_finalization_pr_against_base(lifecycle: Disposable) -> None:
    """A run finalized on a branch validates against the trusted base before merging."""
    lifecycle.register(RUN_B)
    base = lifecycle.head()
    tag = lifecycle.finalize_run(RUN_B, merge=None)
    branch = f"finalize/{tag}"
    lifecycle.git("switch", "-c", "candidate", "main")
    lifecycle.git("merge", "--no-ff", "-m", "candidate", branch)
    assert_ok(lifecycle.check(base=base))
