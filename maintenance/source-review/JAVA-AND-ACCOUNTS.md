# Air v9 source review: JVM entry, Java bootstrap, runtime and accounts

Base: recipe `e3eacbe16e9ea5d59c500fdceb0bc9cb20acded3`, pinned Air `76baae8bb3bd2bef1cd8a92428bfadd0ecfd0fca` with that recipe's v9 patches applied. `java-runtime-account.patch` is an upstream-source patch for the **end** of the apply pipeline, not the raw recipe.

## Confirmed defects and changes

| Priority | Observed in v9 | Patch |
| --- | --- | --- |
| High | Bulk account dedup removes copies before attempting the merged write. Individual save similarly deletes the duplicate first. A failed save can lose the best account data. Bulk dedup also uses the inverse selected-account condition: deduplicating another group can switch to that group, while removing the selected duplicate can leave its stale ID. | Write the survivor successfully, then remove other copies. Remap the preference only after the actual selected ID was successfully removed. |
| High | Missing Keychain entries report success, and a terminal refresh error with text leaves startup interaction disabled. Selecting an account assigns the singleton before refresh completes. Updating Keychain tokens first deletes the old item. | Report a real terminal failure, restore interaction and old active account on failed selection, and update the token item in place. |
| High | Quoted manual agent JAR names retain literal quotes; whitespace followed by a dash inside a quoted path splits the flag. Newline-separated JVM settings can merge into one option. | Quote-aware parsing in the real launcher entry, preserving Air's existing unquoted spaces, not logging option values, and rejecting malformed syntax before JLI. The existing relative-path check still verifies the actual agent file. |
| Medium | Runtime discovery accepts homes that contain release and libjvm but lack readable libjli and can choose one instead of another usable installation. | Check both of Air's JLI layouts before selecting. |
| Medium | Java decodes text in independent 512-byte chunks, corrupting split UTF-8 characters; string-path reads don't close file handles. | Stream through a single UTF-8 decoder; close streams owned by the path helper. |
| Medium | Existing Forge splash toggle replaces text in the filename instead of file contents, and edits the shared game home instead of the selected instance. The “default” graphics option removes only the first duplicate. | Apply splash change to the selected instance, preserve other file content; use last-wins option lookup and remove all matching key occurrences. |
| Medium | Quick Play drops IPv6 brackets and appends the port ambiguously; lexical comparison treats versions such as 1.9 as modern. | Distinguish bracketed/bare IPv6, validate port, and compare numeric release components. |

## Read inventory

- Java paths inspected in detail: `JavaApp/src/launcher/net/kdt/pojavlaunch/{Tools,PojavLauncher,PojavClassLoader,AirSignedJna,JMinecraftVersionList,JVersion}.java`, `utils/{MCOptionUtils,JSONUtils}.java`, `value/MinecraftAccount.java`, `tools/ForgeProcessorRunner.java` (entry, command isolation, outputs), `uikit/UIKit.java`, Java Sound provider/mixer/recorder wrapper, narrator stubs, and the two compatibility transformers. Skimmed package-relative data models and SVC codec surface; did not validate all platform shims or Android-derived collections.
- Native: JVM foreground/headless launch, resolved-runtime checks/selection/runtime management surface, Keychain path, Microsoft login/refresh/profile handling, account dedup/store/migration, local and third-party account entry points, account chooser and startup callbacks. Inspected bridge lifecycle at the Java audio interface; no bypass work.
- Build/recipes: v9 apply order, Java JAR assembly and the v9 native Java-agent preflight. Excludes renderer-specific Java, generated/prebuilt JAR internals, all third-party dependencies and Apple framework internals.

## Local validation / boundaries

- `bash tests/test_launcher_bootstrap.sh` used the actual edited Java utility entry paths with Gson and a Java-8-targeted compile under Java 25; only unused UIKit was stubbed. All test cases passed (Unicode boundary/file read, splash preserve/create, duplicate options, legacy/modern and invalid IPv6/ports, C quoted and malformed JVM flags with existing agent preflight).
- `python3 tests/check_account_save_order.py` passed source-order/integration contracts. It is not a native behavioral test. No Microsoft requests, credentials, Keychain operations, iPhone UI automation, full game start, or IPA build were exercised.
- Device follow-ups: verify a working + failed Microsoft refresh recovers normally; runtime fallback with an incomplete import; then profile options and actual Quick Play. Also audit microphone start/stop/reader lifetime and callback ownership before claiming voice-chat stability. Models/graphics and other teams' packs/download edits are separate.
