from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class Track:
    id: str
    title: str
    artist: str
    album: Optional[str] = None
    duration_seconds: Optional[int] = None
    source_path: Path = field(default_factory=Path)
    mp3_path: Optional[Path] = None
    usage: Optional[str] = None


@dataclass
class Playlist:
    name: str
    tracks: list[Track] = field(default_factory=list)


@dataclass
class RunProfile:
    name: str
    description: str
    playlist: Playlist
    notes: Optional[str] = None

