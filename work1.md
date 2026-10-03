# work1: live images, the REPL and text equality

Port the interpreter work done in Kaos's vendored copy
(`~/code/kaos-rebis-native/vendor/rebis-lang`, branch `rebis-native`) into this
repository, so Rebis itself carries it and Kaos vendors it back unchanged.

Status: implemented on Rebis branch `live-image`, with the host bundle synced
into both `~/code/kaos` and `~/code/kaos-rebis-native`. Kaos main now uses the
same per-universe image adapter; native retains its policy/reaction machinery.

The port also fixes transitive module invalidation, reuse of runtime-loaded
declarations, compilation-time source archiving, and REPL `:load` scope.
`contrib/vendor_rebis.py` syncs or checks the 160-file host bundle byte-for-byte.

Validation on 2026-10-03: 946 release tests pass (including additional cache and
REPL regressions); release Clippy with `-D warnings`, Rust 1.80, formatting,
documentation with `-D warnings`, and the piped REPL session pass. Both std and
host-directory benchmark modes report identical answers. The measured Kaos
one-rite warm run was 183.2x faster (29.87 ms plain, 0.163 ms warm), exceeding
the 20x requirement. Kaos's complete universe suite passes in each worktree
when run serially; the native guide parser now reads the existing ASCII comment
separators and its guide test respects the runtime-only policy module.
The original steps and acceptance criteria below are retained as the brief.

## 1. What is being ported

| Piece | Files | What it does |
|---|---|---|
| Shared macro tables | `src/agents/mod.rs` | `Functions` becomes a newtype over a shared, copy-on-write map of `Arc` definitions. Entering a scope clones a pointer instead of deep-copying every body. Aliases `Definition`, `Compiled`, `Declared`. |
| Live image | `src/image.rs` (new), `src/agents/mod.rs`, `src/lib.rs` | `Image`, `ImageStats`, `Defined`. Keeps compiled modules (by resolver fingerprint), checked programs (by entry text, touched module fingerprints and a definitions counter), module sources and global definitions across runs. `run`, `run_with_inlet`, `define`, `undefine`, `definitions`, `source_of`, `forget_module`, `modules`, `generation`, `stats`, `record`. |
| Late binding | `src/agents/mod.rs` | `Engine` gains `image: Option<&Image>` and `compiled_sources`; `expand_call` falls back to the image's globals at the moment of the call. `run_orchestration` gains an `image` parameter; `resolve_for_typecheck` becomes seedable, can skip building the merged program, and reports touched modules and compiled sources. New crate-private entry point `orchestrate_in_image`. |
| Text equality | `src/agents/numeric.rs` | In the numeric plane, `[same]` compares two texts exactly when either is not a quantity. Quantities compare as before. |
| REPL | `src/repl.rs` (new), `src/main.rs` | `rebis repl`: `~` defines or redefines, other forms run with the person answering prompts (`:echo` for dry runs), `:defs :show :undef :load :stats :quit`. `CollectionResolver` gains an mtime `fingerprint`. |
| Tests | `tests/image.rs` (new) | 8 tests: equal answers to plain runs, compile once and reuse checks, recompile on edit, late-bound redefinition, mid-run redefinition, shadowing and definitions-only, image record, exact text equality. Plus the REPL's bracket-completion unit test. |
| Benchmark | `examples/image_bench.rs` (new) | Plain vs image runs, stage breakdown, steady-state costs. |
| Docs | `docs/HOSTS.md`, `README.md`, `CHANGELOG.md`, `docs/PLAN_LISP.md` | "Live images" host section; "A live image" README section; Unreleased changelog entries; phase 4 status note. |

No new syntax, operators or glyphs. Everything stays ASCII.

## 2. Starting point

- This repository is at `039f88b` with a clean tree.
- The vendored copy that the work was built on differs from this repository in
  one place: a formatting-only line in `src/agents/mod.rs` (the
  `Expr::Imaginary` arm, rustfmt). The patch should apply after `cargo fmt`, or
  with that one hunk resolved by hand.
- MSRV is 1.80 (`Cargo.toml`). The ported code already avoids `is_none_or`
  (1.82). Keep it that way.

## 3. Steps

1. **Branch.** `git switch -c live-image` from `039f88b`.
2. **Produce the patch** from the Kaos worktree, limited to the Rebis tree:
   `git -C ~/code/kaos-rebis-native diff HEAD -- vendor/rebis-lang` plus the
   untracked files (`src/image.rs`, `src/repl.rs`, `tests/image.rs`,
   `examples/image_bench.rs`), with the `vendor/rebis-lang/` prefix stripped.
3. **Apply** with `git apply -p3` (or copy the four new files and apply the
   diff for the modified ones). Resolve the formatting hunk if it conflicts.
4. **Make the benchmark standalone.** `examples/image_bench.rs` reads a
   framework directory given as its first argument and assumes the Kaos
   `pleroma/*` names. Keep the argument; document that any directory of
   `name.rebis` files works when served as `pleroma/name`, and give a fallback
   that uses this repository's own `src/std` modules when no directory is
   given, so the example runs here without Kaos.
5. **Drop Kaos references** that only made sense in the vendored copy: the
   README's and CHANGELOG's mention of "the Kaos framework benchmark" becomes
   "a host benchmark (`examples/image_bench.rs`)", with the Kaos numbers given
   as one measured example.
6. **Verify** (section 4).
7. **Report back to Kaos.** Once merged here, Kaos re-vendors this repository
   and drops its local copy of the change; the diff between the two must then
   be empty.

## 4. Acceptance criteria

All of these must hold before the branch is considered done:

- `cargo test --release --no-fail-fast` passes. The baseline before the port
  was 931 tests; after it, 940 (931 + 8 image tests + 1 REPL unit test).
- `cargo clippy --release --all-targets` reports **zero** warnings, as before.
- `cargo +1.80 build` succeeds (MSRV).
- `rebis repl` session check, piped:
  ```text
  :echo on
  (~ greet (who) ($ "hello " who))
  (greet "Ana")                       -> ? hello Ana / = hello Ana
  (~ greet (who) ($ "good evening " who))
  (greet "Ana")                       -> redefined greet, then good evening Ana
  :show greet                         -> (~ greet (who) ($ "good evening " who))
  ```
- `cargo run --release --example image_bench -- <framework-dir> 40` reports
  `same answers: true` for every program. A one-rite program in a warm image
  must cost at least 20 times less than its plain run (measured in Kaos:
  ~26 ms plain, ~0.1 ms warm).
- `docs/HOSTS.md#live-images` exists and the README links to it.

## 5. Behavioural contract (must not regress)

- **Same answers.** A run through an image answers, fires and diagnoses
  exactly what the same run does without one.
- **Shadowing.** A program's own `~` definitions and `#` imports shadow the
  image's globals. Only names a program neither defines nor imports reach the
  image.
- **Definitions only.** `Image::define` installs nothing unless every item is a
  named `~` (optionally under a `/` model route).
- **Record differences, documented.** In an image, a module's source is
  archived only by the run that compiles it (`Image::record()` returns all of
  them), and the expanded program is not archived a second time. Nothing else
  about the record changes.
- **Module budget.** Modules answered from the image do not count against a
  run's `module_imports` limit; modules compiled by that run do. Document this
  in `docs/HOSTS.md` if it is not already explicit.
- **`[same]`.** Over two quantities it means what it meant. Over texts, inside
  `| |`, it is exact equality. The text-plane spelling `([same] "a" "a")`
  without `| |` is unchanged in this work (still phase 4, open).

## 6. Risks

| Risk | Likelihood | Effect | Mitigation |
|---|---|---|---|
| The formatting difference makes the patch fail to apply | medium | low | `cargo fmt` first, or resolve the single hunk by hand |
| A host relied on module sources being in every run's record | low | medium | Only image runs change; plain `orchestrate*` entry points are untouched. Documented, and `Image::record()` restores them |
| Late binding surprises a host that expected a snapshot | low | medium | Documented as the image's defining property; a host that wants a snapshot simply does not `define` while runs are in flight |
| `[same]` over text changes a program that compared texts numerically | low | low | Before, such a comparison was an error (texts are not quantities), so no working program changes meaning; covered by the full suite |
| Benchmark depends on Kaos files | certain, if unchanged | low | Step 4 makes it standalone |
| Mutex contention when many threads share one image | low | low | Lock held only for map lookups and inserts, never across a run; measure before optimising |

## 7. Out of scope

- The Kaos side (per-universe images, policy, reactions, `teach`, the ASCII rite
  protocol). Those stay in Kaos.
- Phase 4's remaining half: text-plane `[same]` without `| |`, and text
  readings for `[less]`/`[more]`.
- Persisting an image to disk between processes.

## 8. Rollback

Everything lands on `live-image`. If any acceptance criterion fails and cannot
be fixed, delete the branch; `main` is untouched. After merge, the change is
one commit range and can be reverted as a unit.
