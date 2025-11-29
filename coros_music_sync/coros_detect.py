from __future__ import annotations

import logging
import string
from pathlib import Path

logger = logging.getLogger(__name__)


def _candidate_roots() -> list[Path]:
    roots: list[Path] = []
    for letter in string.ascii_uppercase:
        root = Path(f"{letter}:\\")
        if root.exists():
            roots.append(root)
    # Common mount points on other OS
    for mount_root in (Path("/Volumes"), Path("/media")):
        if mount_root.exists():
            roots.extend([p for p in mount_root.iterdir() if p.is_dir()])
    return roots


def find_coros_music_directory() -> Path | None:
    """
    Return Path to COROS Music directory if detected, else None.
    Detection heuristic: drive root containing 'Music' directory.
    """
    candidates = list_coros_music_directories()
    if not candidates:
        logger.info("COROS watch not detected")
        return None
    with_maps = [c for c in candidates if (c.parent / "Maps").is_dir()]
    choice = with_maps[0] if with_maps else candidates[0]
    if len(candidates) > 1:
        logger.info("Multiple potential COROS devices found, selecting %s", choice)
    else:
        logger.info("Potential COROS music directory found at %s", choice)
    return choice


def list_coros_music_directories() -> list[Path]:
    """
    List candidate Music directories across mounted volumes.
    """
    candidates: list[Path] = []
    for root in _candidate_roots():
        music_dir = root / "Music"
        if music_dir.is_dir():
            candidates.append(music_dir)
    return candidates
