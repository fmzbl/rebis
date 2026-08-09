# Changelog

All notable changes to Rebis are documented here. The project follows
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### language

- **`i` — the quarter turn in the numeric plane.** `^` negates and negating
  twice is the original, so `^` is a *half* turn; the plane had nothing whose
  square was it. Now it does, and a quantity is a flat part plus a turned one.
  There is no new operator: `i` is a numeral like `42`, and `($ 2 ([product] 3
  i))` is `2+3i` out of glyphs that were already there. Four readings a fold
  cannot give are new mediations — `[flat]`, `[turned]`, `[conjugate]` and
  `[norm]` — and each answers a flat quantity, so everything downstream of one
  keeps working.

  Nothing that did not have a turn behaves differently. A flat quantity prints,
  compares, rounds and reduces exactly as before; a turned part that cancels
  prints as a plain number rather than one with `+0i` after it. A *bound* `i` is
  still looked up before the numeral is read, so a loop counter or macro
  parameter called `i` is unaffected, and a word that merely ends in the unit
  (`pi`, `std-i`) is still a word — the coefficient is parsed, not assumed.

  Exactness is kept the way the plane keeps it everywhere else. Multiplication
  crosses the parts over, and division goes through the conjugate so the
  denominator becomes flat and nothing is approximated. A magnitude is the
  square root of the norm and is usually irrational: `[abs]` answers when it is
  exact (`3+4i` is `5`) and otherwise refuses and names `[norm]`, which always
  is — the same rule as `[round]`, where the grid is asked for and never
  assumed.

  What a turn has no answer for is a diagnostic rather than an invented value.
  There is no arrangement of the turned quantities that multiplication respects,
  so `[less]`, `[more]`, `[max]`, `[min]` and `/` refuse one; answering `0`
  would be a wrong answer in the shape of a right one, and `%` reads `0`, so a
  branch would then be taken on it. `Number` accordingly has no `Ord` at all —
  order is `Number::compare`, which returns a `Result`, because a `PartialOrd`
  yielding `None` would make `<` silently false. `[same]` is structural and
  reads a turn as readily as a number.

  A turned quantity crosses into text as `2+3i` and reads back in, which is the
  existing rule about the planes composing holding for the two-part form — and
  it has to, because a binding stores what a quantity printed as. `+` is an
  operator in source, so a literal in a program is written with `$`; the joined
  form is a crossing, not a source form. Pinned by `tests/quarter_turn.rs`,
  whose every case runs with no model available at all: the turn lives inside
  `| |`, so it costs nothing.

  This is unrelated to the imaginary *space* `{ }`, which is a modality of
  memory and shares nothing with it but a word mathematics chose badly.

### std

- **`std/context` — the record as a budget.** Three modules already owned the
  operators (`std/memory` the flashback and the dream, `std/imaginary` the space,
  `std/amend` the supersede); none owned the accounting. Every accepted answer
  becomes evidence, a recall reads the record and a `+` framing puts it in scope,
  so every line is paid for again by every later prompt — and the lines
  responsible are usually not findings but RECEIPTS: an exit status, a diff, a
  line of JSON, the word DONE.

  `std-performed` is the shape that fixes it, and the idea the module is built
  from: run the work inside a space and let the space answer a free `|1|`, so the
  step is visibly done without its transcript becoming evidence. `std-obtained`
  extends it to the measurement seam — press a button, then read the exact value
  it wrote with `(&: …)`, because a firing that reports `the Sharpe was 1.78` has
  put a figure through a paraphrase and the paraphrase is what gets compared.
  `std-forgotten` keeps nothing at all, not even plane memory.

  `std-once` is the only one that saves calls rather than lines: one firing asks
  whether a finding is already known, and the work runs only if it is not.
  `std-briefed` frames a multi-stage working with a recalled subject instead of
  restating it per stage. `std-compacted` is the operation the module exists for —
  recall a subject, reduce it, supersede what it held, and dream the replacement,
  which needs all three memory operators at once and is easy to get wrong at a
  call site. `std-compacted-by` is the same with a caller's own reduction, for a
  subject whose value is in what the default wording would discard.
  `std-narrowed` reduces what reaches one working without touching memory.

  Two wordings were added to `std/canon`, which is where phrasings live:
  `std-established` (conclusions and their falsifiers, explicitly discarding the
  reasoning — a summary that keeps the steps has compacted nothing) and
  `std-bearing-on` (the part of a memory that touches one question, quoted rather
  than paraphrased).

  Inventory: 31 modules / 175 macros → **32 modules / 185 macros**; the pinned
  counts in `tests/std_library.rs` move with it. Eight new tests assert what
  became EVIDENCE rather than what ran — `std-narrowed` shipped broken in a first
  draft because it threaded the extract through an arrow's `it`, which a working
  whose body begins with an arrow consumes as its own input, so the extract
  arrived empty. It binds the extract and passes it as an argument now.

- **`std/geometry` — figures: vertices, edges, and closure.** A mediator square
  is already a star whose points cannot see each other, and an arrow chain is
  already a path that never converges; this module names the figures that need
  both. `std-circuit` closes a path back onto its origin so the origin is read a
  second time by its own round trip, and `std-holonomy` converges the two
  readings — with a symbol judge that is a promptless test of whether transport
  around the loop preserved the claim. `std-triangle` reads one ring from each of
  its three vertices, which asks what the figure says independently of where
  reading began. `std-radial` is the hub-and-spoke wheel a bare square cannot
  draw, since square branches are isolated and a shared brief has to travel down
  each spoke by arrow.
- **`std/divine-geometry` — proportion, and figures that generate themselves.**
  Where `std/geometry` lays out a fixed number of vertices, these are rules about
  ratio applied to their own output. `std-vesica` is the seed — two workings,
  each read through the other, converged together with both wholes, so a claim
  true only inside the overlap is visible as such rather than credited to both;
  `std-triquetra` is the flower's generating cell, every pair overlapped before
  any of them are allowed to agree. `std-inscribe` pins a construction between an
  outer frame and an inner seed, written with backflow so the deliverable is the
  frame. `std-section` is one proportional cut and `std-golden` is that cut
  applied to its own remainder — finishing the greater part each round and
  carrying only the lesser forward, which is linear in rounds where `std-dnc` is
  exponential and `std-anneal` re-fires the whole structure.
- **`std-next` moved from `std/spiral` to `std/divine-geometry`.** The
  Fibonacci recurrence now sits beside the proportion its ratios converge on:
  the growing ladder and `std-golden`'s shrinking cut are one construction read
  in two directions. `std/spiral` re-exports it by nested import — the same
  mechanism `std/tournament` uses for `std/spread` — so `(# std/spiral)` still
  brings `std-next` into scope and no caller changes. Pinned by test:
  `spiral_reexports_the_fibonacci_recurrence_from_divine_geometry`.
- **Every macro now documents every parameter, and both rules are enforced.**
  The library carried cost notes unevenly and, in `std/assurance`, a C-style
  signature convention that appeared nowhere else. Every macro in all
  twenty-two modules now states a contract for each parameter (what shape it
  must have, how often it fires), a `; Cost:` note in terms of those parameters,
  and an example. Two new build-gate tests keep it that way:
  `every_macro_documents_its_cost` and
  `every_macro_documents_each_of_its_parameters`.
- **`std-try-else`'s cost is corrected.** Its note implied it was cheaper than
  `std/gate`'s `std-or-else`. It is not: the primary is spliced into both the
  condition and the accepted branch, so acceptance fires it twice plus a judge
  call. What laziness buys is that the fallback never runs unless needed — worth
  having when the fallback is the expensive one, not a saving on the happy path.

- **`std/spiral` — Fibonacci restart scheduling.** Attempt budgets are lengths
  of text rather than numerals, so the recurrence is `($ a b)` and the whole
  ladder is assembled during expansion with no model call. `std-solar` and
  `std-lunar` are mutually recursive twins: the lunar draw wraps the working in
  `^`, making a retry a genuinely different reading rather than the same prompt
  fired again. Banishment is structural — only the distilled crossing reaches
  the next rung, and it travels by arrow because `$` carries text, not values.
  `std-restart` is the same ladder without polarity, for the ablation.
- **`std/sieve` — short-circuit gating over several judges.** The language
  cannot synthesize a bare 0 or 1, so these combinators compose control rather
  than conditions: nested `%` means a later judge expands only when an earlier
  one left the decision open, and a rejected sieve pays for one judge.
- **`std/mirror` — orientation duality as a combinator.** `^` was used inside
  `std/dialectic` but never offered as a strategy; `std-both-ways` runs a
  working in both orientations and converges them, promptless with a symbol
  judge.
- **`std/seam` — the `&` input port.** No std module used the input seam
  before, which left the library unable to express a gate that is not a
  judgement. `std-gated-by` runs a working and lets the host decide: a port
  symbol yields the host's value with no model call, so mechanical fitness
  reaches a program here or nowhere. Port names are not values — the evaluator
  never substitutes them — so the module fixes the canonical name `seam`.
- Inventory: 16 modules / 58 macros → **20 modules / 77 macros**; the pinned
  counts in `tests/std_library.rs` move with it.

- **Syntax inversion `(^ E)`.** A pure, involutive orientation dual that
  recursively exchanges `->` and `<-` while preserving operand order. Atoms,
  imports, macro definitions, and `$` are fixed; groups, squares, and quoted
  syntax are traversed. Macro calls expand before their result is inverted. The AST,
  parser/token API, formatters, deterministic calculus, orchestrator events,
  tree/mandala renderers, CLI help, Vim syntax, and Kaos host all expose it.
- **String composition `($ A B …)`.** The one operator over the language's
  fundamental value. It *interpolates* its operands into one string and yields
  that string — pure text construction, nothing inside `$` fires or runs. An
  operand contributes text: a prompt its characters, a symbol its bound value, a
  macro its expanded text (not fired), a nested `$` its assembled text; any other
  (a program) contributes nothing. The assembled string is a prompt in the
  position the `$` sits, so it fires there, once. It never peeks inside a quoted
  string: a `$` in a prompt (`"it cost $100"`) stays literal. Interpolation adds
  no model calls. **Variables are macro parameters** — no binding keyword — and a
  text constant is a macro whose body is a prompt, usable in `$` without quoting.
- **Mediator delimiters are `<` and `>`.** A mediator square is written
  `([M] A B …)` (was `([M] …)`); the identity sigil is now `o-[]-o`. The arrows
  `<-`/`->` are unchanged and coexist with the mediator delimiters.

## [0.0.1] - 2026-07-16

Initial open source release.

The language: quoted strings are the only model prompts; bare atoms are
symbols; `->` and `<-` route real answers; `([M] A B …)` runs branches and
mediates their results; `~` defines structural macros with quote/unquote and
higher-order calls; `(# module)` imports definition-only modules; `;` starts
a line comment.

What ships in this release:

- **Lisp-style source files.** Multiple top-level forms need no redundant outer
  group. Definitions share the implicit program scope, and canonical and pretty
  formatting preserve that program boundary.

- **A pure core.** The runtime writes no prompt text of its own. A model
  only ever receives quoted program prompts plus the documented `INPUT:` /
  `RESULT n:` labels that carry routed answers.
- **Deterministic mediation.** A square whose mediator is pure symbols
  (`([verified-root-cause] A B)`) judges its branches without any model
  call: each answer is reduced to its content tokens and scored by how well
  it round-trips onto the mediator's tokens. The best answer wins.
- **Concurrent squares.** Square branches are unordered and isolated, so
  `orchestrate_parallel` evaluates them in parallel, bounded by
  `RuntimeLimits::with_max_concurrency`. Results, events, and labels always
  merge in source order; a bound of 1 is byte-identical to sequential runs.
- **The embedded standard library.** Fourteen definition-only modules
  (51 macros) under the reserved `std/` namespace, compiled into the crate
  and documented inline: flow, spread, map, gate, loops, evolve, debate,
  dialectic, search, tournament, reflexion, committee, and the two phrasal
  modules canon and shape. Structural modules contain no prompt text
  (enforced by test). `(# std)` imports the whole folder, while an exact leaf
  import remains available. `std_modules()` lists the sources for host tooling.
- **A deterministic record calculus** (`eval`, `run`, `reflect`,
  `holonomy_reflected`) for scoring text against evidence without a model.
- **Typed diagnostics and live events** for every runtime problem and
  execution step, with hard budgets for expansions, module loads, model
  calls, and concurrency.
- **Zero dependencies.** The crate is std-only and builds offline; hosts
  supply the model behind the one-method `Oracle` trait.
