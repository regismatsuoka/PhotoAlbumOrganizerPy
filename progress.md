# Development Progress

> Atualizado somente ao final de cada build/sessão concluída.

## 2026-11-25 - Session 1

### Completed

- Imported the migration plan and characterized the current C# parser, sanitizer,
  index/search, rename, deletion, watcher, profile, settings, thumbnail, paging,
  batch-preservation, and sequential behavior.
- Established the new Python project metadata and portable package boundaries.
- Began the domain implementation with characterization tests as the compatibility
  contract.

### Platform status

- Windows implementation and tests are in progress.
- Android SAF adapter is designed as a platform-neutral bridge; device and ABI
  validation remains pending.
- Packaging specifications will be added after functional services are verified.

### Domain and application implementation

- Ported immutable metadata, filename parsing/building, sanitizer, date/completeness
  rules, intersection filters, autocomplete values, sequential allocation, batch
  merge behavior, and collision-protected plans.
- Added a versioned golden filename corpus and characterization tests.
- Implemented in-memory and Windows storage plus a SAF bridge with opaque document
  IDs, retrying rename, partial batch outcomes, and explicit platform capabilities.
- Added gallery paging, filtering, editing, deletion, settings, user gate, and
  immutable service results.
- Added a bounded 300-item thumbnail LRU with four-worker EXIF-aware Pillow decoding.

### UI and packaging

- Added a Kivy gallery/editor/lightbox shell with 100-photo paging, filters,
  selection, individual/batch edit, individual/batch delete confirmation, profile
  login, and capability-labeled deletion.
- Added Windows polling refresh and manual-refresh behavior for SAF providers.
- Added persisted settings, Android tree URI selection, a `pyjnius` SAF bridge,
  PyInstaller specification, and Buildozer specification for arm64-v8a/x86_64.
- Added migration, feature-matrix, and human/device acceptance documents.

### Verification

- `48 passed` under pytest.
- Ruff reports no findings.
- Pylance/VS Code diagnostics report no problems.
- Python compile-all succeeds.
- Kivy 2.3.2 application assembly smoke check succeeds.
- `pip check` reports no broken requirements.

### 2026-11-25 - Startup fix

- Reproduced startup against `G:\Meu Drive\ALBUM_DA_FAMILIA\FOTOS`: 63,844 JPEGs
  existed, but the initial scan took 82.7 seconds.
- Changed Windows enumeration to use `os.scandir` and avoid per-file stat calls;
  optional size/modified metadata is no longer required for indexing.
- Verified the same 63,844-photo album now refreshes in 6.9 seconds (down from
  82.7 seconds) and still returns a 100-item page.
- Made [start.ps1](start.ps1) independent of the caller's working directory, validate
  the G: album path, reuse the virtual environment, and install only if dependencies
  are missing.
- Fixed Kivy INFO output on stderr being converted into a terminating PowerShell
  `NativeCommandError`; dependency probing no longer imports Kivy.
- Reproduced the remaining G: startup failure: the existing C# settings file used
  `LastFolderPath` rather than the Python schema. Explicit `PHOTO_ALBUM_FOLDER`
  now takes precedence, and legacy settings migrate automatically.
- Packaged the existing SAYTRON, XUXU, and PIPICO avatar assets. The current avatar
  appears above the `IDENTIFIQUE-SE` selector and changes with the selected user.
- Restored `Somente sem info` as the initial visual and domain filter, matching the
  original Windows behavior.
- Verified a real live window starts, migrates the C# settings, scans the configured
  G: album, and decodes thumbnail JPEG data without exceptions. The Kivy window was
  stopped after verification.
- Removed the ambiguous filename-only `Prévia` command. `Visualizar foto` and
  double-click now open a 2400×1800 EXIF-oriented image preview; navigation controls
  were added. Thumbnail cache entries are now size-specific so a gallery thumbnail
  cannot be reused as the large preview.
- Removed filename text beneath gallery thumbnails to preserve image area. A single
  click on the image now selects it and immediately populates all editable metadata;
  double-click selects and opens the large viewer.
- Changed the gallery to a single horizontal carousel row with 300px tiles and
  fixed checkbox space, eliminating the large empty areas between photos.
- Completeness dropdown choices now apply their filter immediately on selection.
- Fullscreen previous/next navigation now calls the normal photo-selection path, so
  gallery focus and editable metadata remain synchronized. Stale asynchronous image
  loads are ignored after rapid navigation.
- Added 10-photo carousel windows inside each 100-photo page, with `10 anteriores`
  and `Próximas 10` controls.
- Repaired Windows Recycle Bin deletion: the Win32 symbol spelling, COM apartment
  initialization, and silent non-duplicated confirmation flags are now correct.
  A real temporary-file integration test confirms the file is moved out of its
  source folder.

### Still requiring real platform validation

- Windows Recycle Bin and packaged executable validation on a clean Windows host.
- SAF tree grant, rename/delete/provider behavior, suspend/resume, signing, and APK
  launch on real Android x86-class hardware or an emulator.
- x86 32-bit ABI should be added only if the selected Android PC target requires it.
