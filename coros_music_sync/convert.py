from __future__ import annotations

import logging
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)


def convert_to_mp3(src: Path, dst: Path, bitrate: str = "192k") -> None:
    """
    Convert audio file src to MP3 using ffmpeg (libmp3lame) into dst.
    Raises CalledProcessError on failure.
    """
    dst.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg",
        "-y",
        "-i",
        str(src),
        "-vn",
        "-c:a",
        "libmp3lame",
        "-b:a",
        bitrate,
        str(dst),
    ]
    logger.info("Converting %s -> %s (%s)", src, dst, bitrate)
    try:
        result = subprocess.run(command, capture_output=True, text=True)
    except FileNotFoundError as exc:
        logger.error("ffmpeg introuvable dans le PATH")
        raise RuntimeError("ffmpeg introuvable dans le PATH") from exc
    if result.returncode != 0:
        logger.error("ffmpeg failed: %s", result.stderr.strip())
        raise subprocess.CalledProcessError(
            result.returncode, command, output=result.stdout, stderr=result.stderr
        )
    logger.debug("ffmpeg stdout: %s", result.stdout.strip())
