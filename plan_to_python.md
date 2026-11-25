# Plan: Convert PhotoAlbumOrganizer to Python for Windows and Android x86-class systems

## Problem

Create a new Python repository that preserves the current C# application's 
behavior while making it runnable on Windows and Android-based PC operating
systems. The current product is a .NET 8/WPF desktop application whose source of
truth is a selected photo folder. It indexes JPG/JPEG/PNG filenames, parses
metadata embedded in names, filters and pages the gallery, displays previews and
a lightbox, renames files individually or in batches, and deletes files through
the Windows Recycle Bin. The .net version of it is in (C:\tmp\github\PhotoAlbumOrganizer).

The conversion is not a syntax port. Android Storage Access Framework (SAF)
exposes document-tree URIs rather than ordinary filesystems, provides no
general-purpose Recycle Bin, and does not provide the same watcher semantics as
Windows/Google Drive. The Python version must therefore isolate domain behavior
from platform storage behavior.

## Recommended approach

Use a native Python UI packaged for each target, with **Kivy as the leading
candidate** because it supports desktop and Android builds. Treat framework
selection as a gated prototype rather than an irreversible choice: the domain
layer, tests, and storage contracts must not depend on Kivy.

The initial Python release will target **full current feature parity**:

- gallery, 100-photo paging, selection, and lightbox;
- date, location, people, keyword/free-text, and completeness filters;
- individual and batch metadata editing with filename preview;
- collision-protected rename, retry, and sequential preservation;
- user identification and user/date filename suffix;
- last-folder persistence;
- individual and batch deletion;
- external-change detection where the platform supports it;
- the existing JPG, JPEG, and PNG scope.

Keep the current C# repository as an executable behavioral oracle during
migration. Freeze an exported set of parser, search, rename-plan, and UI
workflow cases before implementation. The new repository should not copy
generated binaries, WPF/XAML code, or C# view-model implementation details.

## Target architecture for the new repository

```text
photo_album_organizer/
  domain/
    metadata.py
    filename_codec.py
    sanitizer.py
    search.py
    rename_plan.py
  application/
    album_service.py
    editor_service.py
    user_profile_service.py
    settings_service.py
  storage/
    contracts.py
    windows_filesystem.py
    android_documents.py
    memory.py
  media/
    thumbnails.py
  ui/
    app.py
    screens/
    viewmodels/
  platform/
    windows.py
    android.py
tests/
  characterization/
  unit/
  integration/
  golden_filenames.json
packaging/
  windows/
  android/
```

### Architectural boundaries

1. **Domain layer**
   - Pure Python, no GUI, filesystem, Android, or Kivy imports.
   - Owns parsing, sanitization, completeness rules, filters, date validation,
     next-sequential generation, rename plan validation, and batch merge rules.
   - Uses explicit data objects rather than mutable UI state.

2. **Application layer**
   - Coordinates indexing, filtering, editing, deletion, settings, profiles, and
     notifications.
   - Talks to a platform-neutral `AlbumStorage` interface.
   - Produces plans before mutating files; it never assumes `Path` or `os.rename`.

3. **Storage adapters**
   - Windows adapter uses normal paths, file streams, atomic/collision-safe
     rename where possible, watcher support, and a Recycle Bin integration.
   - Android adapter uses persisted SAF tree grants and document URIs through the
     Android bridge. It must support enumeration, bytes/stream access, creation,
     rename/display-name change, and delete.
   - A memory adapter and fake document provider support deterministic tests.

4. **Media layer**
   - Decode thumbnails from bytes or provider streams using a bounded LRU and
     worker pool.
   - Account for EXIF orientation and corrupt/temporarily unavailable images.
   - Release source streams immediately so rename/delete can proceed.

5. **UI layer**
   - Implements screens and observable state but does not contain filename
     business rules or direct file operations.
   - Moves storage/image work off the UI thread and reports explicit errors.
   - Exposes platform capabilities rather than pretending every platform has
     identical behavior.

## Current behavior to characterize

The following are invariants found in the current source and tests:

- supported extensions: `.jpg`, `.jpeg`, `.png`, case-insensitively;
- top-level folder only; no recursive indexing;
- canonical fields:
  `date_location_people_keywords_sequential[_identifiedBy_date].ext`;
- independent `AAAA`, `MM`, and `DD` placeholders;
- day token `00` is currently accepted, while fully numeric dates must be real;
- missing location/people/keywords map to `SEM-LOCAL`, `SEM-PESSOAS`, and
  `SEM-TAGS`;
- sanitization removes diacritics, uppercases, converts spaces/underscores and
  invalid characters to hyphens, collapses hyphens, and deduplicates tags;
- sequential is preserved on edits and generated only when an individual
  non-compliant file has no valid sequential;
- batch rename must retain existing real people/keywords and requires every item
  to have a sequential;
- duplicate planned destinations and existing destinations reject the plan;
- date descending is the primary current gallery order;
- filters combine with intersection semantics;
- "without information", "incomplete", and "complete" have exact placeholder
  semantics and must not be approximated from UI labels;
- mutations stop the watcher and restart it afterward;
- failed batch items are reported after successful items complete;
- thumbnails are bounded, cancellation-aware, and must not retain file locks.

## Major pitfalls and required mitigations

### 1. Android SAF is not a POSIX/Windows filesystem

**Pitfall:** `Path.rglob`, `os.rename`, direct file existence checks, random
access, and watcher libraries will not work reliably with content URIs. Some
Android PC images expose broad paths, but that behavior is not portable and may
break on updates.

**Mitigation:** Use opaque `DocumentId`/URI-like IDs in every domain and
application contract. Ask for and persist a SAF tree grant. Require adapter
capability methods for rename, delete, watch, and recycle/soft delete. Add an
emulator/device matrix and never test Android support only against normal Python
filesystem calls.

### 2. Windows and Android deletion semantics differ

**Pitfall:** The current product sends files to the Windows Recycle Bin and
confirms before individual/batch deletion. SAF deletion is normally permanent.

**Mitigation:** Preserve Recycle Bin on Windows through a native integration.
On Android, either explicitly report permanent deletion or implement an
app-owned staging/trash folder with restore support. The UI must label the
behavior by platform and the plan must require confirmation tests. Do not
silently claim "Recycle Bin" on Android.

### 3. Google Drive watcher semantics do not transfer

**Pitfall:** The C# watcher reacts to local Windows filesystem events, but
Android providers generally do not offer equivalent events. Cloud placeholders,
latency, transient files, and transient unavailability can expose incomplete
photos.

**Mitigation:** Treat watching as a capability. Use provider observation when
available, otherwise explicit refresh plus bounded polling. Debounce/deduplicate
provider change events and suppress changes caused by the app. Re-scan only after
batch rename/delete completes, and define whether a snapshot is stale.

### 4. C# filename behavior cannot be duplicated by informal Python regexes

**Pitfall:** Unicode normalization/case conversion, date parsing, optional
identification fields, placeholders, non-compliant legacy names, and Windows
case-insensitive collisions are easy to change subtly. Hyphens also delimit
flattened person/keyword values, so original input boundaries cannot always be
reconstructed.

**Mitigation:** Build a corpus from the existing tests and representative real
filenames (without copying private photos), then implement golden
characterization tests in the new repo. Freeze exact C# outcomes for parse,
build, invalid tokens, duplicate tags, diacritics, and collision normalization.
Define an explicit filename-contract version and do not "clean up" compatibility
quirks during the first port.

### 5. Batch mutation needs a plan and clear failure policy

**Pitfall:** The current application can rename earlier batch items and then fail
on later ones. A Python rewrite that assumes all-or-nothing behavior could
diverge, while a naïve per-file rename can leave collisions or incomplete
metadata.

**Mitigation:** First produce an in-memory rename plan: source identity, old
display name, new name, sequential, and resulting destination. Validate all
duplicates/collisions before mutation. Record per-item outcomes, support
retry/resume, and explicitly choose/report partial success. Stop/restart
observations as one operation.

### 6. UI thread and image work must remain separated

**Pitfall:** PIL decoding, SAF streams, full-folder scans, and cloud-backed files
can freeze a Python UI. Mutable collections updated from worker callbacks can
race.

**Mitigation:** Use application services returning immutable snapshots/results
through a UI-thread dispatcher. Limit concurrent decoders, cancel stale
requests, load pages rather than the entire image set, cap the thumbnail cache,
and test with a large synthetic album plus slow I/O.

### 7. Android and Python packaging is not "install Python, run the script"

**Pitfall:** Binary wheels for Pillow and UI/toolkit dependencies must match the
Android ABI and Python version. Android build tooling, permissions, app signing,
native bridges, and x86/x86_64 support need separate validation. Some systems
advertised as Android x86 are not fully equivalent.

**Mitigation:** Package the app rather than depend on a user-installed Python
runtime. Build a minimal Windows and Android prototype early and test both
arm64 and x86_64; include x86 when the chosen Android PC target requires 32-bit.
Record the minimum Android SDK/API and exact ABI matrix. Keep Pillow/UI versions
pinned and verify licenses.

### 8. SAF permissions and settings are platform state

**Pitfall:** Reusing `%LocalAppData%` settings is impossible on Android, and a
stored string path does not preserve a SAF permission grant.

**Mitigation:** Store a logical last-album reference per platform with a
schema/version. On Android persist the granted document-tree URI and reacquire
the grant through the system picker if it was revoked. Define migration behavior
for missing/moved folders and malformed settings; never silently reset them.

### 9. Profiles, images, and configuration may require privacy handling

**Pitfall:** The current app embeds base64 profile images in a resource. A port
may accidentally broaden storage or expose login/profile data across platforms.

**Mitigation:** Store only the minimum profile metadata, package default images
as normal assets, keep edits outside the photo directory, and preserve the
current `IDENTIFIQUE-SE` gate unless product requirements change.

### 10. Current tests are a useful baseline, not proof of platform parity

**Pitfall:** Existing tests cover parser/sanitizer/index/rename but not
view-model workflows, real Drive contention, SAF, watcher races, thumbnail
locks, or current UI packaging.

**Mitigation:** Preserve the existing unit cases first, then add contract tests
for application workflows and platform adapters. Add Windows filesystem
integration tests and Android instrumented/device tests. Do not treat mocked
rename tests as proof that a document provider supports the operation.

## Migration plan and todos

### 1. Establishing a portable contract

- Create the new repository with Python project metadata, formatting, linting,
  typing, test configuration, and pinned supported Python versions.
- Export a versioned golden corpus from the current C# behavior for parser,
  filename construction, sanitization, search/completeness, sequential
  allocation, and batch merge.
- Run focused C# tests to record the current baseline and any discrepancies
  between README/progress documents and executed behavior.
- Define the first-release feature matrix and platform capability differences.

**Exit criteria:** Golden fixtures are portable and pass in both a small C#
oracle harness (or documented current outputs) and the initial Python domain
tests.

### 2. Prototyping native UI and Android storage

- Build a throwaway Kivy prototype, not the full product.
- On Windows: choose a folder and render one thumbnail.
- On Android: request/persist a SAF tree grant, enumerate JPG files, open a
  document as bytes, update its display name, and delete a disposable copy.
- Validate x86_64/x86/arm64 packaging needs, Pillow decoding, background
  callbacks, and Android lifecycle suspend/resume.
- Evaluate one fallback UI toolkit only if the prototype cannot meet SAF, file
  operations, accessibility, packaging, or maintenance requirements.

**Exit criteria:** The same UI source starts on Windows and the selected Android
x86-class target; SAF access and rename/delete are demonstrated on disposable
data.

### 3. Porting the domain model

- Implement immutable `PhotoMetadata`, rename result, search criteria, and
  completeness rules.
- Port sanitizer and filename codec before any UI work.
- Implement index/search and distinct autocomplete values.
- Implement rename-plan validation and next-sequential allocation.
- Keep errors typed and distinguish validation, conflict, cancellation,
  permission, transient I/O, and unsupported-operation cases.

**Exit criteria:** All characterization cases pass with no Kivy or platform
imports in domain modules.

### 4. Implementing storage and application services

- Define document identity, listing, stream, rename, delete/trash, and change
  observation contracts.
- Implement Windows filesystem and change-observer adapters, with Recycle Bin
  support behind a capability abstraction.
- Implement Android SAF adapter and bridge code; no Android UI assumptions may
  leak into application logic.
- Implement settings, user profiles, gallery pagination, individual edit,
  batch edit, delete, and lightbox orchestration.
- Add retry with cancellation and explicit no-overwrite semantics.

**Exit criteria:** Windows and fake-storage integration suites cover full current
workflows; Android adapter contract tests run on device/emulator.

### 5. Building media and UI parity

- Implement bounded LRU thumbnail loading with cancellation and EXIF orientation.
- Build folder selection, filters, 100-item paging, non-compliance indicators,
  editor/preview, batch selection, modal feedback, processing state, user
  selector, and lightbox.
- Keep UI-only performance concerns in presentation code.
- Show "refresh" where Android cannot watch reliably and label deletion as
  permanent or staged based on capability.
- Include keyboard/mouse behavior on Windows and touch equivalents on Android.

**Exit criteria:** A scenario checklist matches the current app on Windows and
has documented touch/capability adaptations on Android.

### 6. Validating migration risks

- Test 10k synthetic entries for scan, filter, pagination, memory, and
  responsiveness.
- Test invalid/corrupt images, revoked SAF grants, files disappearing during
  rename, duplicate destinations, transient provider failures, and partial
  batch results.
- Test Unicode filenames, case-only names, maximum display names, and
  case-sensitive/case-insensitive collision behavior.
- Run Windows plus Android x86-class device/emulator smoke tests.
- Add packaging tests for clean machines/devices and app startup without a
  separately installed Python runtime.

**Exit criteria:** Automated tests and a human acceptance matrix are green for
all full-parity workflows on supported platform/ABI combinations.

### 7. Cutting over the product safely

- Publish a migration guide explaining the selected folder, settings, profile,
  filename compatibility, and Android deletion differences.
- Run the Python app read-only against copies of representative albums before
  enabling mutation.
- Pilot rename/delete on a disposable synchronized folder.
- Keep the C# repository available until the acceptance matrix is complete and
  rollback instructions are documented.
- Release signed/versioned Windows and Android packages from separate
  reproducible build workflows.

**Exit criteria:** The new repository can be installed and operated on the
supported targets without source-level Python setup, and the C# app is no longer
needed for normal use.

## Out of scope for the first migration

- changing the filename schema;
- adding EXIF-derived dates or a wizard for non-compliant images;
- recursive folders;
- additional image formats/video files;
- autocomplete/tag-chip redesigns;
- synchronizing or uploading directly through a cloud API;
- guaranteeing the same UI between Android and Windows;
- treating Android terminal-installed Python as the packaging strategy.

These can be follow-up work after parity is verified. If a planned feature
requires changing the schema, treat it as a separate versioned migration rather
than combining it with the language/platform conversion.

## Decisions still to validate, not assume

- Which Kivy packaging pipeline best supports the required Android PC OS and
  ABI matrix.
- Whether Android deletion uses explicit permanent deletion or app-managed
  trash/restore.
- Whether SAF rename/display-name updates are supported for every target document
  provider; fallback behavior must be defined by provider capability.
- The minimum Android API and supported Android x86 distributions.
- Whether the first Android UI is touch-optimized or simply desktop-like.

These are prototype and acceptance-test questions, not reasons to postpone
porting the pure domain layer.

