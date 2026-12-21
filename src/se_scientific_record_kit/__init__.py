"""Scientific record integrity checker (contracts/RECORD_PRESERVATION.md 0.2.0).

Maintained independently of the frozen scientific instruments.
Standard library only, so the commit selected by the trusted base workflow
can run without installing anything from a proposed change.
"""

from .checker import Finding, Report, check
from .gitio import Repo

__all__ = ["Finding", "Repo", "Report", "check"]
