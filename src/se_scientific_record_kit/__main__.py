"""Run the checker as a module: python -m se_scientific_record_kit check.

Trusted workflows can run a reviewed checkout without installing it:
PYTHONPATH=<kit>/src python -m se_scientific_record_kit check --base origin/main
"""

from .cli import main

raise SystemExit(main())
