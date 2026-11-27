"""Stable application contracts shared across core capabilities and adapters."""
from __future__ import annotations


class ImportCancelled(Exception):
    """Raised when a running import job is deliberately cancelled."""


class ProjectStateError(RuntimeError):
    """A recoverable project-state block with a user-facing explanation.

    This remains a ``RuntimeError`` for backwards compatibility. Callers should
    present the message as an expected local recovery condition rather than an
    internal server failure.
    """
