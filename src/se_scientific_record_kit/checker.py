"""Scientific record integrity checks (contracts/RECORD_PRESERVATION.md 0.2.0).

The checker is a verification command (Lesson 20): it reads git objects
and reports findings. It never modifies the repository.

Two inputs:

- head: the state being checked (a pushed main, or a proposed merge).
- base (optional): a trusted prior state of main. When given, records that
  exist on the base are compared with head (REQ-R03, REQ-R05, REQ-F07).
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
import re
import tomllib

from .gitio import Repo
from .manifest import MANIFEST_NAME, ManifestFormatError, compare, parse

FREEZES = "freezes"
REGISTRATIONS = "registrations"
RESULTS = "results"
INTERPRETATIONS = "interpretations"
RECORD_ROOTS = (FREEZES, REGISTRATIONS, RESULTS, INTERPRETATIONS)

# Preservation infrastructure. Changing it in the same change as a
# scientific record is refused (contract section 9, Must Fail 12).
# The checker itself lives in se-scientific-record-kit; a consuming repository
# holds only the workflow that selects the checker commit (contract REQ-H04).
INFRASTRUCTURE_PREFIXES = (
    ".github/workflows/record-integrity",
    ".gitattributes",
    "contracts/RECORD_PRESERVATION.md",
)

GOVERNING_CONTRACT = "contracts/RECORD_PRESERVATION.md"
RUN_RECORD = "RUN.toml"
TERMINAL_STATUSES = frozenset({"completed", "failed", "aborted", "not-executed"})

FREEZE_ID = re.compile(r"^freeze-\d{2}$")
RUN_ID = re.compile(r"^\d{8}T\d{6}Z$")
INTERPRETATION_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
FREEZE_TAG = re.compile(r"^(?P<freeze>freeze-\d{2})-a(?P<attempt>\d{2})$")
RUN_TAG = re.compile(
    r"^(?P<freeze>freeze-\d{2})-run-(?P<run>\d{8}T\d{6}Z)-a(?P<attempt>\d{2})$"
)


@dataclass(frozen=True)
class Finding:
    """One integrity finding. code is stable and asserted by tests."""

    code: str
    path: str
    message: str

    def __str__(self) -> str:
        """Render the finding for terminal output."""
        return f"{self.code} {self.path}: {self.message}"


@dataclass
class Report:
    """Collected findings for one check."""

    errors: list[Finding] = field(default_factory=list)
    warnings: list[Finding] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Return True when there are no errors."""
        return not self.errors

    def codes(self) -> set[str]:
        """Return the set of error codes."""
        return {f.code for f in self.errors}

    def error(self, code: str, path: str, message: str) -> None:
        """Record an error."""
        self.errors.append(Finding(code, path, message))

    def warn(self, code: str, path: str, message: str) -> None:
        """Record a warning."""
        self.warnings.append(Finding(code, path, message))


@dataclass(frozen=True)
class RecordKey:
    """Identity of a finalizable record: a freeze, or a run within a freeze."""

    freeze: str
    run: str | None = None

    @property
    def directory(self) -> str:
        """Return the record's directory path."""
        if self.run is None:
            return f"{FREEZES}/{self.freeze}"
        return f"{RESULTS}/{self.freeze}/{self.run}"


def _parse_tag(tag: str) -> RecordKey | None:
    if m := FREEZE_TAG.match(tag):
        return RecordKey(m["freeze"])
    if m := RUN_TAG.match(tag):
        return RecordKey(m["freeze"], m["run"])
    return None


def _subdirs(paths: Iterable[str], prefix: str) -> set[str]:
    """Return immediate child names of prefix that contain files."""
    names = set()
    for path in paths:
        if path.startswith(prefix + "/"):
            rest = path[len(prefix) + 1 :]
            if "/" in rest:
                names.add(rest.split("/", 1)[0])
    return names


def _load_toml(report: Report, code: str, path: str, data: bytes) -> dict | None:
    try:
        return tomllib.loads(data.decode())
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        report.error(code, path, f"not valid TOML: {exc}")
        return None


class Checker:
    """Check scientific record integrity at head, optionally against a base."""

    def __init__(self, repo: Repo, head: str = "HEAD", base: str | None = None) -> None:
        """Resolve head and base to commits."""
        self.repo = repo
        head_commit = repo.commit_of(head)
        if head_commit is None:
            raise ValueError(f"head {head!r} does not resolve to a commit")
        self.head = head_commit
        self.base: str | None = None
        if base is not None:
            self.base = repo.commit_of(base)
            if self.base is None:
                raise ValueError(f"base {base!r} does not resolve to a commit")
        self.report = Report()
        self.files = {
            p: b
            for root in RECORD_ROOTS
            for p, b in repo.files(self.head, root).items()
        }
        self.accepted_tags: dict[RecordKey, str] = {}

    # ------------------------------------------------------------------
    def run(self) -> Report:
        """Run every check and return the report."""
        self._check_tags()
        self._check_freezes()
        registrations = self._check_registrations()
        runs = self._check_runs(registrations)
        self._check_interpretations(runs)
        if self.base is not None:
            self._check_against_base()
        return self.report

    # ------------------------------------------------------------------
    def _files_under(self, directory: str) -> dict[str, bytes]:
        prefix = directory + "/"
        return {
            p[len(prefix) :]: b for p, b in self.files.items() if p.startswith(prefix)
        }

    def _is_finalized(self, directory: str) -> bool:
        return f"{directory}/{MANIFEST_NAME}" in self.files

    def _check_tags(self) -> None:
        """REQ-H02: reachable tags have directories; one tag per record."""
        by_record: dict[RecordKey, list[str]] = defaultdict(list)
        for tag in self.repo.tags_merged(self.head, "freeze-*"):
            key = _parse_tag(tag)
            if key is None:
                self.report.error("TAG_MALFORMED", tag, "unrecognized scientific tag")
                continue
            by_record[key].append(tag)
        for key, tags in sorted(by_record.items(), key=lambda kv: kv[0].directory):
            if len(tags) > 1:
                self.report.error(
                    "TAG_MULTIPLE",
                    key.directory,
                    f"multiple finalization tags reachable: {', '.join(tags)}",
                )
                continue
            if not self._is_finalized(key.directory):
                self.report.error(
                    "TAG_ORPHAN",
                    key.directory,
                    f"tag {tags[0]} is reachable but no finalized directory exists",
                )
                continue
            self.accepted_tags[key] = tags[0]

    def _check_finalized(self, key: RecordKey) -> None:
        """REQ-F01..F04. Verify finalized content against its manifest and tag."""
        self._check_manifest(key.directory)
        self._check_finalization_tag(key)

    def _check_manifest(self, directory: str) -> None:
        """Verify that the manifest matches the directory contents."""
        contents = self._files_under(directory)
        try:
            manifest = parse(contents[MANIFEST_NAME])
        except ManifestFormatError as exc:
            self.report.error("MANIFEST_MALFORMED", directory, str(exc))
        else:
            diff = compare(manifest, contents)
            for path in diff.missing:
                self.report.error(
                    "MANIFEST_FILE_MISSING", f"{directory}/{path}", "listed file absent"
                )
            for path in diff.added:
                self.report.error(
                    "MANIFEST_FILE_ADDED",
                    f"{directory}/{path}",
                    "unlisted file present",
                )
            for path in diff.modified:
                self.report.error(
                    "MANIFEST_FILE_MODIFIED", f"{directory}/{path}", "digest differs"
                )

    def _check_finalization_tag(self, key: RecordKey) -> None:
        """Verify that the finalization tag identifies the current contents."""
        directory = key.directory
        tag = self.accepted_tags.get(key)
        if tag is None:
            if not any(
                _parse_tag(t) == key
                for t in self.repo.tags_merged(self.head, "freeze-*")
            ):
                self.report.error(
                    "TAG_MISSING",
                    directory,
                    "finalized directory has no reachable finalization tag",
                )
            return
        tag_commit = self.repo.commit_of(tag)
        assert tag_commit is not None
        if self.repo.tree_id(tag_commit, directory) != self.repo.tree_id(
            self.head, directory
        ):
            self.report.error(
                "TAG_CONTENT_MISMATCH", directory, f"contents differ from tag {tag}"
            )

    def _check_freezes(self) -> None:
        paths = [p for p in self.files if p.startswith(FREEZES + "/")]
        for name in sorted(_subdirs(paths, FREEZES)):
            if not FREEZE_ID.match(name):
                continue  # templates and notes; never finalized
            key = RecordKey(name)
            if not self._is_finalized(key.directory):
                continue  # draft freezes may exist on main (REQ-F07)
            self._check_finalized(key)
            if f"{key.directory}/{GOVERNING_CONTRACT}" not in self.files:
                self.report.error(
                    "CONTRACT_MISSING",
                    key.directory,
                    f"missing {GOVERNING_CONTRACT} (REQ-P03)",
                )

    def _check_registrations(self) -> dict[RecordKey, str]:
        """Return {run key: registration path} for well-formed registrations."""
        found: dict[RecordKey, str] = {}
        for path, data in sorted(self.files.items()):
            if not path.startswith(REGISTRATIONS + "/"):
                continue
            parts = path.split("/")
            if (
                len(parts) != 3
                or not FREEZE_ID.match(parts[1])
                or not parts[2].endswith(".toml")
                or not RUN_ID.match(parts[2].removesuffix(".toml"))
            ):
                self.report.error(
                    "UNRECOGNIZED_RECORD_PATH",
                    path,
                    "expected registrations/freeze-NN/RUN_ID.toml",
                )
                continue
            key = RecordKey(parts[1], parts[2].removesuffix(".toml"))
            record = _load_toml(self.report, "REGISTRATION_INVALID", path, data)
            if record is None:
                continue
            if record.get("freeze") != key.freeze or record.get("run_id") != key.run:
                self.report.error(
                    "REGISTRATION_INVALID",
                    path,
                    "freeze and run_id must match the path",
                )
                continue
            found[key] = path
        return found

    def _check_runs(self, registrations: dict[RecordKey, str]) -> set[RecordKey]:
        """Verify run records and reconcile them with registrations."""
        finalized: set[RecordKey] = set()
        references: dict[tuple[str, str], list[str]] = defaultdict(list)

        for key in self._iter_finalized_runs():
            finalized.add(key)
            self._check_finalized(key)
            self._check_run_file(key, registrations, references)

        self._reconcile_registrations(registrations, references, finalized)
        return finalized

    def _iter_finalized_runs(self) -> Iterable[RecordKey]:
        """Validate result paths and yield finalized run identifiers."""
        paths = [p for p in self.files if p.startswith(RESULTS + "/")]
        for path in paths:
            if path.count("/") < 3:
                self.report.error(
                    "UNRECOGNIZED_RECORD_PATH",
                    path,
                    "expected results/freeze-NN/RUN_ID/...",
                )
        for freeze in sorted(_subdirs(paths, RESULTS)):
            if not FREEZE_ID.match(freeze):
                self.report.error(
                    "UNRECOGNIZED_RECORD_PATH", f"{RESULTS}/{freeze}", "not a freeze id"
                )
                continue
            for run in sorted(_subdirs(paths, f"{RESULTS}/{freeze}")):
                key = RecordKey(freeze, run)
                directory = key.directory
                if not RUN_ID.match(run):
                    self.report.error(
                        "RUN_ID_MALFORMED", directory, "expected YYYYMMDDTHHMMSSZ"
                    )
                    continue
                if not self._is_finalized(directory):
                    self.report.error(
                        "RUN_NOT_FINALIZED",
                        directory,
                        "run directories on main must be finalized (REQ-F07)",
                    )
                    continue
                yield key

    def _check_run_file(
        self,
        key: RecordKey,
        registrations: dict[RecordKey, str],
        references: dict[tuple[str, str], list[str]],
    ) -> None:
        """Load and verify the record file for a finalized run."""
        directory = key.directory
        record_path = f"{directory}/{RUN_RECORD}"
        if record_path not in self.files:
            self.report.error("STATUS_MISSING", directory, f"missing {RUN_RECORD}")
            return
        record = _load_toml(
            self.report,
            "RUN_RECORD_INVALID",
            record_path,
            self.files[record_path],
        )
        if record is None:
            return
        self._check_run_record(key, record_path, record, registrations, references)

    def _reconcile_registrations(
        self,
        registrations: dict[RecordKey, str],
        references: dict[tuple[str, str], list[str]],
        finalized: set[RecordKey],
    ) -> None:
        """Detect duplicate registration references and outstanding registrations."""
        for (freeze, run_id), dirs in references.items():
            if len(dirs) > 1:
                self.report.error(
                    "RUN_DUPLICATE_REGISTRATION",
                    f"{REGISTRATIONS}/{freeze}/{run_id}.toml",
                    f"referenced by multiple run records: {', '.join(sorted(dirs))}",
                )
        for key, path in registrations.items():
            if key not in finalized:
                self.report.warn(
                    "OUTSTANDING_REGISTRATION", path, "no finalized run record yet"
                )

    def _check_run_record(
        self,
        key: RecordKey,
        record_path: str,
        record: dict,
        registrations: dict[RecordKey, str],
        references: dict[tuple[str, str], list[str]],
    ) -> None:
        """Verify run status, identity, freeze reference, and prior registration."""
        status = record.get("status")
        if status is None:
            self.report.error("STATUS_MISSING", record_path, "no status")
        elif status not in TERMINAL_STATUSES:
            self.report.error(
                "STATUS_INVALID", record_path, f"status {status!r} is not terminal"
            )
        elif status == "not-executed" and not str(record.get("reason", "")).strip():
            self.report.error(
                "STATUS_REASON_MISSING", record_path, "not-executed requires a reason"
            )

        ref_freeze, ref_run = record.get("freeze"), record.get("run_id")
        references[(str(ref_freeze), str(ref_run))].append(key.directory)
        if ref_freeze != key.freeze or ref_run != key.run:
            self.report.error(
                "RUN_ID_MISMATCH",
                record_path,
                f"record names {ref_freeze}/{ref_run}; directory is {key.freeze}/{key.run}",
            )

        self._check_freeze_reference(key, record_path, record)
        self._check_prior_registration(key, registrations)

    def _check_freeze_reference(
        self,
        key: RecordKey,
        record_path: str,
        record: dict,
    ) -> None:
        """REQ-P02. Verify the accepted freeze tag resolves to the recorded commit."""
        freeze_tag, freeze_commit = (
            record.get("freeze_tag"),
            record.get("freeze_commit"),
        )
        accepted = self.accepted_tags.get(RecordKey(key.freeze))
        if not freeze_tag or not freeze_commit:
            self.report.error(
                "FREEZE_REFERENCE_MISSING",
                record_path,
                "freeze_tag and freeze_commit required",
            )
        elif self.repo.commit_of(f"refs/tags/{freeze_tag}") is None:
            self.report.error(
                "FREEZE_TAG_MISSING", record_path, f"tag {freeze_tag} does not exist"
            )
        elif freeze_tag != accepted:
            self.report.error(
                "FREEZE_TAG_NOT_ACCEPTED",
                record_path,
                f"{freeze_tag} is not the accepted tag ({accepted})",
            )
        elif self.repo.commit_of(f"refs/tags/{freeze_tag}") != freeze_commit:
            self.report.error(
                "FREEZE_COMMIT_MISMATCH",
                record_path,
                f"{freeze_tag} does not resolve to {freeze_commit}",
            )

    def _check_prior_registration(
        self,
        key: RecordKey,
        registrations: dict[RecordKey, str],
    ) -> None:
        """REQ-R05. Verify evidence of prior registration."""
        if key not in registrations:
            self.report.error(
                "RUN_UNREGISTERED", key.directory, "no registration for this run"
            )
            return
        registration = registrations[key]
        tag = self.accepted_tags.get(key)
        if tag is not None:
            tag_commit = self.repo.commit_of(tag)
            parent = self.repo.first_parent(tag_commit) if tag_commit else None
            if parent is None or not self.repo.exists(parent, registration):
                self.report.error(
                    "RUN_REGISTRATION_NOT_PRIOR",
                    key.directory,
                    "registration was not present before the run was finalized",
                )
                return
        is_new_run = self.base is not None and not self.repo.exists(
            self.base, key.directory
        )
        if is_new_run and not self.repo.exists(str(self.base), registration):
            self.report.error(
                "RUN_REGISTRATION_NOT_PRIOR",
                key.directory,
                "registration is not on the trusted base",
            )

    def _check_interpretations(self, runs: set[RecordKey]) -> None:
        """REQ-R02, REQ-R04. Verify interpretations and their references."""
        ids, records = self._load_interpretations()
        for path, record in records.items():
            self._check_supporting_runs(path, record, runs)
            self._check_superseded_interpretations(path, record, ids)

    def _load_interpretations(self) -> tuple[set[str], dict[str, dict]]:
        """Collect interpretations with valid paths, TOML, and matching identifiers."""
        ids: set[str] = set()
        records: dict[str, dict] = {}
        for path, data in sorted(self.files.items()):
            if not path.startswith(INTERPRETATIONS + "/") or not path.endswith(".toml"):
                continue
            stem = path.removeprefix(INTERPRETATIONS + "/").removesuffix(".toml")
            if "/" in stem or not INTERPRETATION_ID.match(stem):
                self.report.error(
                    "UNRECOGNIZED_RECORD_PATH", path, "expected interpretations/ID.toml"
                )
                continue
            record = _load_toml(self.report, "INTERPRETATION_INVALID", path, data)
            if record is None:
                continue
            if record.get("id") != stem:
                self.report.error(
                    "INTERPRETATION_INVALID", path, "id must match the file name"
                )
                continue
            ids.add(stem)
            records[path] = record
        return ids, records

    def _check_supporting_runs(
        self,
        path: str,
        record: dict,
        runs: set[RecordKey],
    ) -> None:
        """Verify each interpretation cites at least one finalized supporting run."""
        supports = record.get("supports")
        if not isinstance(supports, list) or not supports:
            self.report.error(
                "INTERPRETATION_INVALID",
                path,
                "supports must list at least one run",
            )
            supports = []
        for ref in supports:
            parts = str(ref).split("/")
            key = RecordKey(parts[0], parts[1]) if len(parts) == 2 else None
            if key is None or not any(
                p.startswith(key.directory + "/") for p in self.files
            ):
                self.report.error(
                    "REF_RUN_MISSING", path, f"supporting run {ref} does not exist"
                )
            elif key not in runs:
                self.report.error(
                    "REF_RUN_NOT_FINALIZED",
                    path,
                    f"supporting run {ref} is not finalized",
                )

    def _check_superseded_interpretations(
        self,
        path: str,
        record: dict,
        ids: set[str],
    ) -> None:
        """Verify that each superseded interpretation exists."""
        supersedes = record.get("supersedes", [])
        if not isinstance(supersedes, list):
            self.report.error(
                "INTERPRETATION_INVALID", path, "supersedes must be a list"
            )
            supersedes = []
        for ref in supersedes:
            if ref not in ids:
                self.report.error(
                    "REF_INTERPRETATION_MISSING",
                    path,
                    f"superseded interpretation {ref} does not exist",
                )

    def _check_against_base(self) -> None:
        """Compare scientific records with the trusted base."""
        assert self.base is not None
        self._check_existing_records(self.base)
        self._check_finalized_directories(self.base)
        self._check_infrastructure_changes(self.base)

    def _check_existing_records(self, base: str) -> None:
        """REQ-R03, REQ-R05. Verify existing registrations and interpretations."""
        for root, noun in (
            (REGISTRATIONS, "REGISTRATION"),
            (INTERPRETATIONS, "INTERPRETATION"),
        ):
            for path, data in self.repo.files(base, root).items():
                if path not in self.files:
                    self.report.error(
                        f"{noun}_DELETED", path, "removed since the trusted base"
                    )
                elif self.files[path] != data:
                    self.report.error(
                        f"{noun}_CHANGED", path, "modified since the trusted base"
                    )

    def _check_finalized_directories(self, base: str) -> None:
        """REQ-F07. Verify preservation of finalized freezes and results."""
        base_files = {
            p for root in (FREEZES, RESULTS) for p in self.repo.files(base, root)
        }
        for path in sorted(p for p in base_files if p.endswith("/" + MANIFEST_NAME)):
            directory = path.removesuffix("/" + MANIFEST_NAME)
            head_tree = self.repo.tree_id(self.head, directory)
            if head_tree is None:
                self.report.error(
                    "FINALIZED_DELETED", directory, "finalized directory removed"
                )
            elif not self._is_finalized(directory):
                self.report.error(
                    "FINALIZED_REVERTED",
                    directory,
                    "manifest removed from finalized directory",
                )
            elif head_tree != self.repo.tree_id(base, directory):
                self.report.error(
                    "FINALIZED_CHANGED", directory, "finalized directory changed"
                )

    def _check_infrastructure_changes(self, base: str) -> None:
        """Must Fail 12. Detect infrastructure changes accompanying record changes."""
        changed = (
            self.repo.git("diff", "--name-only", "-z", base, self.head)
            .stdout.decode()
            .split("\0")
        )
        changed = [p for p in changed if p]
        infra = [p for p in changed if p.startswith(INFRASTRUCTURE_PREFIXES)]
        records = [p for p in changed if p.split("/", 1)[0] in RECORD_ROOTS]
        if infra and records:
            self.report.error(
                "CHECKER_CHANGED_WITH_RECORDS",
                infra[0],
                "preservation infrastructure and scientific records changed together",
            )


def check(repo: Repo, head: str = "HEAD", base: str | None = None) -> Report:
    """Check repository record integrity."""
    return Checker(repo, head, base).run()
