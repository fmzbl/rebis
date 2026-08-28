# Rebis as a category, and the type system built on it

`docs/ALGEBRA.md` proves five properties of Rebis's operators against the
real interpreter. One of them, read together, is a category:

- **Objects.** Every Rebis program (or sub-program) a `->` can route into or
  out of.
- **Morphisms.** `->`, from whatever a program's producer answers to
  whatever its consumer receives.
- **Identity.** `(.)` — `run_identity`'s entire body is `output:
  input.map(...)`, so `(-> a .) ≡ a` and `(-> . a) ≡ a` for every `a`
  (`tests/conformance.rs::arrow_has_a_real_identity`).
- **Composition.** `run_flow` routes `produced.text()`, the producer's own
  top-level answer — never everything fired along the way — which is
  exactly what makes `(-> (-> a b) c) ≡ (-> a (-> b c))`
  (`tests/conformance.rs::arrow_composition_is_associative`). Associative
  composition plus a two-sided identity is the whole of a category's axioms;
  Rebis's arrows satisfy both, proven, not merely by analogy.

This was not always true. Before this session's rewrite of `run_flow`, `->`
routed `answers_since` a shared start — everything fired since the producer
began — which made it provably **not** associative and left it with no
identity at all (`docs/ALGEBRA.md`'s "What this changes going forward").
Rebis's arrows only became a category once composition stopped
accumulating and started composing.

`<-` is not a second category living beside this one — `(<- a b) ≡ (-> b
a)` exactly (`backflow_is_forward_with_its_operands_swapped`), so `<-` is
`->`'s own opposite-category arrow, `Rebis^op`, and every fact proven for
`->` already holds for `<-` read backwards.

## The other composition shape: `[]` as a product

`[]` does not compose sequentially — it converges independent branches
through a mediator, which is a categorical **product**'s universal
property in miniature: given branches typed `A` and `B` and a mediator `m :
(A × B) -> C`, the square as a whole is a morphism `(A × B) -> C`. `[]`'s
proven isolation (`docs/ALGEBRA.md`'s "branches form an unordered, isolated
set" — each branch reads its own snapshot of the record, so no branch can
observe another's state) is exactly the independence a product's factors
are supposed to have. This document does not claim `[]` has been proven a
product in the strict categorical sense (that needs a uniqueness property —
every other candidate morphism into `A` and `B` factors uniquely through
`m` — which nothing here checks or claims); "resembles a product closely
enough to type-check as one" is the honest, narrower claim `src/category.rs`
actually relies on.

## `^` as a dagger

`invert_syntax` is a proven involution (`^(^(E)) = E`) that exchanges every
arrow's orientation while leaving everything without one fixed. A
**dagger category** is a category equipped with a contravariant involutive
functor — exactly this shape: `^` reverses composition order (`Forward`
becomes `Backflow`, the arrow whose producer/consumer are swapped) and
applying it twice is the identity functor. Rebis was not designed around
this vocabulary; it is what the vocabulary calls a structure the language
already had.

## The type system: `src/category.rs`

A category with unnamed objects checks nothing — "every program composes
with every other program" is true but useless. `src/category.rs` adds
**named objects** (a tag — `Number`, `Verdict`, `Patch` — not a structured
type language) that a macro can be declared against, and a checker,
[`typecheck`], that walks a parsed program and reports every `->`/`<-`
composition or `[]` product whose declared objects do not line up.

```rebis
(category classify Incident Severity)
(category triage Severity Plan)
(~ classify (report) (-> report "What severity is this?"))
(~ triage (severity) (-> severity "What is the response plan?"))

(-> (classify "disk full on db-3") (triage "..."))
```

`classify : Incident -> Severity` and `triage : Severity -> Plan` compose
cleanly — `typecheck` reports nothing. Swap `triage`'s declared domain to
`Plan` by mistake and the same program now reports exactly one diagnostic,
naming both sides, before a single model call is made.

`typecheck` also checks a declared macro against its own promise, not only
against its call sites: given `(category f A B)` and `(~ f (x) body)`, if
`body`'s own inferred type is knowable, its codomain must actually be `B`.
A macro declared to answer `Verdict` whose body structurally composes
through to something declared `Report` is reported at the definition, the
same way a bad call site is — a definition that cannot deliver what it
promised is exactly as real a mismatch.

**Design constraints, deliberately narrow:**

- **Opt-in and purely additive.** A program with no `category` declarations
  produces no diagnostics, ever — a mismatch is only reported between two
  sides that *both* declared a type and disagree. This is the same
  discipline `docs/SPEC.md`'s "Scope discipline" already holds every other
  feature to: nothing here may cost or restrict a program for a shape it
  did not opt into.
- **No grammar change.** `(category f A B)` is an ordinary `Expr::Call` —
  `typecheck` reads it directly out of the same parsed tree `orchestrate`
  already builds. `category` is reserved, the same way `operate` and `.`
  already are (`parse_function`/`parse_bind` refuse to define or bind it),
  and `expand_call` expands a literal `(category ...)` left inside an
  orchestrated program to the free identity — costing, firing, and
  reporting nothing — so a declaration left in place is genuinely inert at
  run time, not merely undefined-and-ignored. None of `run_flow`'s,
  `run_square`'s, or any other runtime function's actual *behavior* is
  touched by this module existing; the one small addition is this single
  no-op expansion rule.
- **Objects are names, not a type language.** No variables, no generics,
  no inference — checked by string equality, which is already enough to
  catch the actual failure mode (a macro's output threaded into a stage
  built for a different kind of thing entirely) without building machinery
  a model-answer-typed language has no real use for.
- **Products, for `[]`.** `(category merge (A B) C)` declares `merge : (A ×
  B) -> C`; a `[]` square whose mediator is declared this way is checked
  branch-by-branch, in source order, against the corresponding factor —
  the same order `run_square` already labels branches' `RESULT n` blocks
  in.
- **`(.)` is polymorphic**, exactly as its proof requires: it composes with
  any object on either side without being declared at all, since `(-> a .)
  ≡ a` and `(-> . a) ≡ a` hold for every `a`, not merely a declared one.

## The other resource: `src/borrow.rs`

A category answers "does this composition make sense." It says nothing
about **size** — how many words, how much fan-in, one prompt's `INPUT:`
section actually receives, which is what turns directly into tokens and
cost. Nothing in the interpreter bounds this statically; `RuntimeLimits`
(`model_calls`, `macro_expansions`, module imports) only bounds it at run
time, after the model has already been asked. `src/borrow.rs`'s
[`check_budget`] moves a piece of that earlier: given a [`Budget`] (a word
ceiling per prompt, a branch-fan-in ceiling per `[]`), it walks a program's
static shape and reports every site that would exceed it, before anything
runs.

This is named for what it is doing, not for a literal transplant of Rust's
borrow checker — Rebis has no aliasing problem for one to find. `[]`
branches are already proven isolated (`docs/ALGEBRA.md`), so there is no
live-reference conflict this module needs to catch; what it tracks instead
is the one un-bounded resource Rebis actually has: how much text a written
program's own shape can pile into one place. "Borrowing," here, is a
program borrowing against a token budget, and the checker is exactly as
conservative as `category`'s: a macro call whose body is not visible
contributes an unknown, never a guessed number, and an unbounded `Budget`
reports nothing at all.

```rebis
(+ "Answer in one word only."
   (["merge these findings"] finding-a finding-b finding-c finding-d))
```

`check_budget` sums the four branches' literal word counts (when they are
themselves literal, or otherwise stops honestly at "unknown"), adds the
active framing's words, and reports the mediator's fan-in against whatever
`Budget` a caller supplies — the same shape of check `kaos-core::cost`
already does for firing *counts*, extended here to context *size*, and
moved into the language itself rather than staying a downstream tool's
concern.

## What neither module does

Neither changes what a program does. `typecheck` and `check_budget` are
both pure functions from `&Expr` to a list of diagnostics; nothing about
`orchestrate`, `run_flow`, `run_square`, or any other runtime path was
touched to build either one, and a program that never calls them behaves
exactly as it did before they existed. This is the same guarantee
`docs/ALGEBRA.md`'s properties themselves rest on: proven against the real
interpreter, not layered in front of a different one.
