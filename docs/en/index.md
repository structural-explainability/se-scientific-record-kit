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

Package distribution supports ordinary use and does not establish trust.
A consuming repository's trusted workflow selects the checker
by a full reviewed commit SHA from the protected base (contract REQ-H04)
and runs it without installing it:

```shell
PYTHONPATH=<kit-checkout>/src python -m se_scientific_record_kit check --base origin/main
```

See the [API Reference](api.md) for the checker's modules.
