# Compose migrations

Each section is one Compose release that deprecated an API both apps use. Each one names what to use instead and the trap that CI or a test found. The apps build with warnings as errors, so each deprecation is a CI failure.

## Compose 1.13 and material3 1.5 (BOM 2026.11.01)

Done on 2026-11-27 in pasaporte-android#16 and daftar-android#48. The BOM needs compileSdk 37.1 or later (see `SKILL.md`).

### Text fields: from a value to a `TextFieldState`

The `BasicTextField(value, onValueChange)` overloads, `VisualTransformation` and `PasswordVisualTransformation` are deprecated. Use the state-based field:

| Old | New |
| --- | --- |
| `var text by remember { mutableStateOf("") }` and `value`/`onValueChange` | `val state = rememberTextFieldState()`, and `state = state` on the field |
| `PasswordVisualTransformation()` | `OutlinedSecureTextField(state = …)`, and for a "show" button `textObfuscationMode = if (revealed) TextObfuscationMode.Visible else TextObfuscationMode.System` |
| `singleLine = true` | `lineLimits = TextFieldLineLimits.SingleLine` |
| `keyboardActions = KeyboardActions(onDone = …)` | `onKeyboardAction = { submit() }` |
| set the text from code | `state.setTextAndPlaceCursorAtEnd(…)` or `state.edit { … }`; `state.clearText()` to empty it |
| `VisualTransformation` that styles text | `OutputTransformation`, with `addStyle` on the `TextFieldBuffer` |
| filter or watch each edit | `InputTransformation` |

**A field that a ViewModel owns.** When the value lives in a ViewModel, keep one `TextFieldState` in the composable. Push the model's value into the state in a `LaunchedEffect(value)`, and only when the text differs. Send the edits back from a `snapshotFlow { state.text.toString() }` collector. Use `rememberUpdatedState` for the callback.

**`snapshotFlow` is one frame late.** The collector runs after the frame. When the model must see each edit in the same frame (an editor with undo, or tests that type and then read the model), send the edit from an `InputTransformation` instead. The field runs it synchronously for each edit that a person makes, also for a change of the selection only. A change from code (`state.edit`) does not run it. daftar-android's `EditorField` in `NoteEditor.kt` shows the pattern: it keeps the last known value, sends only real changes, and drops the echo of its own edits when the model sends them back. Four Robolectric tests failed with the `snapshotFlow` version.

**Keep each place in the text at the same place in the drawn text.** The daftar-android editor draws a styled copy of the note through an `OutputTransformation` (`EditorTransformation`). It replaces only the characters that differ, one for one, appends the extra last character, and then adds the styles. Thus the cursor, the selection and a tap on a task box need no offset map. When the drawn text does not match the field's length, it shows the field's text plain.

**`ExposedDropdownMenu` is now an extension** on `ExposedDropdownMenuBoxScope`. Code that compiled before fails with "Unresolved reference" until you add `import androidx.compose.material3.ExposedDropdownMenu`.

### `ListItem`: the headline is the content

`ListItem(headlineContent = { … }, …)` is deprecated. The headline moves to the trailing lambda: `ListItem(supportingContent = …, …) { Text("…") }`. With many call sites, run `scripts/listitem.py <files>`. It moves a `headlineContent = { … },` that is the first argument on its own line to after the closing parenthesis, and it prints the count for each file. Check the diff and run ktlint after it. It does not handle a headline that is not the first argument.

### `Slider`: from a value to a `SliderState`

`Slider(value, onValueChange, valueRange, steps)` is deprecated. Use `rememberSliderState(value, steps, valueRange)` and `Slider(state)`. A settings screen that stores the value elsewhere needs two ways:

```kotlin
val state = rememberSliderState(value, steps, valueRange)
LaunchedEffect(value) { state.value = value }
Slider(
    state = state,
    onValueChange = { v ->
        state.value = v
        onValueChange(v)
    },
)
```

When you give `onValueChange` to the `Slider`, the state does not move by itself; set `state.value` before you forward the value. pasaporte-android keeps this in one private `SettingSlider` in `SettingsScreen.kt`.

### Compose tests

Use `androidx.compose.ui.test.junit4.v2.createComposeRule`. The v1 rule is deprecated.
