from __future__ import annotations

from coros_music_sync import config as config_module
from coros_music_sync.logging_setup import setup_logging
from coros_music_sync.gui import run_gui


def main() -> None:
    setup_logging()
    app_config = config_module.load_config()
    run_gui(app_config)


if __name__ == "__main__":
    main()

