# TODO

Hit list for the record integrity checker and its contract,
from relocation to the first consumer integration.
Ordered by dependency: nothing in a later section should be
finalized before the earlier sections are done.

Status key: `[x]` done locally, `[~]` started, `[ ]` not started.

Carried over from
se-pilot-identity-preservation-cryptographic-migration `contracts/TODO.md`
sections B to D.

## A. Relocation (local)

- [x] Checker and tests moved from the pilot's `tools/record-integrity/`
      to `src/se_scientific_record_kit/` and `tests/`.
- [x] `tools/record-integrity/` removed from the preservation
      infrastructure prefixes; consumers hold only the trusted workflow.
- [x] PyPI package layout and `se-scientific-record-kit` command;
      `check` defaults to the current repository, `--repo` overrides it.
- [ ] Review, commit and push the kit; this commit is the first
      candidate checker commit.

## B. Phase 0B: integrity checker and disposable-repository tests

- [x] Stdlib-only checker, independent of any freeze instrument.
- [x] SHA256SUMS generation (working tree) and verification
      (from git objects, so line-ending conversion cannot mask changes).
- [x] Head-state checks and trusted-base comparison (`--base`).
- [x] Must Fail / Must Pass suites (contract section 9) against
      disposable SHA-256 repositories, each rejection asserting its
      reason code.
- [x] Record formats normative in contract 0.2.0 (section 11).
- [x] Must Fail 12: test for changing a consumer's selected checker
      commit together with a scientific record.
- [x] Must Fail 15: allocated to ruleset verification
      (contract section 9, Validation Responsibility).
- [x] Suite run on Windows and on WSL Ubuntu: Must Pass 8.

## C. Phase 0C: trusted workflows and protections (per consumer)

- [ ] `record-integrity.yml`: on push to main, run the checker at HEAD,
      using the checker commit selected in the workflow (full SHA).
- [ ] Pull-request check that runs the checker commit selected by the
      protected base's workflow, treating the PR tree as data (REQ-H04),
      without broadly enabling `pull_request_target`
      (contract section 10, item 7).
- [ ] Fetch tags with full history in CI (`fetch-depth: 0`,
      `fetch-tags: true`).
- [ ] Verify the tag ruleset actually blocks update/delete of
      `freeze-*` tags (contract section 10, item 8; Must Fail 15).
- [ ] Verify the main ruleset blocks squash/rebase merges for
      finalization PRs (REQ-H03).
- [ ] Kit CI: run the suite on Windows as well as Linux,
      so each checker version keeps Must Pass 8.

## D. Phase 0D: rehearsal and bootstrap review

- [ ] Rehearse each checker version once: a full freeze / registration /
      run / interpretation cycle in a disposable GitHub repository,
      including one rejected finalization attempt and a rejected
      reuse of a published attempt tag (Must Fail 15).
- [ ] Record each rehearsal with the checker commit it validated.
- [ ] Per consumer: review and push the contract copy and trusted
      workflow before any scientific record exists on main
      (contract section 8), then verify the integration.
- [ ] Consumers: se-pilot-identity-preservation-cryptographic-migration,
      se-math-ops, se-identity-preservation-proofs
      (each still holds contract 0.1.0 or none).

## E. Outstanding decisions

- [ ] Whether and where rehearsal records are kept
      (this repository or the disposable repository).
- [ ] First PyPI release timing (not before section A is reviewed).
