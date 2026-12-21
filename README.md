# SE Scientific Record Kit

[![PyPI](https://img.shields.io/pypi/v/se-scientific-record-kit?logo=pypi&label=pypi)](https://pypi.org/project/se-scientific-record-kit/)
[![Docs Site](https://img.shields.io/badge/docs-site-blue?logo=github)](https://structural-explainability.github.io/se-scientific-record-kit/)
[![Repo](https://img.shields.io/badge/repo-GitHub-black?logo=github)](https://github.com/structural-explainability/se-scientific-record-kit)
[![uv managed](https://img.shields.io/badge/uv-managed-DE5FE9?logo=uv)](https://docs.astral.sh/uv/)
[![ty type checked](https://img.shields.io/badge/ty-type_checked-DE5FE9)](https://docs.astral.sh/ty/)
[![Zensical docs](https://img.shields.io/badge/Zensical-docs-blue)](https://zensical.org/)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](https://github.com/structural-explainability/se-scientific-record-kit/blob/main/LICENSE)

[![CI](https://github.com/structural-explainability/se-scientific-record-kit/actions/workflows/ci-python-zensical.yml/badge.svg?branch=main)](https://github.com/structural-explainability/se-scientific-record-kit/actions/workflows/ci-python-zensical.yml)
[![Links](https://github.com/structural-explainability/se-scientific-record-kit/actions/workflows/links.yml/badge.svg?branch=main)](https://github.com/structural-explainability/se-scientific-record-kit/actions/workflows/links.yml)

> Preserve scientific records and verify the integrity of
> research registrations, frozen inputs, results, and interpretations.

## Overview

The SE Scientific Record Kit provides a preservation contract
and a command-line integrity checker for Git-based research repositories.

Developed for
[Structural Explainability](https://github.com/structural-explainability),
the kit can be used by any research repository that adopts the contract.

Scientific records are preserved by addition.
Finalized commitments and observations are immutable.
Revised interpretations are recorded separately,
preserving the original interpretations.

The kit provides:

- the canonical
  [Scientific Record Preservation contract](https://github.com/structural-explainability/se-scientific-record-kit/blob/main/contracts/RECORD_PRESERVATION.md)
  (draft 0.2.0), including its normative record formats;
- the record integrity checker that verifies a repository against it.

The checker uses only the Python standard library.
It reads Git objects directly,
so line-ending conversions in the working tree cannot mask changes.
The `check` command never modifies the repository it examines.

## Use

Check the current repository:

```shell
uvx se-scientific-record-kit@latest check
```

Check another repository, or a proposed merge against a trusted base:

```shell
uvx se-scientific-record-kit@latest check --repo path/to/repo
uvx se-scientific-record-kit@latest check --head candidate --base origin/main
```

Generate a manifest (refuses to overwrite an existing one):

```shell
uvx se-scientific-record-kit@latest manifest freezes/freeze-01
```

The command exits with 0 when there are no errors and 1 when there are.
Outstanding registrations are reported as warnings.

## Trusted Scientific Record Validation

Package distribution supports ordinary use.
It does not establish trust.

A consuming repository's trusted record integrity workflow
selects the checker by a full reviewed commit SHA of this repository,
from the protected base (contract REQ-H04).
A commit supplied by a proposed change is never used.

Given sibling checkout directories `kit` (trusted checker)
and `candidate` (repository under review), run from their
common parent directory:

```shell
uv run --directory kit/src --no-project --isolated --python 3.15 python -E -m se_scientific_record_kit check --repo ../../candidate --base origin/main
```

The checker runs directly from the trusted source checkout
without installing either project.

Each checker version is rehearsed once in a disposable repository.
Each consuming repository verifies its integration separately
(contract section 8).

## Checks and Reason Codes

| Code                                                                                                  | Requirement             |
| ----------------------------------------------------------------------------------------------------- | ----------------------- |
| `MANIFEST_FILE_MODIFIED` / `_ADDED` / `_MISSING`, `MANIFEST_MALFORMED`                                | REQ-F01, F02, F04       |
| `TAG_MISSING`, `TAG_CONTENT_MISMATCH`                                                                 | REQ-F01..F04, H03       |
| `TAG_MULTIPLE`, `TAG_ORPHAN`, `TAG_MALFORMED`                                                         | REQ-H02, F07            |
| `CONTRACT_MISSING`                                                                                    | REQ-P03                 |
| `STATUS_MISSING`, `STATUS_INVALID`, `STATUS_REASON_MISSING`                                           | REQ-F02, section 6      |
| `FREEZE_REFERENCE_MISSING`, `FREEZE_TAG_MISSING`, `FREEZE_TAG_NOT_ACCEPTED`, `FREEZE_COMMIT_MISMATCH` | REQ-P02                 |
| `RUN_NOT_FINALIZED`, `RUN_ID_MALFORMED`                                                               | REQ-F07                 |
| `RUN_UNREGISTERED`, `RUN_REGISTRATION_NOT_PRIOR`, `RUN_DUPLICATE_REGISTRATION`, `RUN_ID_MISMATCH`     | REQ-R05                 |
| `REF_RUN_MISSING`, `REF_RUN_NOT_FINALIZED`, `REF_INTERPRETATION_MISSING`, `INTERPRETATION_INVALID`    | REQ-R02, R04            |
| `REGISTRATION_CHANGED` / `_DELETED`, `INTERPRETATION_CHANGED` / `_DELETED` (with `--base`)            | REQ-R03, R05            |
| `FINALIZED_CHANGED` / `_DELETED` / `_REVERTED` (with `--base`)                                        | REQ-F04, F07            |
| `CHECKER_CHANGED_WITH_RECORDS` (with `--base`)                                                        | Section 9, Must Fail 12 |

`RUN_REGISTRATION_NOT_PRIOR` holds when the registration is absent from the
first parent of the run's finalization commit. With `--base`, it also holds
when a new run's registration is absent from the trusted base.

`CHECKER_CHANGED_WITH_RECORDS` holds when preservation infrastructure
(`.github/workflows/record-integrity*`, `.gitattributes`,
`contracts/RECORD_PRESERVATION.md`) changes together with a scientific record.

## Validation

`tests/` builds disposable SHA-256 repositories and walks through each
Must Fail and Must Pass case in contract section 9. Every rejection
asserts its reason code. The disposable repositories set
`core.autocrlf=true` on purpose, to show that the `-text` attribute
preserves bytes.

Not covered by the checker (contract section 9, Validation Responsibility):

- Must Fail 15 (reuse of a published attempt tag): allocated to
  ruleset verification.
- Must Pass 9 (reproduction without historical results): a property of
  each freeze's instrument.
- Contract section 10 limits: unregistered executions, execution time
  and stale validation.

---

<!--- links must be absolute for pypi home page -->

## Annotations

[.annotations/annotations.md](https://github.com/structural-explainability/se-scientific-record-kit/blob/main/.annotations/annotations.md)

## Changelog

[CHANGELOG.md](https://github.com/structural-explainability/se-scientific-record-kit/blob/main/CHANGELOG.md)

## Citation

[CITATION.cff](https://github.com/structural-explainability/se-scientific-record-kit/blob/main/CITATION.cff)

## Contributing

[CONTRIBUTING.md](https://github.com/structural-explainability/se-scientific-record-kit/blob/main/CONTRIBUTING.md)

## License

[Apache 2.0](https://github.com/structural-explainability/se-scientific-record-kit/blob/main/LICENSE)
