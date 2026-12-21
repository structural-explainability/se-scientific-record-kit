# Contributing

## Setup

Install [uv](https://docs.astral.sh/uv/).

Clone this repository and open a terminal in its root directory.

```shell
uv sync
```

## Development

Run the standard checks and build the documentation.

```shell
uv run pytest
uv run ruff check .
uv run ty check
uv run --group docs zensical build
```

Inspect the local command-line interface using `uv run <command> --help`.
See [README.md](README.md) for the project-specific command.

## Pull Requests

- Keep each pull request focused on one change.
- Include tests for new or changed behavior.
- Keep `ruff`, `ty`, `pytest` and the documentation build passing.
- Keep implementation, tests and documentation consistent.
- Verify expected behavior for both valid and invalid inputs.
- Document notable changes in [CHANGELOG.md](CHANGELOG.md).
- Credit people, models and tools completely.

## Versioning and Releases

See [CHANGELOG.md](CHANGELOG.md) for the release procedure.

## Licensing

Contributions are licensed under the [License](LICENSE).
