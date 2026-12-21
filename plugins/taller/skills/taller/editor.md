# A text editor in the app

What the Daftar editors learned: TextKit 2 on the Mac (`mac`), `GtkTextView` on Linux (`linux`), and Neovim embedded in both.

## Rules for any editor

- **Never change the text to draw something.** Hide marks, draw chips, boxes, tables, pictures and dimming with attributes, tags, layout fragments, snapshot layers and overlay views. The cursor, undo, search and the saved file then see only the real text.
- **Restyle only what a key can change:** the edited lines, and past them only when the block structure changed (fences, math, comments, front matter) or the next line starts in another block state. Style the first screens of a large note or paste at once, and the rest between frames. Keep a test that compares incremental styling with a full restyle. Typing on a `---` line restyled the whole note: 290 ms a key became 3 ms, and opening went from 600 to 70 ms (`mac cd0623f`).
- **Do no whole-document work per key or per frame:** draw only the viewport's lines, count lines from a cached anchor, never copy the whole buffer on a key (`linux 4c35766`), and never remove a rendering attribute from the whole document; that made TextKit redraw every line, with 90 ms stalls (`mac 5eebf71`).
- **Make each command one replace between two undo-coalescing breaks,** so one action is one undo step and does not merge with typing.
- **Keep a pop-up list (completion, a slash menu) from taking the focus,** and feed it the navigation keys from the editor's own key handling before the text view's commands. Open it from typed text only, never from a paste.
- **Do not open an editor on a file that is not valid UTF-8, and never write it back:** read as nothing, it opens empty and the first key replaces the file (`mac 6b6d6e6`).
- **Set each line's direction from its own words, not from leading markup,** and test mixed right-to-left text with digits and dates: digits after an Arabic letter turn `2026-10-30` into `30-10-2026` (`droid`).

## TextKit 2 (macOS)

- **Put text in with `setAttributedString` and plain attributes, or replace only the smallest differing range; never `string =`,** which gives new text the old text's attributes. A change from disk replaced everything and garbled undo (`mac a80600c`).
- **Set attributes outside `didProcessEditing` between `beginEditing` and `endEditing`;** each attribute set alone is an edit of its own, and TextKit drops and rebuilds the layout after each.
- **A TextKit 2 paragraph is laid out whole at each key** (about 8 ms for 4,000 letters), so the paragraph's length sets the cost of a key.
- **Keep the first visible letter in place through an edit unless the person scrolled.** TextKit 2 lays the lines above the viewport out again from estimates and scrolled the view by itself, once by 416 pt (`mac 7ee1cb1`).
- **Dim text with a view placed just above TextKit's `_NSTextContentView`;** TextKit draws the text in that subview, over anything the text view draws.
- **Draw your own caret at the letters' height when lines are tall;** the view's caret is as high as the line and stood above the text (`mac ff8bd8a`).
- **Build many cursors yourself** (store, draw, and route keys through hooks in `doCommand`, `insertText`, `paste` and `mouseDown`), with all edits of one key in one `shouldChangeText(inRanges:)` undo group. `NSTextView` drops carets and types only into the first range. Tests set `groupsByEvent = false`.
- **Keep an atomic run (a chip) on one line** with a custom attribute that the layout delegate checks in `shouldBreakLineBefore`.

## GtkTextView (Linux)

- **Never hide text with `GtkTextTag`'s `invisible`;** it aborts GTK ("byte index off the end of the line") on a long document whose lines end in hidden text. Use a top-priority tag at nearly no size and nearly no colour (`linux 1e5660f`). A colour with alpha exactly 0 is drawn solid: give it a tiny alpha.
- **Never change tags while the view lays itself out;** move a width-driven refresh to an idle, or `gtk_text_view_validate_onscreen` aborts.
- **Style only the screens in view, plus one above and below, from a timeout,** starting from a saved per-block parser state. Every tagged range is laid out again: styling a 2 MB note at once cost 20 s of CPU on top of GTK's own 14 s (`linux 3c432a5`).
- **Draw decorations in a `GtkTextView` subclass's `snapshot_layer`, placed from tags on the text;** never insert them into the buffer.
- **Show a picture as an overlay child in room made by a `pixels-below-lines` tag,** placed at idle priority LOW after layout; hide and reuse spare overlays, since `TextView::remove` does not give a child back. Stop an animation's tick callback when the picture goes.
- **Hide GTK's caret with `caret-color: transparent`, not `cursor-visible = false`,** which makes the arrows scroll instead of moving the cursor.
- **Run the editor's key controller in the capture phase,** and read the cursor's offset again before a restyle after an edit with no mark; a stale offset went negative and aborted a debug build.
- **`GtkTextView` takes a paragraph's direction from its first strong letter, whatever a tag says;** design right-to-left support around that.

## Neovim inside the app

- **Follow the vscode-neovim model:** `nvim --embed -n` (no swap file; one left by a crash made the next Neovim prompt while keys waited, `mac 18d78d8`) owns the buffer and the file, and the app applies each `nvim_buf_lines_event` to the view as the smallest edit. The view refuses edits of its own.
- **Send text keys through the input system (`interpretKeyEvents`) so input methods work, and other keys as Vim notation.** Count a key as a repeat by `isARepeat`, or only within about 40 ms; 90 ms took a quick `gg` for a held key (`mac da6dfd6`).
- **Convert Neovim's UTF-8 byte columns to the view's offsets through a mirror that keeps each line's length,** heals itself by taking the whole buffer when the lengths disagree, and is fuzzed against a plain copy. Counting the whole buffer at each key made long notes lag (`mac 878af01`).
- **Accept events only from the document's own buffer number,** hand a file opened inside Neovim to the app, and detach a buffer before you attach it again: one still attached sends no lines (`mac 3afce31`).
- **After the file is deleted, stop Neovim without writing:** `autoread` marks the buffer changed and `:update` wrote the deleted note back (`mac 4e0ed75`).
- **Clamp sizes from a view that is off screen before `Int(_:)`:** its text container is as wide as `CGFloat` goes, and the conversion traps (`mac 4e0ed75`).
- **Run the scroll that follows Neovim at the end of the run loop's turn (`CFRunLoopPerformBlock`),** not on the main queue, which let AppKit draw a frame with the cursor moved and the view not.
- **Keep one Neovim per pane, reuse it for the next document (`:edit`), and end it after an idle time.** Batch the start-up calls and await only the essential one.
- **Measured on 2026-11-25:** a typed key reaches Neovim in 0.2 ms, Neovim answers in about 1 ms, and the main thread gets the edit at once. The Neovim path adds about 1.5 ms to a key; the cost a person feels is the editor's own styling, layout and drawing, the same as in plain mode. See `performance.md`.
