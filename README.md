# COROS Music Sync

Application de bureau (Python + PySide6) pour indexer votre bibliothèque audio locale, construire des playlists logiques, convertir en MP3 compatibles COROS (ffmpeg) et synchroniser vers la montre COROS (vue comme disque USB).

## Fonctionnalités
- Définir un ou plusieurs dossiers racine de bibliothèque et les scanner récursivement (extensions: mp3, flac, wav, m4a, aac, ogg).
- Lecture basique des métadonnées (mutagen si installé).
- Import de playlists depuis CSV, M3U ou saisie manuelle, avec rapprochement souple titre/artiste/album.
- Conversion en MP3 (libmp3lame, bitrate configurable, défaut 192k) via ffmpeg.
- Détection de la montre (disque contenant un dossier `Music`), sync incrémentale ou complète, nommage ordonné des fichiers.
- Choix manuel du dossier `Music` si plusieurs volumes sont détectés ou si la détection auto échoue.
- Dossier de sortie MP3 configurable, pour séparer les fichiers convertis avant la copie.
- GUI PySide6 en trois onglets: Bibliothèque, Playlists, COROS Sync + panneau de logs.

## Installation
1. Pré-requis: Python 3.11+, ffmpeg disponible dans le `PATH` (ou placé à côté de l'exécutable PyInstaller).
2. Installer les dépendances:
   ```bash
   pip install -r requirements.txt
   ```

## Configuration
Le fichier `config.json` à la racine contient:
```json
{
  "library_roots": [],
  "bitrate": "192k",
  "mp3_output_dir": "output_mp3",
  "last_coros_mount": null,
  "profiles": []
}
```
Il est chargé/écrit automatiquement. Ajoutez vos dossiers de musique via la GUI ou en éditant `library_roots`. Vous pouvez aussi ajuster le bitrate MP3 et le dossier de sortie (`mp3_output_dir`), utilisé pour stocker les conversions avant copie vers la COROS.

## Utilisation
```bash
python main.py
```
- **Bibliothèque**: ajouter des dossiers, lancer le scan, voir le nombre de pistes indexées. Ajuster le bitrate MP3 et le dossier de sortie si besoin.
- **Playlists**: importer un CSV (colonnes Track Name / Artist Name / Album Name), un M3U, ou coller une liste manuelle. Les pistes résolues/non résolues sont listées.
- **COROS Sync**: détecter la montre ou choisir manuellement le dossier `Music`, choisir la playlist, mode incrémental ou full, lancer la synchronisation. Les MP3 convertis sont placés dans le dossier configuré (par défaut `output_mp3/`) avant copie.

## Packaging (optionnel)
- Un spec PyInstaller peut être ajouté ultérieurement (ex: `pyinstaller --noconsole --onefile main.py --name coros-music-sync`), en incluant ffmpeg à côté de l'exe si besoin.

## Notes légales / limites
- Aucun téléchargement depuis des plateformes en ligne: seulement des fichiers locaux déjà présents.
- ffmpeg est appelé en sous-processus; aucune bibliothèque de stream ripping n’est intégrée.
