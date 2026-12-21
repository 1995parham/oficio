# What the person meets: accessibility, languages, motion

Rules from all three Daftar apps, for any platform. Commits are named by repository: `mac`, `linux`, `droid`. The macOS-specific accessibility API notes are in `macos.md`.

- **Give every custom control its role and state for screen readers** (a checkbox with checked, unchecked or mixed; a heading; expanded or collapsed), and every icon button a spoken name. Task boxes were pictures with a click handler, and a copy button said the English word "copy" (`droid ddf3bb7`).
- **Say in words what only a colour or an icon shows:** status, priority, overdue, the focused pane.
- **Keep the hit target large without growing the layout;** a bigger checkbox doubled every line of a list.
- **Route every string a person reads through translation, those built in code too, and grep for literals:** lint checks only resource files, and `"$n overdue"` built in code showed English on a Persian system (`droid 9227b99`).
- **Set each line's text direction from its own words, and test right-to-left text with digits and dates** (`editor.md`).
- **Normalise text the same way when you index and when you search** (letter forms, digit scripts, zero-width joiners), and show results in the person's own characters (`droid feec52f`).
- **Match keyboard shortcuts by key code on the Latin layout,** or they stop working with a Persian input source (`mac 6f0d41e`).
- **Honour the system's motion setting** (Reduce Motion, `gtk-enable-animations`): with it off, change content at once.
- **Give nested styles inside a coloured highlight the highlight's text colour,** keeping their weight and slant; their own accent colours on the fill could not be read (`droid 0966bea`).
- **Keep a failure visible until the person acts on it,** not in a toast that goes (`linux 8daf3be`). When an app has no crash console, record its last crash itself and show it in Settings with a Share button.
- **Keep view state (folder, search text, filters) across the process being ended,** and apply the first navigation state once, not at each redraw (`droid 7522a09`).
- **Make print and export use the light palette.**
