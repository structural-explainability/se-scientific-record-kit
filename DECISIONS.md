# DECISIONS

<!-- markdownlint-disable MD024 -->

Architectural decisions for `se-scientific-record-kit`.

This document records current load-bearing decisions, rationale, and consequences.

---

## SRK-D-0001: The kit owns the contract and its implementation

### Date recorded

2026-12-21

### Decision

`se-scientific-record-kit` owns the canonical Scientific Record Preservation
contract and the record integrity checker that implements it.

### Rationale

Three research repositories use the same contract:
se-math-ops, se-pilot-identity-preservation-cryptographic-migration and
se-identity-preservation-proofs. Keeping the checker in one research
repository would make the others depend on that repository's research history.

### Consequences

- Consuming repositories keep a byte-identical copy of the contract at
  `contracts/RECORD_PRESERVATION.md`, and each freeze keeps its own copy
  (REQ-P03).
- Consuming repositories hold only the trusted workflow that selects the
  checker commit; the checker is not copied into them.
- Contract and checker versions are reviewed together.

---

## SRK-D-0002: Distribution and trusted validation are separate

### Date recorded

2026-12-21

### Decision

The kit is a PyPI package for ordinary use
(`uvx se-scientific-record-kit@latest check`).
Trusted scientific record validation uses a full reviewed commit SHA
selected by the consuming repository's trusted base workflow (REQ-H04).

### Rationale

A package release or version range can change without a change on the
protected base. A commit selected by the base workflow cannot be changed by
a proposed change. Pinning alone does not establish trust; the selection
must come from the trusted base.

### Consequences

- Trusted workflows run a checkout of the selected commit without
  installing it: `PYTHONPATH=<kit>/src python -m se_scientific_record_kit check`.
- The checker stays standard-library only.
- This is a specific exception to the ordinary preference for current
  tooling.

---

## SRK-D-0003: Rehearse each checker version once

### Date recorded

2026-12-21

### Decision

Each checker version is rehearsed once in a disposable repository.
Each consuming repository verifies its integration separately
(contract section 8).

### Consequences

- A consuming repository selects only a rehearsed checker commit.
- Ruleset behavior (Must Fail 15) is verified in each rehearsal and
  each consumer integration, not by the checker.

<!-- markdownlint-enable MD024 -->
