"""SHA256SUMS manifests for finalized scientific records.

Format (one line per file, LF only, sorted by UTF-8 path bytes):

    <64 lowercase hex>  <posix path relative to the record directory>

The manifest covers every file in the record directory except itself.
"""

from collections.abc import Mapping
from dataclasses import dataclass
import hashlib
from pathlib import Path

MANIFEST_NAME = "SHA256SUMS"


class ManifestFormatError(ValueError):
    """Raised when a manifest does not follow the required format."""


def digest(data: bytes) -> str:
    """Return the lowercase hex SHA-256 digest of data."""
    return hashlib.sha256(data).hexdigest()


def render(files: Mapping[str, bytes]) -> bytes:
    """Render a manifest for files (relative posix path -> bytes)."""
    lines = [
        f"{digest(data)}  {path}\n"
        for path, data in sorted(files.items(), key=lambda kv: kv[0].encode())
        if path != MANIFEST_NAME
    ]
    return "".join(lines).encode()


def _parse_entry(raw: str, number: int) -> tuple[str, str]:
    """Validate one manifest line and return its path and digest."""
    hexdigest, sep, path = raw.partition("  ")
    if (
        not sep
        or len(hexdigest) != 64
        or any(c not in "0123456789abcdef" for c in hexdigest)
        or not path
        or path.startswith("/")
        or "\\" in path
        or ".." in path.split("/")
    ):
        raise ManifestFormatError(f"line {number} is malformed")
    return path, hexdigest


def parse(data: bytes) -> dict[str, str]:
    """Parse manifest bytes into {relative path: hex digest}."""
    if b"\r" in data:
        raise ManifestFormatError("manifest contains carriage returns")
    if data and not data.endswith(b"\n"):
        raise ManifestFormatError("manifest does not end with a newline")
    entries: dict[str, str] = {}
    previous: bytes | None = None
    for number, raw in enumerate(data.decode().splitlines(), start=1):
        path, hexdigest = _parse_entry(raw, number)
        if path in entries:
            raise ManifestFormatError(f"line {number} duplicates {path}")
        if previous is not None and path.encode() <= previous:
            raise ManifestFormatError(f"line {number} is out of order")
        previous = path.encode()
        entries[path] = hexdigest
    return entries


@dataclass(frozen=True)
class ManifestDiff:
    """Differences between a manifest and actual record contents."""

    missing: tuple[str, ...]  # listed but absent
    added: tuple[str, ...]  # present but unlisted
    modified: tuple[str, ...]  # present with a different digest

    @property
    def clean(self) -> bool:
        """Return True when contents match the manifest exactly."""
        return not (self.missing or self.added or self.modified)


def compare(manifest: Mapping[str, str], files: Mapping[str, bytes]) -> ManifestDiff:
    """Compare a parsed manifest with actual files."""
    actual = {p: digest(b) for p, b in files.items() if p != MANIFEST_NAME}
    return ManifestDiff(
        missing=tuple(sorted(set(manifest) - set(actual))),
        added=tuple(sorted(set(actual) - set(manifest))),
        modified=tuple(
            sorted(p for p in set(manifest) & set(actual) if manifest[p] != actual[p])
        ),
    )


def read_tree(directory: Path) -> dict[str, bytes]:
    """Read every file under directory as {relative posix path: bytes}."""
    return {
        path.relative_to(directory).as_posix(): path.read_bytes()
        for path in sorted(directory.rglob("*"))
        if path.is_file()
    }


def write(directory: Path) -> Path:
    """Generate SHA256SUMS for directory from its working-tree bytes.

    This is a generation command (Lesson 20): it creates a new artifact.
    It refuses to overwrite an existing manifest.
    """
    target = directory / MANIFEST_NAME
    if target.exists():
        raise FileExistsError(f"{target} already exists; manifests are not regenerated")
    target.write_bytes(render(read_tree(directory)))
    return target
