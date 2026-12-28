"""Validation helpers for caller-controlled session paths."""

from __future__ import annotations

from pathlib import Path, PureWindowsPath


def require_plain_filename(
    value: str,
    param: str,
    *,
    suffix: str | None = None,
    add_suffix: bool = False,
) -> str:
    """Return a safe plain file name or raise ``ValueError``.

    Tool callers may choose a file name, but never a directory.  Checking both
    POSIX and Windows separators keeps the rule consistent on every platform.
    """
    if not value or value in {".", ".."}:
        raise ValueError(f"{param} must be a non-empty plain file name")
    if any(ord(char) < 32 for char in value):
        raise ValueError(f"{param} must not contain control characters")

    windows = PureWindowsPath(value)
    if "/" in value or "\\" in value or windows.drive or Path(value).is_absolute():
        raise ValueError(f"{param} must be a plain file name without folders")

    if suffix is not None:
        if add_suffix and not value.lower().endswith(suffix.lower()):
            value = f"{value}{suffix}"
        if not value.lower().endswith(suffix.lower()):
            raise ValueError(f"{param} must end with {suffix}")

    return value


def resolve_session_path(workdir: Path, value: str, param: str) -> Path:
    """Resolve a caller path beneath ``workdir`` and reject escapes.

    ``Path.resolve`` also follows existing symlinks, preventing a symlink in a
    session from redirecting a later read or write outside that session.
    """
    if not value or any(ord(char) < 32 for char in value):
        raise ValueError(f"{param} must be a non-empty relative path")

    windows = PureWindowsPath(value)
    candidate_input = Path(value)
    if candidate_input.is_absolute() or windows.is_absolute() or windows.drive:
        raise ValueError(f"{param} must be relative to the session directory")

    root = workdir.resolve()
    candidate = (root / candidate_input).resolve(strict=False)
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"{param} must stay inside the session directory") from exc
    if candidate == root:
        raise ValueError(f"{param} must identify a file inside the session directory")
    return candidate
