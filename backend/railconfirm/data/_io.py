"""Shared atomic file I/O utilities for the data layer.

Provides crash-safe write helpers used across the data package to ensure that
file-write interruptions never corrupt or truncate an existing file.

The commit step uses a bounded retry around ``os.replace``: on Windows,
``MoveFileExW`` with ``MOVEFILE_REPLACE_EXISTING`` can transiently fail with a
sharing violation when a concurrent writer, a search indexer or an antivirus
scanner holds the destination open for a few milliseconds. Retrying the rename
tolerates that window; if it persists, the original error is re-raised so a
genuine permission problem is still reported rather than hidden.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import pandas as pd

# Bounded retry budget for the atomic rename. Worst-case added latency is about
# half a second before the original error is re-raised.
_REPLACE_RETRY_ATTEMPTS = 10
_REPLACE_RETRY_DELAY_SECONDS = 0.01


def _replace_with_retry(temp_path: Path, target: Path) -> None:
    """Rename *temp_path* onto *target*, tolerating a transient sharing violation."""
    for attempt in range(1, _REPLACE_RETRY_ATTEMPTS + 1):
        try:
            os.replace(temp_path, target)
            return
        except PermissionError:
            if attempt == _REPLACE_RETRY_ATTEMPTS:
                raise
            time.sleep(_REPLACE_RETRY_DELAY_SECONDS * attempt)


def _sync_dir(dir_path: Path) -> None:
    """Best-effort directory fsync on POSIX platforms to ensure directory entry persistence."""
    if hasattr(os, "O_DIRECTORY"):
        try:
            fd = os.open(str(dir_path), os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        except OSError:
            pass


def atomic_write_text(path: Path | str, text: str, *, encoding: str = "utf-8") -> Path:
    """Atomically write text to *path* using a temp file + os.replace.

    If the write or fsync fails the original file at *path* (if any) is not
    modified. The temp file is cleaned up on failure. Preserves existing file
    permissions if *path* exists.

    Returns the resolved destination path.
    """
    target = Path(path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    existing_mode = None
    if target.exists():
        try:
            existing_mode = target.stat().st_mode
        except OSError:
            pass

    temp_file = tempfile.NamedTemporaryFile(
        mode="w",
        encoding=encoding,
        dir=target.parent,
        delete=False,
        prefix=f".tmp_{target.name}_",
    )
    temp_path = Path(temp_file.name)
    try:
        temp_file.write(text)
        temp_file.flush()
        os.fsync(temp_file.fileno())
        temp_file.close()
        if existing_mode is not None:
            try:
                os.chmod(temp_path, existing_mode)
            except OSError:
                pass
        _replace_with_retry(temp_path, target)
        _sync_dir(target.parent)
        return target
    except Exception:
        temp_file.close()
        if temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass
        raise


def atomic_write_json(
    path: Path | str,
    data: Any,
    *,
    indent: int = 2,
    sort_keys: bool = False,
    encoding: str = "utf-8",
) -> Path:
    """Atomically write JSON data to *path* using a temp file + os.replace.

    Equivalent to ``atomic_write_text`` but accepts an arbitrary serialisable
    object and formats it with :func:`json.dumps`.
    """
    text = json.dumps(data, indent=indent, sort_keys=sort_keys) + "\n"
    return atomic_write_text(path, text, encoding=encoding)


def atomic_write_csv(
    path: Path | str,
    df: pd.DataFrame,
    *,
    index: bool = False,
    encoding: str = "utf-8",
    **kwargs: Any,
) -> Path:
    """Atomically write a pandas DataFrame to CSV at *path* using a temporary file.

    Guarantees that write failures or interruptions never leave a partial or
    truncated CSV file. Streams the DataFrame directly to the temporary file
    without buffering the entire serialized CSV in memory, flushes, fsyncs,
    preserves existing file permissions if present, and commits atomically via
    ``os.replace``.
    """
    target = Path(path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    existing_mode = None
    if target.exists():
        try:
            existing_mode = target.stat().st_mode
        except OSError:
            pass

    temp_file = tempfile.NamedTemporaryFile(
        mode="w",
        encoding=encoding,
        newline="",
        dir=target.parent,
        delete=False,
        prefix=f".tmp_{target.name}_",
    )
    temp_path = Path(temp_file.name)
    try:
        df.to_csv(temp_file, index=index, **kwargs)
        temp_file.flush()
        os.fsync(temp_file.fileno())
        temp_file.close()
        if existing_mode is not None:
            try:
                os.chmod(temp_path, existing_mode)
            except OSError:
                pass
        _replace_with_retry(temp_path, target)
        _sync_dir(target.parent)
        return target
    except Exception:
        temp_file.close()
        if temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass
        raise


def atomic_copy_file(source: Path | str, destination: Path | str) -> Path:
    """Atomically copy *source* file to *destination* using a temporary file + os.replace.

    Guarantees that an interrupted copy never leaves a partial, zero-byte, or
    corrupted file at *destination*. Uses a temporary file in the destination's
    parent directory (ensuring same-filesystem placement), flushes and fsyncs the
    copied bytes, and atomically renames via ``os.replace``.

    Platform note:
    On POSIX systems, ``os.replace`` is an atomic rename within the same mount.
    On Windows (NTFS), ``os.replace`` uses ``MoveFileExW`` with
    ``MOVEFILE_REPLACE_EXISTING``, which is atomic at the directory entry level
    provided no conflicting non-shared handle is held open.
    """
    src = Path(source).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Source file does not exist: {src}")

    dst = Path(destination).resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)
    temp_file = tempfile.NamedTemporaryFile(
        dir=dst.parent,
        delete=False,
        prefix=f".tmp_{dst.name}_",
    )
    temp_path = Path(temp_file.name)
    try:
        temp_file.close()
        shutil.copy2(src, temp_path)
        with open(temp_path, "r+b") as f:
            os.fsync(f.fileno())
        _replace_with_retry(temp_path, dst)
        _sync_dir(dst.parent)
        return dst
    except Exception:
        if temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass
        raise
