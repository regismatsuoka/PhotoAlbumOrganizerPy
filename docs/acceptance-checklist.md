# Acceptance checklist

## Automated

- [ ] Domain characterization corpus passes.
- [ ] 10,000 synthetic filenames scan, filter, and paginate without correctness loss.
- [ ] Collision, retry, partial batch, disappeared-file, corrupt-image, and Unicode cases pass.
- [ ] Windows filesystem rename/delete integration passes.
- [ ] Android contract tests pass.

## Windows human acceptance

- [ ] Last folder restores.
- [ ] 100-photo paging and gallery ordering match the C# application.
- [ ] Individual and batch previews match the applied names.
- [ ] Profile suffix and today's identification date are appended.
- [ ] Deletions appear in the Windows Recycle Bin.
- [ ] Google Drive contention retries and then reports failures explicitly.

## Android x86-class acceptance

- [ ] ACTION_OPEN_DOCUMENT_TREE grant is persisted and restored.
- [ ] JPG/JPEG/PNG enumeration and bytes access work.
- [ ] Rename support is verified on the target provider.
- [ ] Permanent deletion warning is shown and deletion is confirmed.
- [ ] Revoked permission directs the user to reselect the tree.
- [ ] Suspend/resume and manual refresh work.
- [ ] x86_64 package installs and launches; x86 is added if the product target requires 32-bit.

## Clean packaging

- [ ] Windows executable launches on a clean machine without Python installed.
- [ ] Android APK launches without a separately installed Python runtime.
- [ ] Packages are signed and built in isolated workflows.
