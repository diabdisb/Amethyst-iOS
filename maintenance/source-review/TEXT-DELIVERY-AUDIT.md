# Air software-keyboard commit audit

**Baseline:** `diabdisb/Amethyst-iOS` `air-v10-audit` commit `45d85514e64f429ae1d2d9954133999fe6c61199` and pinned app source `76baae8bb3bd2bef1cd8a92428bfadd0ecfd0fca`. All 27 recipe patch files were checked; none modifies `TrackedTextField.m/.h`. The staged `TrackedTextField.m` hashes to the pinned source blob `d4ec944f4a8135fd5b2cede4135d7674a8ff9098`. This is a separate slice from the earlier gamepad, mouse, TouchController transport, scene, layout and keyboard-toggle changes.

## Source and verified behavior

- Reviewed `Natives/TrackedTextField.{h,m}` in full: public insert, native/private filtered and replacement callbacks, paste, delete, floating cursor and marked-text delivery. Reviewed the game-facing `sendChar`/GLFW/SDL delivery boundary in `Natives/input_bridge_v3.m`, but did not change it. Located the software field's registration and deliberate show/hide hooks in the v10 recipe and upstream surface; no App/UIKit-wide keyboard or external-input audit is implied. Public selector semantics are documented by [Apple: UIKeyInput insertText](https://developer.apple.com/documentation/uikit/uikeyinput/inserttext%28_%3A%29) and [Apple: Paste](https://developer.apple.com/documentation/uikit/uiresponderstandardeditactions/paste%28_%3A%29); neither documents private selector ordering.
- The old gate compares the most recently delivered string with an 80 ms timestamp; **two distinct public inserts of the same character inside that window suppress the second**. Because public delivery happened *before* calling super and private methods did not consult that gate, **a single public→private nested insertion can send twice**. Paste read/injected the clipboard unconditionally after super, adding another copy when super was already handled by a tracked synchronous callback.
- The candidate scopes duplication handling to one synchronous UIKit call chain, not text equality. Any tracked private edit can claim its replacement/backspace path, nested implementation callbacks cannot publish again, and separate private siblings can each publish one edit. The public insert fallback publishes only when the scoped call chain did not; paste reads the general pasteboard only for an explicit paste that took no tracked private route. Existing character encodings, native SDL/GLFW bridges and marked-text/backspace logic are unchanged.

Apply the patch after materializing the v10 source overlay and run:
```sh
git apply --check /path/to/text-delivery.patch
git apply /path/to/text-delivery.patch
python3 /path/to/test_text_delivery.py .
```
The replay compiles the new C helper and selected actual Objective-C method bodies with app-local messages/return-and-finally semantics adapted to C test doubles. **17 tests passed:** fast repeated letters, standard non-nested fallback, nested private delivery, replacement backspaces and text, explicit clipboard fallback, no extra clipboard read after the tracked private path, multiple legitimate pieces, private-to-public and private-to-private nesting, preserved method return values and state cleanup. `git diff --check` and reverse-apply check passed. It did not build UIKit or run iOS.

## Phone checks and what remains open

1. On the iPhone 17 Pro Max, open ordinary Minecraft chat in the same Fabric 26.3 profile, without TouchController. Enter `lloo` twice, quickly. Each intended letter should appear exactly once. Paste `air keyboard 123`, backspace it, then use an autocorrect/selection replacement and check for duplicated text or extra deletions.
2. Repeat in a legacy GLFW instance that already launches. Compare iOS system keyboard, hardware keyboard (a distinct upstream route), and one IME with marked text and candidates. Capture only harmless test phrases, not actual clipboard contents or private chat.
3. **Not established:** whether a private callback can arrive in a *separate asynchronous* UIKit transaction after public fallback; this patch only pairs calls within one synchronous operation. Multi-part actual OS paste, iOS 27 CJK composition, dictation, Unicode/grapheme replacement, and large SDL pastes remain on-device tests. The marked-text implementation and SDL UTF-16/ring buffer paths were inspected for boundaries but were not changed or validated here. No native build, device test or push was done.

