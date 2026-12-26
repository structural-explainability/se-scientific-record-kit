# Changelog

<!-- markdownlint-disable MD024 -->

All notable changes to this project will be documented in this file.

The format is based on **[Keep a Changelog](https://keepachangelog.com/en/1.1.0/)**
and this project adheres to **[Semantic Versioning](https://semver.org/spec/v2.0.0.html)**.

---

## [Unreleased]

### Changed

- Changed license to Apache 2.0.
- Allowed repeated headings in `contracts/RECORD_PRESERVATION.md`
  with a Markdown lint comment; no requirement changed.

---

## [0.1.0] - 2026-12-21

### Added

- Canonical Scientific Record Preservation contract, draft 0.2.0
  (`contracts/RECORD_PRESERVATION.md`), from draft 0.1.0 of
  se-pilot-identity-preservation-cryptographic-migration and se-math-ops:
  - record formats are normative (section 11);
  - the checker may be maintained outside a consuming repository;
    each checker version is rehearsed once in a disposable repository,
    and each consuming repository verifies its integration separately (section 8);
  - the trusted base workflow selects the checker by a full reviewed commit SHA;
    package-index distribution is separate from trusted validation (REQ-H04);
  - Must Fail 12 covers the trusted workflow and its selected checker commit;
    Must Fail 15 is allocated to ruleset verification (section 9).
- Record integrity checker, relocated from
  se-pilot-identity-preservation-cryptographic-migration `tools/record-integrity/`
  as the `se_scientific_record_kit` package with the
  `se-scientific-record-kit` command (`check`, `manifest`).
  `check` defaults to the current repository; `--repo` overrides it.
- Disposable SHA-256 repository tests for the contract's Must Fail
  and Must Pass cases, each rejection asserting its reason code.
- Must Fail 12 test for changing a consumer's selected checker commit
  together with a scientific record.
- Phase 0C and 0D task list in `contracts/TODO.md`.
- Preservation infrastructure does not include `tools/record-integrity/`:
  a consuming repository holds only the trusted workflow that selects
  the checker commit.
- Separated scientific record verification into smaller,
  independently reviewable checks aligned with contract obligations.
- Separated individual manifest entry validation from
  whole-manifest validation.
- Reduced all source code cyclomatic complexity ratings
  to Radon A or B.

---

## Notes on Versioning and Releases

- We use **SemVer**:
  - **MAJOR** - breaking changes
  - **MINOR** - backward-compatible changes
  - **PATCH** - fixes, documentation, tooling
- Versions are driven by git tags.
- Tag `vX.Y.Z` to release.

Software versions and contract versions are separate.
Consuming repositories select a reviewed checker commit by full SHA
for trusted scientific record validation (contract REQ-H04);
a release version or PyPI package does not establish trust.

## Release Procedure (Required)

Follow these steps exactly when creating a new release.

### One-Time GitHub Repo Creation (SHA-256)

Init GitHub repo using SHA-256 (rather than default SHA-1)
and verify:

```pwsh
git init --object-format=sha256 --initial-branch=main

git rev-parse --show-object-format
```

### Task 1. Update release metadata (manual edits)

1.1. `CHANGELOG.md`: add section, move unreleased entries, update links
1.2. `CITATION.cff`: update version and date-released
1.3. `pyproject.toml`: update [tool.hatch] `version.fallback-version`

### Task 2. Set up and Validate

Recommended on Windows. Keep tools updated and check Markdown (requires extra tooling).

```shell
git update-git-for-windows
uv self update
uvx pup-clean@latest
uvx pup-clean@latest --delete
npx markdownlint-cli2 --fix

# check complexity; no output is good C or below is good
uvx radon cc src -s -a -n C
uvx radon cc src -s -a
uvx radon mi src -s
```

Required. Update GitHub Actions and
pin all action references to specific vx.y.z SHAs.
Then audit the resulting GitHub configuration
for security findings.
Informational/ignored and some suppressed are fine.

```shell
uvx gha-tools@latest autoupdate --pin=all -s specific --write .github/workflows
uvx zizmor@latest .github/
```

Always last. Get situated for release.
If Mac/linux, use `bash sit.sh`.

```shell
./sit.ps1
uvx cffconvert --validate
uvx --with packaging validate-pyproject pyproject.toml
uvx se-manifest-schema validate-manifest --strict
```

Check local command surface and build.

```shell
uv run se-scientific-record-kit --help
uv run se-scientific-record-kit check --help
uv run se-scientific-record-kit manifest --help

uv build
uvx twine check dist/*
```

Proceed when the script completes successfully.

### Task 3. Commit, push, and tag

```shell
git add -A
git commit -m "Prepare X.Y.Z"
git push -u origin main
```

Verify actions run on GitHub. After success:

```shell
git tag vX.Y.Z -m "X.Y.Z"
git push origin vX.Y.Z
```

### Task 4. After tagging, verify tag consistency

```shell
uvx se-manifest-schema check-version --require-tag
```

Confirms CITATION.cff version matches the pushed git tag.
Run this after `git push origin vX.Y.Z`; it will fail before that point.

## Only As Needed (delete a tag)

```shell
git tag -d vX.Y.Z
git push origin :refs/tags/vX.Y.Z
```

## Links

[Unreleased]: https://github.com/structural-explainability/se-scientific-record-kit/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/structural-explainability/se-scientific-record-kit/releases/tag/v0.1.0

<!-- markdownlint-enable MD024 -->
