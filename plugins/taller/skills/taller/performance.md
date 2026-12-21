# Performance, and how to measure it honestly

What the Daftar apps learned about speed, and the method of the 2026-11-25 Neovim-mode test on the Mac, which corrected three wrong first readings. Commits are named by repository: `mac`, `linux`, `droid`.

## Budgets

- **A frame is 8.3 ms at 120 Hz.** Main-thread work per key above that costs a frame the person sees. Daftar's editor measured about 16 ms a typed key in a long task note, in both modes: two frames per key.
- **Keep a seeded synthetic benchmark at real scale** (20,000 notes, 53,000 tasks, 70,000-letter notes, right-to-left text, pictures) with a budget per path a person waits on, and treat a miss as a bug. The benchmark also found a leak: 1.3 GB to 2.6 GB in 12 s, from an `UnsafeMutableBufferPointer` deallocated without `deinitialize` (`mac f083f32`).
- **Never walk the whole dataset in a constructor or when a screen opens;** measure an expensive number only where it shows (`droid a4c4c52`).
- **Give each callback with a system deadline (a widget refresh) a budget below the deadline;** the first launch after an upgrade is the slow one (`droid fd012d2`).

## Main thread

- **Build indexes off the main thread; let the app be usable before secondary indexes finish,** and make a query wait for its index instead of answering from half of it.
- **Move per-change bookkeeping (Spotlight, search candidates, counts) to background tasks with value snapshots,** recompute only what changed, and let a newer run cancel an older one. Spotlight held the main thread 151 ms after launch, 35 ms after (`mac 4f56277`).
- **Gather file-system events for 200–300 ms, update the index in place, and rebuild trees only when files came or went** (`linux 83dbb52`).
- **Build expensive widgets lazily** (menus, card lists, restored tabs) (`linux a98b77c`), and drop a background result whose document is no longer shown (`linux 2991972`).
- **Decode pictures once, off the main thread, at the size drawn, cached by path and date,** and reserve their room from the file header before decoding (`droid 7f56209`).
- **Delete SQLite FTS rows by `rowid`;** a delete by an unindexed column scans the table: 6 s became 0.8 s (`linux ca815ca`, `mac 92b0bc8`).
- **Version a derived index and rebuild it once per workspace when the parser's output changes** (`droid 497c385`).
- **Swift:** run a `Regex` only on lines that hold its required ASCII marks, and make patterns and `Calendar` values `static let` (`mac b757c79`); compute sort keys before the sort (`mac 52e99c5`); split independent work with `concurrentPerform`, each worker writing its own slot.

## Measuring a GUI

- **Drive the real app from a script inside it.** An environment variable names a script of lines (`open`, `menu`, `key`, `type`, `shot`, `state`, `wait`, `quit`); each line logs the main thread's stalls, the time to the first answer and the layout time. It needs no Accessibility or Screen Recording permission and repeats exactly. Daftar's `PerfScript` (daftar-mac) is the model; its `type 12 text\e` line types at a person's speed and logs each key's time to the view, the main thread's CPU time per key (`CLOCK_THREAD_CPUTIME_ID`), and the scroll at each frame.
- **Run it on a copy of the real data without `.git`, with a test `XDG_CONFIG_HOME`:** real notes give real costs, and nothing is committed or pushed.
- **Compare like with like.** In the plain editor a key changes the text inside the key event; in Neovim mode the text arrives a moment later and then goes through the same styling and drawing. "Key to text" read 6 ms against 16 ms, while the main thread's CPU time per key was the same (18 against 19 ms). Compare CPU time per key, or time to the drawn frame, not the time until a model value changed.
- **Use `sample <pid>` to see where time goes, never how long.** At 1 ms it slowed the app enough to read 31 ms a key that was 16 ms without it; 5 ms is gentler. Read the shares of a coarse profile as shares.
- **Size a part's cost by removing it for one run and comparing.** Turning off the full-screen redraw on each edit saved 2.5 of about 19 ms a key: worth doing, but not the main cost. A change that makes no measured difference is taken out again.
- **Count a key that waits for the next one as silent, not slow.** In Vim the first `y` of `yy` and the `g` of `gg` change nothing on screen; a measure that waits for a change after each key charged them with the time to the next key, and showed line commands at 268–553 ms that took under 40 ms. Count each change for the last key sent before it (`mac 56815f4`).
- **Know the floor:** time keys that change nothing (Escape in normal mode). Daftar's was about 7 ms of a typed key's 17, so the letter's own cost was about 10 ms, and a fix of 1 ms was a tenth of it.
- **Subtract your own instrument.** A 1 ms polling loop and a 4 ms scroll timer that formatted a string at each tick were about 10% of the main thread; record only the changes, as numbers, and format them at the end.
- **Record the screen to see what a person sees:** `screencapture -x -v -V <seconds> out.mov` records only changed frames, so the frame times are the screen's updates. Cut the app's region and look at the frames at full size; a sheet of small frames made a cursor look one frame late when it was not. To measure motion, estimate each frame's vertical shift against the last (the mean absolute difference of the gray rows over a range of shifts).
- **Align the video and the log by the clock:** write the wall time at the start of each scripted step, and the time the recording started. Guessed offsets of one second put a "backward scroll" in the wrong phase; aligned, the scroll only moved forward.
- **Compare builds back to back, in the same visibility state.** A hidden or full-screen window answers in a third of the time of a visible one, and a web view behind other windows does not paint.
- **Delete recordings after use:** they show the whole screen, other apps included.

## Web views

- **Mark each stage of a page render with `performance.mark`,** so a benchmark in a real web view can say where time goes (`mac 1f81eb9`).
- **In a scroll handler, read all layout first and write after, once per frame;** render diagrams lazily near the viewport, and cancel the last document's work when a new one shows (`linux ca84a4e`).
- **Restore the scroll only after the late layout steps (code bars, folds) have drawn** (`linux a8117b4`).
