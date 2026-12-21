"""Unit tests for SHA256SUMS rendering and parsing."""

from pathlib import Path

import pytest

from se_scientific_record_kit.manifest import (
    ManifestFormatError,
    compare,
    digest,
    parse,
    read_tree,
    render,
    write,
)


def test_render_is_sorted_lf_and_excludes_itself() -> None:
    data = render({"b.txt": b"b", "a/z.txt": b"z", "SHA256SUMS": b"old"})
    assert data == f"{digest(b'z')}  a/z.txt\n{digest(b'b')}  b.txt\n".encode()


def test_round_trip() -> None:
    files = {"x.json": b"{}\n", "dir/y.txt": b"y\r\n"}
    assert compare(parse(render(files)), files).clean


@pytest.mark.parametrize(
    "data",
    [
        b"abc  x\n",
        b"0" * 64 + b" x\n",
        b"0" * 64 + b"  x\r\n",
        b"0" * 64 + b"  x",
        b"0" * 64 + b"  ../x\n",
        b"0" * 64 + b"  b\n" + b"0" * 64 + b"  a\n",
        b"0" * 64 + b"  a\n" + b"0" * 64 + b"  a\n",
    ],
)
def test_parse_rejects(data: bytes) -> None:
    with pytest.raises(ManifestFormatError):
        parse(data)


def test_write_refuses_to_regenerate(tmp_path: Path) -> None:
    (tmp_path / "f.txt").write_bytes(b"f")
    write(tmp_path)
    assert compare(
        parse((tmp_path / "SHA256SUMS").read_bytes()), read_tree(tmp_path)
    ).clean
    with pytest.raises(FileExistsError):
        write(tmp_path)
