from __future__ import annotations

import logging
import re
import shutil
from pathlib import Path

from .models import Playlist, RunProfile, Track

logger = logging.getLogger(__name__)


def _safe_name(name: str) -> str:
    return re.sub(r"[^\w\- ]+", "_", name).strip() or "playlist"


def _format_track_filename(index: int, track: Track) -> str:
    prefix = f"{index:02d}"
    artist = track.artist or "Unknown"
    title = track.title or track.source_path.stem
    return f"{prefix} - {artist} - {title}.mp3"


def _target_folder(base: Path, playlist_name: str) -> Path:
    return base / _safe_name(playlist_name)


def sync_playlist(
    playlist: Playlist,
    destination_music_dir: Path,
    mode: str = "incremental",
) -> list[Path]:
    """
    Copy playlist MP3s to COROS Music directory.
    mode: 'full' clears the playlist folder first, 'incremental' only adds missing files.
    Returns list of destination file paths.
    """
    if not destination_music_dir.exists():
        raise FileNotFoundError(f"Destination {destination_music_dir} not found")

    dest_dir = _target_folder(destination_music_dir, playlist.name)
    dest_dir.mkdir(parents=True, exist_ok=True)

    if mode == "full":
        for existing in dest_dir.glob("*.mp3"):
            existing.unlink(missing_ok=True)
            logger.info("Removed existing file %s", existing)

    copied: list[Path] = []
    for idx, track in enumerate(playlist.tracks, start=1):
        if not track.mp3_path:
            logger.warning("Track %s has no mp3_path, skipping", track.title)
            continue
        src = track.mp3_path
        if not src.exists():
            logger.warning("MP3 source missing for %s at %s", track.title, src)
            continue
        dst = dest_dir / _format_track_filename(idx, track)
        if dst.exists() and mode == "incremental":
            logger.info("Skipping existing file %s", dst)
            continue
        shutil.copy2(src, dst)
        logger.info("Copied %s -> %s", src, dst)
        copied.append(dst)
    return copied


def sync_run_profile(profile: RunProfile, destination_music_dir: Path, mode: str = "incremental") -> list[Path]:
    """
    Convenience wrapper to sync the playlist attached to a RunProfile.
    """
    return sync_playlist(profile.playlist, destination_music_dir, mode=mode)

