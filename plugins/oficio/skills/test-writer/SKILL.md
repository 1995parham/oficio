---
name: test-writer
description: Write tests for a file or a function in the style the project already has, run them, and report what they show. Use when Parham runs /test-writer, or asks to write, add or extend tests for some code, to cover a bug with a test, or to raise the coverage of a package.
argument-hint: "[file-or-function]"
---

# Write tests

Write tests for **$ARGUMENTS**.

## Rules that always apply

1. **Do not change the code under test to make a test pass.** When a test shows a bug, keep the test, report the bug and let Parham decide. A change for testability (an interface, an injected clock) needs his go-ahead.
2. **Run the tests before you say they pass.** Give the command and its result. A test that you could not run is reported as not run.
3. **A new test must be able to fail.** Break the behaviour for a moment (or reason from the diff of a bug fix) and see the test fail, at least for the central case. A test that passes against wrong code is worse than no test.
4. **No new dependency and no new framework.** Use what the project uses.
5. **No real secret, customer data or production host in a test or a fixture.** Tests do not call a live service unless the project already has that kind of test and Parham asked for it.

## Steps

1. **Find the target and read it.** List its behaviours: the inputs, the outputs, the errors, the side effects.
2. **Find how the project tests.** Read two or three tests near the target and copy their shape: file name and place, imports, helpers, fixtures, assertion style, naming. Find the command in the `justfile`, the `Makefile`, the CI workflow or `CLAUDE.md`.
3. **Choose the cases.** The normal path, the limits (empty, zero, one, many, the largest), the errors, and each bug that the history of the file shows. For a bug fix, the first test is the one that fails without the fix.
4. **Write them.** Test behaviour through the public interface, not the internal steps. One reason to fail per test, a name that says what is expected, no state shared between tests, no order between tests. Use real objects; use a fake only for what is outside the process (network, clock, another service).
5. **Run them**, then the whole package or module, so that a helper you changed did not break a neighbour. Run the linter the project uses on the new file.
6. **Report**: the cases covered, the command and its result, the cases you left out and why, and each bug the tests found.

## By language

- **Go.** Follow the `go-projects:go-projects` skill. Table-driven tests with `t.Run`, `t.Parallel()` where the package already uses it, the assertion library the package already has, `go test -race ./...`. For time, `testing/synctest` and not a real sleep.
- **Python.** `pytest` when the project has it, with its fixtures and `parametrize`.
- **Shell.** The project's own test helpers when it has them (for example `bats`, or a `unit.sh` beside the tests). Run `shellcheck` and `shfmt` on the new file.
- **TypeScript and others.** The runner in `package.json` (or the project's equivalent), and the style of the nearest test file.
