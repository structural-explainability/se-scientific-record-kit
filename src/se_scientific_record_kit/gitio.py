"""Read-only access to a git repository's objects.

All record content is read from git objects, never from the working tree,
so verification is independent of checkout line-ending conversion.
"""

from dataclasses import dataclass
from pathlib import Path
import subprocess


class GitError(RuntimeError):
    """Raised when a git command fails."""


@dataclass(frozen=True)
class Repo:
    """A git repository on disk."""

    root: Path

    def git(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[bytes]:
        """Run git with args in the repository."""
        result = subprocess.run(
            ["git", "-C", str(self.root), *args],
            capture_output=True,
            check=False,
        )
        if check and result.returncode != 0:
            raise GitError(f"git {' '.join(args)}: {result.stderr.decode().strip()}")
        return result

    def resolve(self, rev: str) -> str | None:
        """Return the full object id for rev, or None if it does not resolve."""
        result = self.git("rev-parse", "--verify", "--quiet", rev, check=False)
        return result.stdout.decode().strip() or None

    def commit_of(self, rev: str) -> str | None:
        """Return the commit a rev (branch, tag, id) peels to."""
        return self.resolve(f"{rev}^{{commit}}")

    def files(self, commit: str, prefix: str = "") -> dict[str, bytes]:
        """Return {repo path: bytes} for every blob under prefix at commit."""
        args = ["ls-tree", "-r", "-z", "--full-tree", commit]
        if prefix:
            args += ["--", prefix.rstrip("/") + "/"]
        out = self.git(*args).stdout
        result: dict[str, bytes] = {}
        for entry in filter(None, out.split(b"\0")):
            meta, path = entry.split(b"\t", 1)
            _mode, kind, oid = meta.split()
            if kind == b"blob":
                result[path.decode()] = self.git(
                    "cat-file", "blob", oid.decode()
                ).stdout
        return result

    def tree_id(self, commit: str, path: str) -> str | None:
        """Return the tree id of path at commit, or None if absent."""
        return self.resolve(f"{commit}:{path}")

    def exists(self, commit: str, path: str) -> bool:
        """Return True if path exists at commit."""
        return (
            self.git("cat-file", "-e", f"{commit}:{path}", check=False).returncode == 0
        )

    def tags_merged(self, commit: str, pattern: str) -> list[str]:
        """Return tags matching pattern whose commits are reachable from commit."""
        out = self.git("tag", "--list", pattern, "--merged", commit).stdout.decode()
        return sorted(filter(None, out.splitlines()))

    def tags(self, pattern: str) -> list[str]:
        """Return every tag matching pattern."""
        out = self.git("tag", "--list", pattern).stdout.decode()
        return sorted(filter(None, out.splitlines()))

    def first_parent(self, commit: str) -> str | None:
        """Return the first parent of commit, or None for a root commit."""
        return self.resolve(f"{commit}^1")
