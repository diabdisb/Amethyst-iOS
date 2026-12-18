# Air: migration verifier and Darwin audit

**Reviewed:** materialized `air-review/air-src/Natives/VersionDataMigration.m/.h` (baseline implementation SHA-256 `ed6d9cf84c0c97032af10afafc43bf2c375f9f08cbaa330c097c723935a6ba31`), its game-folder alias helper and fixture, `DownloadHistoryStore.m`, recipe `tooling/review/native/verify.py`, the source-review test script's Darwin branch, and the corresponding CI step. No app, profile, or existing player-data directory was modified.

## Finding and patch

The cleanup verifier accepted or rejected enumerated children by string-prefix comparison between independent absolute URL spellings. A normal alias can spell the same directory two ways. Apple documents normalization of system aliases such as `/private` and that the URL enumerator should not be given a symbolic link as its root. A spelling difference would make the old check fail closed, retaining the already copied source and reporting a verification error. I verified the source dependency and the ordinary alias condition in a temporary Linux fixture, but could not establish whether Xcode's Darwin Foundation actually returns a respelled child URL for this case on the target runner. This is **not** a confirmed CI blocker.

The isolated patch walks relative names from `contentsOfDirectoryAtPath:` instead of cutting a prefix off the absolute enumerated URLs. It preserves Apple Foundation's error checking, the existing source/destination overlap check, type and content checks, empty child directory checks, and retention on hidden items. Neither copy/conflict handling nor the user's explicit cleanup setting changes. It does not broaden what the migration plans to move or attempt to change the general filesystem transaction design.

## Verification and CI

- Patch applies cleanly to the materialized tree; clean diff and reverse-apply checks passed.
- Linux: ordinary source and target aliases, byte mismatch, missing empty directories, and hidden-data relative-listing replay passed. Existing native C game-folder preservation/integration fixture passed. The Python replay is **not** a Foundation run.
- Darwin: the new fixture creates only ordinary directory aliases inside a disposable temporary directory, calls actual `ameVDMExecuteItem` via both aliases, verifies copies and explicit source cleanup, and confirms hidden data still prevents cleanup. Its source includes required declarations for the APIs it uses. It was **not run** on this Linux host.
- The existing Darwin branch already invokes `xcrun --sdk macosx clang -fobjc-arc -framework Foundation`; `test_migration_verifier.py` follows that path and is not Linux-only. Place its sibling `test-migration-aliases.m` next to it, append `migration-verifier.patch` after the native-data overlay, and invoke `python3 ../tooling/review/followups/test_migration_verifier.py .` from `air-src` to include the new gate.
- No definite independent non-graphics Clang failure was found by reading these test sources. The existing `native/test-migration-history.m` relies on transitive imports for `puts` and libdispatch declarations; adding `<stdio.h>`/`<dispatch/dispatch.h>` explicitly would remove that assumption. This does not substitute for running the Darwin fixtures and compiling the IPA.
- No native build, upload, or push was started by this lane.

Primary API references: [Apple: URL directory enumeration](https://developer.apple.com/documentation/foundation/nsfilemanager/enumeratoraturl%3Aincludingpropertiesforkeys%3Aoptions%3Aerrorhandler%3A) and [Apple: path standardization](https://developer.apple.com/documentation/foundation/nsstring/standardizingpath).

