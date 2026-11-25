# Photo Album Organizer (Python)

Portable Python implementation of PhotoAlbumOrganizer. File metadata remains in photo
filenames; the domain layer is independent of filesystems and UI frameworks.

## Supported behavior

- JPG/JPEG/PNG files in one selected folder
- 100-photo gallery pages, filters, autocomplete values, and lightbox metadata
- Individual and batch filename editing with collision-protected rename plans
- Immutable sequential identifiers and identification user/date suffixes
- Recycle Bin deletion on Windows; explicitly permanent deletion on Android SAF
- External-change observation where supported and manual refresh elsewhere

## Install and run

Python 3.11 or newer is required for development:

```powershell
python -m pip install -e ".[ui,dev]"
photo-album-organizer
```

The Kivy application uses `PHOTO_ALBUM_FOLDER` as its initial folder. On Windows,
normal folder paths are supported. Android builds obtain a persisted SAF tree URI
through the platform bridge.

### PrimeOS / Termux

Install and start Termux:X11, grant Termux access to shared storage with
`termux-setup-storage`, and run the startup script:

```bash
bash ./start.sh "$HOME/storage/shared/Meu Drive/ALBUM_DA_FAMILIA/FOTOS"
```

The folder argument is optional and can also be supplied through
`PHOTO_ALBUM_FOLDER`. The script installs the required Termux packages, creates
the `.venv`, installs the UI dependencies, and starts the app on Termux:X11
display `:0`. Termux:X11 remains a separate Android app and must already be
available before the first launch.

If pip reports that Python's SSL module is unavailable, repair the Termux
installation before recreating the virtual environment:

```bash
pkg upgrade -y
pkg reinstall python openssl ca-certificates
rm -rf .venv
bash ./start.sh
```

If pip fails to build Kivy wheels on Termux, the script will first try binary-only
installation, then fall back to building from source (which may take 10+ minutes).
If both fail, ensure development headers are installed:

```bash
pkg install -y python-dev libffi-dev
rm -rf .venv
bash ./start.sh
```


## Architecture

`domain` contains pure filename, validation, search, and rename planning rules.
`application` coordinates `storage` contracts. `storage.windows_filesystem` and
`storage.android_documents` implement platform operations without leaking `Path` or
document URIs into the domain. `media` owns bounded thumbnail caching.

## Validation

```powershell
python -m pytest
ruff check .
```

See [progress.md](progress.md), [docs/feature-matrix.md](docs/feature-matrix.md), and
[docs/migration.md](docs/migration.md).
