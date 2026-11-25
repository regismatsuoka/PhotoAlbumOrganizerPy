# Migration guide

The Python and C# applications share filename contract version 1. No filename
schema migration is required.

1. Make a complete backup or use a disposable synchronized-folder copy.
2. Run the Python application in read-only mode and compare gallery counts,
   non-compliant counts, filters, and filenames with the C# application.
3. Test one individual rename, then a small batch, before enabling routine use.
4. On Windows, deletion is recoverable through the Windows Recycle Bin.
5. On Android SAF, deletion is permanent for the selected provider. There is no
   general Android Recycle Bin, and the confirmation dialog labels this difference.
6. Android settings contain a persisted tree URI, not a filesystem path. If access
   is revoked, select the folder again and re-grant persisted access.
7. Keep the C# application available until the human acceptance matrix is green.

Rollback: stop the Python application, restore any files from the backup or Windows
Recycle Bin, and continue with the C# application. Permanently deleted SAF files
must be restored from the provider's own backup/history.
