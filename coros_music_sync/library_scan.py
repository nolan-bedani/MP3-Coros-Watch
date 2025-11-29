from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Iterable, List

from .models import Track

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".mp3", ".flac", ".wav", ".m4a", ".aac", ".ogg"}

try:
    import mutagen  # type: ignore
except ImportError:  # pragma: no cover
    mutagen = None
    logger.warning("mutagen not installed; metadata will be minimal")


def _extract_metadata(path: Path) -> dict:
    if not mutagen:
        return {}
    try:
        info = mutagen.File(path)
        if not info:
            return {}
        tags = info.tags or {}
        def _first(key: str) -> str | None:
            val = tags.get(key)
            if isinstance(val, list):
                return str(val[0])
            if val is not None:
                return str(val)
            return None
        duration = int(getattr(info.info, "length", 0)) or None
        return {
            "title": _first("TIT2") or path.stem,
            "artist": _first("TPE1") or "Unknown",
            "album": _first("TALB"),
            "duration_seconds": duration,
        }
    except Exception as exc:  # pragma: no cover - defensive
        logger.debug("Metadata read failed for %s: %s", path, exc)
        return {}


def scan_library(roots: Iterable[Path]) -> List[Track]:
    """
    Recursively scan roots for audio files and build Track objects.
    """
    tracks: list[Track] = []
    for root in roots:
        if not root.exists():
            logger.warning("Library root missing: %s", root)
            continue
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            meta = _extract_metadata(path)
            track = Track(
                id=str(uuid.uuid4()),
                title=meta.get("title") or path.stem,
                artist=meta.get("artist") or "Unknown",
                album=meta.get("album"),
                duration_seconds=meta.get("duration_seconds"),
                source_path=path,
                mp3_path=None,
            )
            tracks.append(track)
    logger.info("Scan complete: %d tracks found", len(tracks))
    return tracks


def search_tracks(tracks: Iterable[Track], query: str) -> list[Track]:
    """
    Case-insensitive search over title/artist/album.
    """
    q = query.lower()
    return [
        t
        for t in tracks
        if q in t.title.lower() or q in t.artist.lower() or (t.album and q in t.album.lower())
    ]


def filter_by_extension(tracks: Iterable[Track], extensions: set[str]) -> list[Track]:
    ext_lower = {e.lower() for e in extensions}
    return [t for t in tracks if t.source_path.suffix.lower() in ext_lower]

