"""Must Fail cases (RECORD_PRESERVATION.md section 9).

Each rejection asserts its expected reason code.
"""

from conftest import FREEZE_01, RUN_A, RUN_B, Disposable
import pytest

FREEZE_DIR = f"freezes/{FREEZE_01}"
RUN_DIR = f"results/{FREEZE_01}/{RUN_A}"


def assert_fails(report, *codes: str) -> None:
    """Assert the report failed with every expected code."""
    assert not report.ok
    missing = set(codes) - report.codes()
    assert not missing, f"expected {missing}; got {[str(e) for e in report.errors]}"


# 1. modified, added or deleted files in finalized records
@pytest.mark.parametrize("directory", [FREEZE_DIR, RUN_DIR])
def test_01_modified_file(lifecycle: Disposable, directory: str) -> None:
    base = lifecycle.head()
    target = "src/instrument.py" if directory == FREEZE_DIR else "judgments.jsonl"
    lifecycle.write(f"{directory}/{target}", "tampered\n")
    lifecycle.commit("tamper")
    assert_fails(lifecycle.check(), "MANIFEST_FILE_MODIFIED", "TAG_CONTENT_MISMATCH")
    assert_fails(lifecycle.check(base=base), "FINALIZED_CHANGED")


def test_01_added_file(lifecycle: Disposable) -> None:
    lifecycle.write(f"{FREEZE_DIR}/late.txt", "added later\n")
    lifecycle.commit("add")
    assert_fails(lifecycle.check(), "MANIFEST_FILE_ADDED", "TAG_CONTENT_MISMATCH")


def test_01_deleted_file(lifecycle: Disposable) -> None:
    lifecycle.remove(f"{RUN_DIR}/judgments.jsonl")
    lifecycle.commit("delete")
    assert_fails(lifecycle.check(), "MANIFEST_FILE_MISSING", "TAG_CONTENT_MISMATCH")


def test_01_line_ending_change_is_detected(lifecycle: Disposable) -> None:
    lifecycle.write(
        f"{RUN_DIR}/judgments.jsonl",
        b'{"history": "C", "judgment": "UNESTABLISHED"}\r\n',
    )
    lifecycle.commit("crlf")
    assert_fails(lifecycle.check(), "MANIFEST_FILE_MODIFIED")


# 2. coordinated changes to a file and its manifest
def test_02_coordinated_file_and_manifest(lifecycle: Disposable) -> None:
    from se_scientific_record_kit.manifest import read_tree, render

    lifecycle.write(
        f"{RUN_DIR}/judgments.jsonl", '{"history": "C", "judgment": "ESTABLISHED"}\n'
    )
    files = read_tree(lifecycle.root / RUN_DIR)
    lifecycle.write(f"{RUN_DIR}/SHA256SUMS", render(files))
    lifecycle.commit("coordinated")
    report = lifecycle.check()
    assert_fails(report, "TAG_CONTENT_MISMATCH")
    assert not {"MANIFEST_FILE_MODIFIED"} & report.codes()  # manifest alone is fooled


# 3. missing or moved tags
def test_03_missing_tag(lifecycle: Disposable) -> None:
    lifecycle.git("tag", "-d", f"{FREEZE_01}-a01")
    assert_fails(lifecycle.check(), "TAG_MISSING")


def test_03_moved_tag(lifecycle: Disposable) -> None:
    lifecycle.tag(f"{FREEZE_01}-a01", rev="main~5", force=True)  # before finalization
    assert_fails(lifecycle.check(), "TAG_CONTENT_MISMATCH")


# 4. a missing governing contract or terminal status
def test_04_missing_governing_contract(repo: Disposable) -> None:
    repo.draft_freeze(contract=False)
    repo.finalize_freeze()
    assert_fails(repo.check(), "CONTRACT_MISSING")


def test_04_missing_terminal_status(repo: Disposable) -> None:
    repo.draft_freeze()
    repo.finalize_freeze()
    repo.register()
    repo.finalize_run(status=None)
    assert_fails(repo.check(), "STATUS_MISSING")


def test_04_non_terminal_status(repo: Disposable) -> None:
    repo.draft_freeze()
    repo.finalize_freeze()
    repo.register()
    repo.finalize_run(status="running")
    assert_fails(repo.check(), "STATUS_INVALID")


def test_04_not_executed_without_reason(repo: Disposable) -> None:
    repo.draft_freeze()
    repo.finalize_freeze()
    repo.register()
    repo.finalize_run(status="not-executed")
    assert_fails(repo.check(), "STATUS_REASON_MISSING")


# 5. an incorrect freeze commit
def test_05_incorrect_freeze_commit(repo: Disposable) -> None:
    repo.draft_freeze()
    repo.finalize_freeze()
    repo.register()
    repo.finalize_run(freeze_commit=repo.git("rev-parse", "main~2"))
    assert_fails(repo.check(), "FREEZE_COMMIT_MISMATCH")


def test_05_unaccepted_freeze_tag(repo: Disposable) -> None:
    repo.draft_freeze()
    repo.finalize_freeze(attempt=1, merge=None)  # rejected, unreachable
    repo.finalize_freeze(attempt=2)
    repo.register()
    rejected = repo.git("rev-parse", f"{FREEZE_01}-a01^{{commit}}")
    repo.finalize_run(freeze_tag=f"{FREEZE_01}-a01", freeze_commit=rejected)
    assert_fails(repo.check(), "FREEZE_TAG_NOT_ACCEPTED")


# 6. a changed or deleted registration or interpretation
def test_06_changed_registration(lifecycle: Disposable) -> None:
    base = lifecycle.register(RUN_B) and lifecycle.head()
    lifecycle.write(
        f"registrations/{FREEZE_01}/{RUN_B}.toml",
        f'freeze = "{FREEZE_01}"\nrun_id = "{RUN_B}"\n# edited\n',
    )
    lifecycle.commit("edit registration")
    assert_fails(lifecycle.check(base=base), "REGISTRATION_CHANGED")


def test_06_deleted_registration(lifecycle: Disposable) -> None:
    base = lifecycle.register(RUN_B) and lifecycle.head()
    lifecycle.remove(f"registrations/{FREEZE_01}/{RUN_B}.toml")
    lifecycle.commit("delete registration")
    assert_fails(lifecycle.check(base=base), "REGISTRATION_DELETED")


def test_06_changed_interpretation(lifecycle: Disposable) -> None:
    base = lifecycle.head()
    lifecycle.write("interpretations/I0001.toml", 'id = "I0001"\nsupports = []\n')
    lifecycle.commit("rewrite interpretation")
    assert_fails(lifecycle.check(base=base), "INTERPRETATION_CHANGED")


def test_06_deleted_interpretation(lifecycle: Disposable) -> None:
    base = lifecycle.head()
    lifecycle.remove("interpretations/I0001.toml")
    lifecycle.commit("delete interpretation")
    assert_fails(lifecycle.check(base=base), "INTERPRETATION_DELETED")


# 7. a run without a prior registration
def test_07_run_without_registration(repo: Disposable) -> None:
    repo.draft_freeze()
    repo.finalize_freeze()
    repo.finalize_run()
    assert_fails(repo.check(), "RUN_UNREGISTERED")


def test_07_registration_added_with_run(repo: Disposable) -> None:
    repo.draft_freeze()
    repo.finalize_freeze()
    base = repo.head()
    repo.finalize_run(register_on_branch=True, merge=None)
    # The registration commit precedes the run commit on the branch,
    # but never reached main before execution.
    repo.merge(f"finalize/{FREEZE_01}-run-{RUN_A}-a01")
    assert_fails(repo.check(base=base), "RUN_REGISTRATION_NOT_PRIOR")


def test_07_registration_in_same_commit(repo: Disposable) -> None:
    repo.draft_freeze()
    repo.finalize_freeze()
    branch = f"finalize/{FREEZE_01}-run-{RUN_A}-a01"
    repo.branch(branch)
    repo.write(
        f"registrations/{FREEZE_01}/{RUN_A}.toml",
        f'freeze = "{FREEZE_01}"\nrun_id = "{RUN_A}"\n',
    )
    d = repo.run_record()
    from se_scientific_record_kit.manifest import write

    write(repo.root / d)
    repo.commit("register and finalize together")
    repo.tag(f"{FREEZE_01}-run-{RUN_A}-a01")
    repo.merge(branch)
    assert_fails(repo.check(), "RUN_REGISTRATION_NOT_PRIOR")


# 8. multiple run records referencing the same registration
def test_08_multiple_runs_same_registration(lifecycle: Disposable) -> None:
    lifecycle.finalize_run(RUN_B, record_run_id=RUN_A)
    assert_fails(lifecycle.check(), "RUN_DUPLICATE_REGISTRATION")


# 9. a run identifier that differs from its registration
def test_09_run_id_differs(repo: Disposable) -> None:
    repo.draft_freeze()
    repo.finalize_freeze()
    repo.register(RUN_A)
    repo.finalize_run(RUN_A, record_run_id=RUN_B)
    assert_fails(repo.check(), "RUN_ID_MISMATCH")


# 10. reuse of a registration for a retry
def test_10_retry_reuses_registration(lifecycle: Disposable) -> None:
    # The first run failed; a retry must be newly registered.
    lifecycle.finalize_run(RUN_B, record_run_id=RUN_A, status="completed")
    report = lifecycle.check()
    assert_fails(report, "RUN_DUPLICATE_REGISTRATION", "RUN_UNREGISTERED")


# 11. an invalid run or interpretation reference
def test_11_invalid_run_reference(lifecycle: Disposable) -> None:
    lifecycle.interpret("I0002", [f"{FREEZE_01}/{RUN_B}"])
    assert_fails(lifecycle.check(), "REF_RUN_MISSING")


def test_11_invalid_interpretation_reference(lifecycle: Disposable) -> None:
    lifecycle.interpret("I0002", [f"{FREEZE_01}/{RUN_A}"], supersedes=["I9999"])
    assert_fails(lifecycle.check(), "REF_INTERPRETATION_MISSING")


def test_11_interpretation_without_support(lifecycle: Disposable) -> None:
    lifecycle.interpret("I0002", [])
    assert_fails(lifecycle.check(), "INTERPRETATION_INVALID")


# 12. weakening the checker while altering a record
# The checker lives in se-scientific-record-kit. A consuming repository holds
# only the trusted workflow that selects the checker commit (REQ-H04), so
# weakening the checker there means changing that commit.
WORKFLOW = ".github/workflows/record-integrity.yml"
PIN = "          ref: {sha}  # se-scientific-record-kit checker commit\n"


def test_12_checker_pin_changed_with_record(lifecycle: Disposable) -> None:
    start = lifecycle.head()
    lifecycle.write(WORKFLOW, PIN.format(sha="a" * 64))
    lifecycle.commit("select reviewed checker commit")
    report = lifecycle.check(base=start)
    assert report.ok, report.errors  # a pin change alone changes no record
    base = lifecycle.head()
    lifecycle.write(WORKFLOW, PIN.format(sha="b" * 64))
    lifecycle.interpret("I0002", [f"{FREEZE_01}/{RUN_A}"])
    assert_fails(lifecycle.check(base=base), "CHECKER_CHANGED_WITH_RECORDS")


# 13. a record merged without its tagged history
@pytest.mark.parametrize("record", ["freeze", "run"])
def test_13_squash_merge(repo: Disposable, record: str) -> None:
    repo.draft_freeze()
    if record == "freeze":
        repo.finalize_freeze(merge="squash")
    else:
        repo.finalize_freeze()
        repo.register()
        repo.finalize_run(merge="squash")
    assert_fails(repo.check(), "TAG_MISSING")


# 14. multiple finalization tags for the same record reachable from main
def test_14_multiple_reachable_tags(lifecycle: Disposable) -> None:
    lifecycle.tag(f"{FREEZE_01}-a02", rev=f"{FREEZE_01}-a01^{{commit}}")
    assert_fails(lifecycle.check(), "TAG_MULTIPLE")


# 15. reuse of a published finalization attempt tag
@pytest.mark.skip(
    reason=(
        "Not detectable from repository state. Allocated to ruleset verification "
        "(contract section 9): the tag ruleset blocks it, verified in each "
        "rehearsal and consumer integration."
    )
)
def test_15_reuse_of_published_attempt_tag() -> None:
    """Once a01 is published, moving it is blocked by the ruleset, not the checker."""


# 16. incorporation of rejected finalization commits into main
def test_16_rejected_attempt_merged(repo: Disposable) -> None:
    repo.draft_freeze()
    repo.finalize_freeze(attempt=1, merge=None)  # rejected
    repo.finalize_freeze(attempt=2)  # accepted
    repo.merge(f"finalize/{FREEZE_01}-a01")  # rejected commits now reachable
    assert_fails(repo.check(), "TAG_MULTIPLE")


# --- additional structural rejections -------------------------------
def test_unfinalized_run_on_main(repo: Disposable) -> None:
    repo.draft_freeze()
    repo.finalize_freeze()
    repo.register()
    repo.run_record()
    repo.commit("run without finalization")
    assert_fails(repo.check(), "RUN_NOT_FINALIZED")


def test_revert_to_draft(lifecycle: Disposable) -> None:
    base = lifecycle.head()
    lifecycle.remove(f"{FREEZE_DIR}/SHA256SUMS")
    lifecycle.commit("unfinalize")
    lifecycle.git("tag", "-d", f"{FREEZE_01}-a01")
    assert_fails(lifecycle.check(base=base), "FINALIZED_REVERTED")


def test_revert_to_draft_without_base(lifecycle: Disposable) -> None:
    lifecycle.remove(f"{FREEZE_DIR}/SHA256SUMS")
    lifecycle.commit("unfinalize")
    assert_fails(lifecycle.check(), "TAG_ORPHAN")


def test_malformed_manifest(lifecycle: Disposable) -> None:
    lifecycle.write(f"{RUN_DIR}/SHA256SUMS", "not a manifest\n")
    lifecycle.commit("break manifest")
    assert_fails(lifecycle.check(), "MANIFEST_MALFORMED")
