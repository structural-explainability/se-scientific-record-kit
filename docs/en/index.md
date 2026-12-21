# SE Scientific Record Kit

The canonical
[Scientific Record Preservation contract](https://github.com/structural-explainability/se-scientific-record-kit/blob/main/contracts/RECORD_PRESERVATION.md)
for Structural Explainability research repositories,
and the record integrity checker that verifies a repository against it.

## Check a Repository

```shell
uvx se-scientific-record-kit@latest check
```

`check` reads the current repository; `--repo` selects another.
`--base origin/main` also compares the scientific record
with a trusted prior state of main.

## Trusted Validation

Package distribution supports ordinary use.
It does not establish trust.

A consuming repository's trusted workflow selects the checker
by a full reviewed commit SHA from the protected base (contract REQ-H04).
A commit supplied by a proposed change is never used to select the checker.

Given two sibling checkout directories:

- `kit` - the trusted checker.
- `candidate` - the repository under review.

Run from their common parent directory:

```shell
uv run --directory kit/src --no-project --isolated --python 3.15 python -E -m se_scientific_record_kit check --repo ../../candidate --base origin/main
```

The checker runs directly from the trusted source checkout
without installing either project.
The same command works on Windows, macOS, and Linux.

See the [API Reference](api.md) for the checker's modules.
