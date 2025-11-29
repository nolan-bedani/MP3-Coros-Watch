from __future__ import annotations

import csv
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Tuple

from .models import Playlist, Track

logger = logging.getLogger(__name__)


@dataclass
class PlaylistImportResult:
    playlist: Playlist
    unresolved: list[dict]
    entries: list[dict]


def _normalize(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"\s+", " ", text)
    return text


def _match_track(entry: dict, library_tracks: Iterable[Track]) -> Track | None:
    title = _normalize(entry.get("title", ""))
    artist = _normalize(entry.get("artist", ""))
    album = _normalize(entry.get("album", ""))
    candidates: list[Track] = []
    for track in library_tracks:
        if title and _normalize(track.title) != title:
            continue
        if artist and _normalize(track.artist) != artist:
            continue
        if album and track.album and _normalize(track.album) != album:
            continue
        candidates.append(track)
    if candidates:
        return candidates[0]
    return None


def _build_playlist(name: str, entries: list[dict], library_tracks: Iterable[Track]) -> PlaylistImportResult:
    playlist = Playlist(name=name, tracks=[])
    unresolved: list[dict] = []
    for entry in entries:
        match = _match_track(entry, library_tracks)
        if match:
            playlist.tracks.append(match)
        else:
            unresolved.append(entry)
    logger.info(
        "Playlist '%s': %d resolved, %d unresolved",
        name,
        len(playlist.tracks),
        len(unresolved),
    )
    return PlaylistImportResult(playlist=playlist, unresolved=unresolved, entries=list(entries))


def import_csv(path: Path, library_tracks: Iterable[Track]) -> PlaylistImportResult:
    """
    Import playlist entries from CSV. Expected columns: Track Name, Artist Name, Album Name (optional).
    """
    entries: list[dict] = []
    with path.open("r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            entries.append(
                {
                    "title": row.get("Track Name") or row.get("Title") or "",
                    "artist": row.get("Artist Name") or row.get("Artist") or "",
                    "album": row.get("Album Name") or row.get("Album") or "",
                }
            )
    return _build_playlist(path.stem, entries, library_tracks)


def import_m3u(path: Path, library_tracks: Iterable[Track]) -> PlaylistImportResult:
    """
    Import playlist from M3U by matching basenames or titles against library.
    """
    entries: list[dict] = []
    with path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            candidate = Path(line)
            title = candidate.stem
            entries.append({"title": title, "artist": "", "album": ""})
    return _build_playlist(path.stem, entries, library_tracks)


def import_manual_list(name: str, lines: List[str], library_tracks: Iterable[Track]) -> PlaylistImportResult:
    """
    Import from freeform lines like 'Artist - Title' or 'Title'.
    """
    entries: list[dict] = []
    for raw in lines:
        if not raw.strip():
            continue
        if " - " in raw:
            artist, title = raw.split(" - ", 1)
            entries.append({"title": title.strip(), "artist": artist.strip(), "album": ""})
        else:
            entries.append({"title": raw.strip(), "artist": "", "album": ""})
    return _build_playlist(name, entries, library_tracks)


def rematch_playlist(result: PlaylistImportResult, library_tracks: Iterable[Track]) -> PlaylistImportResult:
    """
    Re-run matching for an existing playlist import result with updated library tracks.
    """
    return _build_playlist(result.playlist.name, list(result.entries), library_tracks)
