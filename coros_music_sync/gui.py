from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Optional

from PySide6 import QtWidgets, QtCore, QtGui

from . import config as config_module
from .convert import convert_to_mp3
from .coros_detect import find_coros_music_directory, list_coros_music_directories
from .coros_sync import sync_playlist
from .library_scan import scan_library
from .models import Playlist, Track
from .playlist_import import (
    PlaylistImportResult,
    import_csv,
    import_manual_list,
    import_m3u,
    rematch_playlist,
)

logger = logging.getLogger(__name__)


class QtLogHandler(logging.Handler):
    """
    Logging handler that writes to a QTextEdit.
    """

    def __init__(self, widget: QtWidgets.QTextEdit):
        super().__init__()
        self.widget = widget

    def emit(self, record: logging.LogRecord) -> None:
        msg = self.format(record)
        QtCore.QMetaObject.invokeMethod(
            self.widget,
            "append",
            QtCore.Qt.ConnectionType.QueuedConnection,
            QtCore.Q_ARG(str, msg),
        )


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, app_config: dict):
        super().__init__()
        self.setWindowTitle("COROS Music Sync")
        self.resize(900, 650)
        self.app_config = app_config
        self.mp3_output_dir = Path(self.app_config.get("mp3_output_dir", "output_mp3"))
        self.library_tracks: list[Track] = []
        self.playlists: dict[str, PlaylistImportResult] = {}
        self.current_playlist: Optional[Playlist] = None

        self.tabs = QtWidgets.QTabWidget()
        self.setCentralWidget(self.tabs)

        self._init_library_tab()
        self._init_playlist_tab()
        self._init_sync_tab()
        self._init_log_dock()

        self._refresh_config_view()
        self._restore_last_mount()

    # ---------- Logging dock ----------
    def _init_log_dock(self) -> None:
        self.log_view = QtWidgets.QTextEdit()
        self.log_view.setReadOnly(True)
        dock = QtWidgets.QDockWidget("Logs")
        dock.setWidget(self.log_view)
        self.addDockWidget(QtCore.Qt.DockWidgetArea.BottomDockWidgetArea, dock)

        handler = QtLogHandler(self.log_view)
        formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        handler.setFormatter(formatter)
        logging.getLogger().addHandler(handler)

    # ---------- Library Tab ----------
    def _init_library_tab(self) -> None:
        widget = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(widget)

        self.library_list = QtWidgets.QListWidget()
        layout.addWidget(QtWidgets.QLabel("Dossiers de bibliothèque"))
        layout.addWidget(self.library_list)

        btn_row = QtWidgets.QHBoxLayout()
        add_btn = QtWidgets.QPushButton("Ajouter un dossier")
        rem_btn = QtWidgets.QPushButton("Supprimer le dossier sélectionné")
        scan_btn = QtWidgets.QPushButton("Scanner la bibliothèque")
        btn_row.addWidget(add_btn)
        btn_row.addWidget(rem_btn)
        btn_row.addWidget(scan_btn)
        layout.addLayout(btn_row)

        settings_form = QtWidgets.QFormLayout()
        self.bitrate_input = QtWidgets.QLineEdit(self.app_config.get("bitrate", "192k"))
        self.bitrate_input.setMaximumWidth(150)
        settings_form.addRow("Bitrate MP3", self.bitrate_input)
        output_row = QtWidgets.QHBoxLayout()
        self.output_dir_edit = QtWidgets.QLineEdit(str(self.mp3_output_dir))
        browse_output_btn = QtWidgets.QPushButton("Parcourir...")
        output_row.addWidget(self.output_dir_edit)
        output_row.addWidget(browse_output_btn)
        output_container = QtWidgets.QWidget()
        output_container.setLayout(output_row)
        settings_form.addRow("Dossier MP3", output_container)
        layout.addLayout(settings_form)

        self.scan_status = QtWidgets.QLabel("0 pistes indexées")
        layout.addWidget(self.scan_status)

        add_btn.clicked.connect(self._add_library_folder)
        rem_btn.clicked.connect(self._remove_selected_library_folder)
        scan_btn.clicked.connect(self._scan_library)
        self.bitrate_input.editingFinished.connect(self._update_bitrate)
        browse_output_btn.clicked.connect(self._choose_output_dir)
        self.output_dir_edit.editingFinished.connect(self._output_dir_edited)

        self.tabs.addTab(widget, "Bibliothèque")

    def _add_library_folder(self) -> None:
        folder = QtWidgets.QFileDialog.getExistingDirectory(self, "Choisir un dossier")
        if folder:
            path = str(Path(folder))
            if path not in self.app_config["library_roots"]:
                self.app_config["library_roots"].append(path)
                self._refresh_config_view()
                config_module.save_config(self.app_config)

    def _remove_selected_library_folder(self) -> None:
        for item in self.library_list.selectedItems():
            value = item.text()
            if value in self.app_config["library_roots"]:
                self.app_config["library_roots"].remove(value)
        self._refresh_config_view()
        config_module.save_config(self.app_config)

    def _scan_library(self) -> None:
        roots = [Path(p) for p in self.app_config["library_roots"]]
        self.library_tracks = scan_library(roots)
        self.scan_status.setText(f"{len(self.library_tracks)} pistes indexées")
        logger.info("Library scanned: %d tracks", len(self.library_tracks))
        self._refresh_playlist_sources()

    def _update_bitrate(self) -> None:
        value = self.bitrate_input.text().strip()
        if not value:
            return
        self.app_config["bitrate"] = value
        config_module.save_config(self.app_config)
        logger.info("Bitrate MP3 défini à %s", value)

    def _choose_output_dir(self) -> None:
        directory = QtWidgets.QFileDialog.getExistingDirectory(self, "Choisir le dossier de sortie MP3")
        if directory:
            self.output_dir_edit.setText(directory)
            self._output_dir_edited()

    def _output_dir_edited(self) -> None:
        path_text = self.output_dir_edit.text().strip()
        if not path_text:
            return
        self.mp3_output_dir = Path(path_text)
        self.app_config["mp3_output_dir"] = path_text
        self.mp3_output_dir.mkdir(parents=True, exist_ok=True)
        config_module.save_config(self.app_config)
        logger.info("Dossier MP3 défini à %s", path_text)

    # ---------- Playlist Tab ----------
    def _init_playlist_tab(self) -> None:
        widget = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(widget)

        btn_row = QtWidgets.QHBoxLayout()
        self.playlist_combo = QtWidgets.QComboBox()
        btn_import_csv = QtWidgets.QPushButton("Importer CSV")
        btn_import_m3u = QtWidgets.QPushButton("Importer M3U")
        btn_import_manual = QtWidgets.QPushButton("Liste manuelle")
        btn_row.addWidget(self.playlist_combo)
        btn_row.addWidget(btn_import_csv)
        btn_row.addWidget(btn_import_m3u)
        btn_row.addWidget(btn_import_manual)
        layout.addLayout(btn_row)

        self.resolved_list = QtWidgets.QListWidget()
        self.unresolved_list = QtWidgets.QListWidget()
        resolved_box = QtWidgets.QGroupBox("Pistes résolues")
        unresolved_box = QtWidgets.QGroupBox("Pistes non résolues")
        rb_layout = QtWidgets.QVBoxLayout(resolved_box)
        rb_layout.addWidget(self.resolved_list)
        ub_layout = QtWidgets.QVBoxLayout(unresolved_box)
        ub_layout.addWidget(self.unresolved_list)

        lists_layout = QtWidgets.QHBoxLayout()
        lists_layout.addWidget(resolved_box)
        lists_layout.addWidget(unresolved_box)
        layout.addLayout(lists_layout)

        btn_import_csv.clicked.connect(self._import_csv)
        btn_import_m3u.clicked.connect(self._import_m3u)
        btn_import_manual.clicked.connect(self._import_manual)
        self.playlist_combo.currentTextChanged.connect(self._select_playlist)

        self.tabs.addTab(widget, "Playlists")

    def _refresh_playlist_sources(self) -> None:
        # Trigger matching refresh if playlists already imported
        for name, result in list(self.playlists.items()):
            rematched = rematch_playlist(result, self.library_tracks)
            self.playlists[name] = rematched
        current = self.playlist_combo.currentText()
        if current:
            self._update_playlist_combo(current)
        else:
            self._select_playlist("")

    def _import_csv(self) -> None:
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Importer CSV", filter="CSV (*.csv)")
        if not path:
            return
        result = import_csv(Path(path), self.library_tracks)
        self.playlists[result.playlist.name] = result
        self._update_playlist_combo(result.playlist.name)

    def _import_m3u(self) -> None:
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Importer M3U", filter="M3U (*.m3u *.m3u8)")
        if not path:
            return
        result = import_m3u(Path(path), self.library_tracks)
        self.playlists[result.playlist.name] = result
        self._update_playlist_combo(result.playlist.name)

    def _import_manual(self) -> None:
        dialog = QtWidgets.QInputDialog(self)
        dialog.setWindowTitle("Liste manuelle")
        dialog.setLabelText("Entrer une liste (une ligne par piste, format Artist - Title):")
        dialog.setOption(QtWidgets.QInputDialog.InputDialogOption.UsePlainTextEditForTextInput, True)
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            text = dialog.textValue()
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            name, ok = QtWidgets.QInputDialog.getText(self, "Nom de la playlist", "Nom:")
            if not ok or not name:
                name = "playlist"
            result = import_manual_list(name, lines, self.library_tracks)
            self.playlists[result.playlist.name] = result
            self._update_playlist_combo(result.playlist.name)

    def _update_playlist_combo(self, new_selection: str) -> None:
        self.playlist_combo.blockSignals(True)
        self.playlist_combo.clear()
        for name in self.playlists.keys():
            self.playlist_combo.addItem(name)
        index = self.playlist_combo.findText(new_selection)
        if index >= 0:
            self.playlist_combo.setCurrentIndex(index)
        self.playlist_combo.blockSignals(False)
        self._select_playlist(new_selection)

    def _select_playlist(self, name: str) -> None:
        if not name or name not in self.playlists:
            self.current_playlist = None
            self.resolved_list.clear()
            self.unresolved_list.clear()
            return
        result = self.playlists[name]
        self.current_playlist = result.playlist
        self.resolved_list.clear()
        for track in result.playlist.tracks:
            self.resolved_list.addItem(f"{track.artist} - {track.title} ({track.source_path})")
        self.unresolved_list.clear()
        for entry in result.unresolved:
            self.unresolved_list.addItem(
                f"{entry.get('artist', '')} - {entry.get('title', '')} [{entry.get('album','')}]"
            )

    # ---------- Sync Tab ----------
    def _init_sync_tab(self) -> None:
        widget = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(widget)

        detect_btn = QtWidgets.QPushButton("Détecter la montre COROS")
        manual_detect_btn = QtWidgets.QPushButton("Choisir un dossier Music...")
        self.detect_label = QtWidgets.QLabel("Non détectée")
        detect_row = QtWidgets.QHBoxLayout()
        detect_row.addWidget(detect_btn)
        detect_row.addWidget(manual_detect_btn)
        detect_row.addWidget(self.detect_label)
        layout.addLayout(detect_row)

        self.sync_playlist_combo = QtWidgets.QComboBox()
        layout.addWidget(QtWidgets.QLabel("Playlist à synchroniser"))
        layout.addWidget(self.sync_playlist_combo)

        mode_row = QtWidgets.QHBoxLayout()
        mode_row.addWidget(QtWidgets.QLabel("Mode de sync"))
        self.mode_combo = QtWidgets.QComboBox()
        self.mode_combo.addItems(["incremental", "full"])
        mode_row.addWidget(self.mode_combo)
        layout.addLayout(mode_row)

        sync_btn = QtWidgets.QPushButton("Synchroniser")
        layout.addWidget(sync_btn)

        detect_btn.clicked.connect(self._detect_coros)
        manual_detect_btn.clicked.connect(self._manual_select_music_dir)
        sync_btn.clicked.connect(self._sync_to_coros)
        self.sync_playlist_combo.currentTextChanged.connect(self._sync_playlist_changed)

        self.tabs.addTab(widget, "COROS Sync")

    def _sync_playlist_changed(self, name: str) -> None:
        if name and name in self.playlists:
            self.current_playlist = self.playlists[name].playlist

    def _detect_coros(self) -> None:
        candidates = list_coros_music_directories()
        if not candidates:
            path = find_coros_music_directory()
            if not path:
                self.detect_label.setText("Montre non détectée")
                return
            candidates = [path]
        choice = candidates[0]
        if len(candidates) > 1:
            items = [str(c) for c in candidates]
            selected, ok = QtWidgets.QInputDialog.getItem(
                self, "Plusieurs volumes détectés", "Choisir le dossier Music:", items, 0, False
            )
            if ok and selected:
                choice = Path(selected)
        self._set_detected_music_dir(choice)

    def _manual_select_music_dir(self) -> None:
        directory = QtWidgets.QFileDialog.getExistingDirectory(self, "Choisir le dossier Music sur la COROS")
        if not directory:
            return
        path = Path(directory)
        if path.name.lower() != "music" and (path / "Music").is_dir():
            path = path / "Music"
        if path.name.lower() != "music":
            QtWidgets.QMessageBox.warning(self, "Dossier invalide", "Sélectionnez le dossier 'Music' de la montre.")
            return
        self._set_detected_music_dir(path)

    def _set_detected_music_dir(self, path: Path) -> None:
        self.detect_label.setText(str(path))
        self.app_config["last_coros_mount"] = str(path.parent)
        config_module.save_config(self.app_config)

    def _restore_last_mount(self) -> None:
        last_mount = self.app_config.get("last_coros_mount")
        if not last_mount:
            return
        candidate = Path(last_mount) / "Music"
        if candidate.is_dir():
            self.detect_label.setText(str(candidate))
        else:
            self.detect_label.setText("Non détectée")

    def _sync_to_coros(self) -> None:
        if not self.current_playlist:
            QtWidgets.QMessageBox.warning(self, "Aucune playlist", "Importez ou sélectionnez une playlist.")
            return
        dest_text = self.detect_label.text()
        destination = Path(dest_text)
        if not dest_text or not destination.exists():
            QtWidgets.QMessageBox.warning(self, "Montre non détectée", "Cliquez sur 'Détecter la montre'.")
            return
        playlist = self.current_playlist
        self._ensure_mp3_converted(playlist)
        copied = sync_playlist(playlist, destination, mode=self.mode_combo.currentText())
        QtWidgets.QMessageBox.information(
            self, "Synchronisation terminée", f"{len(copied)} fichier(s) copiés vers la COROS."
        )

    def _ensure_mp3_converted(self, playlist: Playlist) -> None:
        bitrate = self.app_config.get("bitrate", "192k")
        self.mp3_output_dir.mkdir(parents=True, exist_ok=True)
        for track in playlist.tracks:
            target = self.mp3_output_dir / (track.source_path.stem + ".mp3")
            if target.exists():
                track.mp3_path = target
                continue
            try:
                convert_to_mp3(track.source_path, target, bitrate=bitrate)
                track.mp3_path = target
            except Exception as exc:  # pragma: no cover - UI path
                logger.error("Conversion failed for %s: %s", track.source_path, exc)

    # ---------- Helpers ----------
    def _refresh_config_view(self) -> None:
        self.library_list.clear()
        for path in self.app_config["library_roots"]:
            self.library_list.addItem(path)
        if hasattr(self, "bitrate_input"):
            self.bitrate_input.setText(self.app_config.get("bitrate", "192k"))
        if hasattr(self, "output_dir_edit"):
            self.output_dir_edit.setText(str(self.mp3_output_dir))
        # Sync playlist combos
        self.sync_playlist_combo.blockSignals(True)
        self.sync_playlist_combo.clear()
        for name in self.playlists.keys():
            self.sync_playlist_combo.addItem(name)
        self.sync_playlist_combo.blockSignals(False)

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:  # type: ignore[override]
        config_module.save_config(self.app_config)
        super().closeEvent(event)


def run_gui(app_config: dict) -> None:
    app = QtWidgets.QApplication(sys.argv)
    window = MainWindow(app_config)
    window.show()
    sys.exit(app.exec())
