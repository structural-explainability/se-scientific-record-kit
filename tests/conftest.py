"""Disposable SHA-256 git repositories for record integrity validation.

Each test builds its own throwaway repository under pytest's tmp_path,
following the finalization procedure in RECORD_PRESERVATION.md section 5.
"""

from pathlib import Path
import subprocess
from typing import Any

import pytest

from se_scientific_record_kit import Repo, Report, check
from se_scientific_record_kit.manifest import write as write_manifest

GITATTRIBUTES = b"""* text=auto eol=lf
freezes/**          -text
registrations/**    -text
results/**          -text
interpretations/**  -text
"""

FREEZE_01 = "freeze-01"
RUN_A = "20270101T120000Z"
RUN_B = "20270102T120000Z"


class Disposable:
    """A throwaway repository driven through the finalization procedure."""

    def __init__(self, root: Path) -> None:
        """Initialize a SHA-256 repository with one commit on main."""
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        self.git("init", "--object-format=sha256", "--initial-branch=main")
        for key, value in {
            "user.name": "Record Integrity Test",
            "user.email": "test@example.invalid",
            "commit.gpgsign": "false",
            "tag.gpgsign": "false",
            "core.autocrlf": "true",  # hostile on purpose: -text must win
            "core.hooksPath": str(root / ".no-hooks"),
        }.items():
            self.git("config", key, value)
        self.write(".gitattributes", GITATTRIBUTES)
        self.write("docs/index.md", "# Living docs\n")
        self.commit("bootstrap")

    # --- git plumbing -------------------------------------------------
    def git(self, *args: str) -> str:
        """Run git in the repository and return stdout."""
        result = subprocess.run(
            ["git", "-C", str(self.root), *args],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            raise AssertionError(f"git {' '.join(args)} failed: {result.stderr}")
        return result.stdout.strip()

    def write(self, path: str, data: str | bytes) -> None:
        """Write a file (bytes are written exactly)."""
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data.encode() if isinstance(data, str) else data)

    def remove(self, path: str) -> None:
        """Delete a file from the working tree."""
        (self.root / path).unlink()

    def commit(self, message: str) -> str:
        """Stage everything and commit; return the commit id."""
        self.git("add", "-A")
        self.git("commit", "--allow-empty", "-m", message)
        return self.head()

    def head(self) -> str:
        """Return the current commit id."""
        return self.git("rev-parse", "HEAD")

    def tag(self, name: str, rev: str = "HEAD", force: bool = False) -> None:
        """Create an annotated tag."""
        self.git("tag", *(["-f"] if force else []), "-a", name, "-m", name, rev)

    def branch(self, name: str, start: str = "main") -> None:
        """Create and switch to a branch."""
        self.git("switch", "-c", name, start)

    def main(self) -> None:
        """Switch to main."""
        self.git("switch", "main")

    def merge(self, branch: str, mode: str = "merge") -> None:
        """Merge branch into main with a merge commit, or squash it."""
        self.main()
        if mode == "squash":
            self.git("merge", "--squash", branch)
            self.commit(f"squash {branch}")
        else:
            self.git("merge", "--no-ff", "-m", f"merge {branch}", branch)

    def check(self, base: str | None = None) -> Report:
        """Run the checker at HEAD."""
        return check(Repo(self.root), base=base)

    # --- research lifecycle ------------------------------------------
    def draft_freeze(self, freeze: str = FREEZE_01, contract: bool = True) -> None:
        """Add a draft freeze directly on main."""
        d = f"freezes/{freeze}"
        if contract:
            self.write(f"{d}/contracts/RECORD_PRESERVATION.md", "# Contract 0.1.0\n")
        self.write(f"{d}/src/instrument.py", "print('evaluate')\n")
        self.write(f"{d}/experiments/e01/PREDICTIONS.toml", 'A_C = "UNESTABLISHED"\n')
        self.commit(f"draft {freeze}")

    def finalize_freeze(
        self, freeze: str = FREEZE_01, attempt: int = 1, merge: str | None = "merge"
    ) -> str:
        """Finalize a draft freeze through a branch; return the tag."""
        tag = f"{freeze}-a{attempt:02d}"
        branch = f"finalize/{tag}"
        self.branch(branch)
        write_manifest(self.root / "freezes" / freeze)
        self.commit(f"finalize {tag}")
        self.tag(tag)
        if merge:
            self.merge(branch, merge)
        else:
            self.main()
        return tag

    def register(self, run_id: str = RUN_A, freeze: str = FREEZE_01) -> str:
        """Register a run on main; return the registration path."""
        path = f"registrations/{freeze}/{run_id}.toml"
        self.write(path, f'freeze = "{freeze}"\nrun_id = "{run_id}"\n')
        self.commit(f"register {freeze}/{run_id}")
        return path

    def run_record(
        self,
        run_id: str = RUN_A,
        freeze: str = FREEZE_01,
        status: str | None = "completed",
        record_run_id: str | None = None,
        freeze_tag: str | None = None,
        freeze_commit: str | None = None,
        extra: str = "",
    ) -> str:
        """Write a run directory (not yet finalized); return its path."""
        freeze_tag = freeze_tag or f"{freeze}-a01"
        freeze_commit = freeze_commit or self.git(
            "rev-parse", f"{freeze_tag}^{{commit}}"
        )
        lines = [
            f'freeze = "{freeze}"',
            f'run_id = "{record_run_id or run_id}"',
            f'freeze_tag = "{freeze_tag}"',
            f'freeze_commit = "{freeze_commit}"',
        ]
        if status is not None:
            lines.append(f'status = "{status}"')
        d = f"results/{freeze}/{run_id}"
        self.write(f"{d}/RUN.toml", "\n".join(lines) + "\n" + extra)
        self.write(
            f"{d}/judgments.jsonl", '{"history": "C", "judgment": "UNESTABLISHED"}\n'
        )
        return d

    def finalize_run(
        self,
        run_id: str = RUN_A,
        attempt: int = 1,
        merge: str | None = "merge",
        register_on_branch: bool = False,
        **record: Any,
    ) -> str:
        """Finalize a run through a branch; return the tag."""
        freeze = str(record.get("freeze") or FREEZE_01)
        tag = f"{freeze}-run-{run_id}-a{attempt:02d}"
        branch = f"finalize/{tag}"
        self.branch(branch)
        if register_on_branch:
            self.register(run_id, freeze)
        d = self.run_record(run_id, **record)
        write_manifest(self.root / d)
        self.commit(f"finalize {tag}")
        self.tag(tag)
        if merge:
            self.merge(branch, merge)
        else:
            self.main()
        return tag

    def interpret(
        self, ident: str, supports: list[str], supersedes: list[str] | None = None
    ) -> None:
        """Record an interpretation on main."""
        body = f'id = "{ident}"\nsupports = {supports!r}\n'.replace("'", '"')
        if supersedes is not None:
            body += f"supersedes = {supersedes!r}\n".replace("'", '"')
        self.write(f"interpretations/{ident}.toml", body)
        self.commit(f"interpret {ident}")


@pytest.fixture
def repo(tmp_path: Path) -> Disposable:
    """Return an empty disposable repository."""
    return Disposable(tmp_path / "repo")


@pytest.fixture
def lifecycle(repo: Disposable) -> Disposable:
    """Return a repository with one complete, valid record cycle."""
    repo.draft_freeze()
    repo.finalize_freeze()
    repo.register(RUN_A)
    repo.finalize_run(RUN_A)
    repo.interpret("I0001", [f"{FREEZE_01}/{RUN_A}"])
    report = repo.check()
    assert report.ok, report.errors
    return repo
