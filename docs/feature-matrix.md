# First-release feature matrix

| Capability | Windows | Android SAF |
| --- | --- | --- |
| Gallery, filters, paging | Supported | Supported |
| JPG/JPEG/PNG, top-level only | Supported | Supported |
| Individual and batch rename | Supported with retries | Provider-dependent; capability surfaced |
| Collision protection | Case-insensitive | Provider name rules are not assumed; exact provider checks apply |
| Delete | Windows Recycle Bin | Permanent provider deletion, explicitly confirmed |
| Change observation | Bounded polling of local folder state | Poll/manual refresh depending on provider |
| Thumbnailing | Pillow in worker threads | Pillow in worker threads |
| Folder persistence | Local path in schema-versioned settings | Persisted tree grant URI; grant errors require picker |

Unsupported provider rename/delete operations must be reported explicitly. The
application never emulates SAF URIs as paths.
