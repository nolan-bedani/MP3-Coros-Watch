from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict

CONFIG_PATH = Path("config.json")

DEFAULT_CONFIG: Dict[str, Any] = {
    "library_roots": [],
    "bitrate": "192k",
    "mp3_output_dir": "output_mp3",
    "last_coros_mount": None,
    "profiles": [],
}


def load_config(path: Path = CONFIG_PATH) -> Dict[str, Any]:
    """
    Load configuration from JSON, falling back to defaults when missing.
    Unknown keys are preserved.
    """
    if not path.exists():
        logging.getLogger(__name__).info("Config file not found, using defaults at %s", path)
        return DEFAULT_CONFIG.copy()

    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as exc:
        logging.getLogger(__name__).warning("Config file corrupt, using defaults: %s", exc)
        return DEFAULT_CONFIG.copy()

    merged = DEFAULT_CONFIG.copy()
    merged.update(data)
    return merged


def save_config(config: Dict[str, Any], path: Path = CONFIG_PATH) -> None:
    """
    Persist configuration to disk, ensuring parent directories exist.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)
