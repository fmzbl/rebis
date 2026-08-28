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
**objects** that a macro can be declared against, and a checker,
[`typecheck`], that walks a parsed program and reports every `->`/`<-`
composition or `[]` product whose declared objects do not line up.

```rebis
(_ classify Incident Severity)
(_ triage Severity Plan)
(~ classify (report) (-> report "What severity is this?"))
(~ triage () "What is the response plan?")

(-> (classify "disk full on db-3") (triage))
```

`classify : Incident -> Severity` and `triage : Severity -> Plan` compose
cleanly — `typecheck` reports nothing, and `orchestrate` runs the program
normally. Swap `triage`'s declared domain to `Plan` by mistake and
`orchestrate` **refuses to run the program at all**: no engine is
constructed, nothing fires, and `Orchestration::diagnostics` carries exactly
one `RuntimeDiagnostic::TypeMismatch`, naming both sides, in place of any
output. This is enforcement, not advice — a program that opted into `_`
declarations is held to them.

### Objects are Rebis expressions, recursively

An object is not a flat tag — [`Object`] is a real recursive enum, and a
`_` declaration's domain/codomain slot is read as an actual, arbitrarily
nested Rebis expression, reusing the language's own operators rather than
inventing a parallel type grammar:

| Written | `Object` | Notation | Meaning |
|---|---|---|---|
| `A` | `Named("A")` | `A` | a plain object — the leaf case |
| `(-> A B)` | `Arrow(A, B)` | `A → B` | the type of a **morphism itself**, from `A` to `B` — for a macro parameter or answer that IS a macro, not a value |
| `(<- B A)` | `Arrow(A, B)` | `A → B` | the same, `<-`'s own dual reading (`docs/ALGEBRA.md`) |
| `([Tag] A B)` | `Product("Tag", [A, B])` | `Tag⟨A, B⟩` | a tagged product — `[]`'s own shape, reused: a mediator declared this way is checked branch-by-branch against `A`, `B` |
| `(* Tag A)` | `Tagged("Tag", A)` | `Tag A` | `A`, marked by `Tag` — `*`'s "corrected belief" reading, reused for "this object, qualified" |

The "Notation" column is what a diagnostic actually prints (`Object`'s
[`fmt::Display`]) — see "## Notation," below, for why and for the full
correspondence, including `^`'s reading, which is not part of the object
grammar but is part of the same picture. [`Object::to_rebis`] renders the
same value back as the literal, parseable source in the "Written" column,
for a message that needs to show what to *type* rather than what a shape
*means*.

These compose freely, so a signature can describe something genuinely
complex in one line:

```rebis
(_ route
   (-> Incident ([Escalation] Severity Owner))
   Plan)
```

`route`'s domain is itself a function type: `route` does not take an
`Incident` directly, it takes a *worker* — a morphism — that turns an
`Incident` into a tagged `Severity`/`Owner` pair. `Object` derives
`PartialEq`, so two objects match only when their *entire* nested shape
matches — `([Escalation] Severity Owner)` and `([Bundle] Severity Owner)`
are different objects even though their factors agree, exactly as two
differently-named leaf objects would be; a tag is part of the type, not
decoration on it. See `src/category.rs`'s
`a_deeply_nested_type_expression_is_read_correctly` and its neighboring
tests for more worked cases, and `examples/typed-review.rebis` for a full
program built on a tagged product.

A tagged-product mediator that actually synthesizes an answer (rather than
judging deterministically between branches unchanged) must be written as a
call — `[(synthesize)]`, not `[synthesize]` — since a bare symbol mediator
is always `run_square`'s free, deterministic judge and never dispatches to
a macro at all. `typecheck` reads a declared product signature the same way
regardless of which shape the mediator was written in.

`typecheck` also checks a declared macro against its own promise, not only
against its call sites: given `(_ f A B)` and `(~ f (x) body)`, if
`body`'s own inferred type is knowable, its codomain must actually be `B`.
A macro declared to answer `Verdict` whose body structurally composes
through to something declared `Report` is reported at the definition, the
same way a bad call site is — a definition that cannot deliver what it
promised is exactly as real a mismatch.

**Design constraints, deliberately narrow:**

- **Opt-in, but enforced once opted into.** A program with no `_`
  declarations is checked (cheaply — `typecheck` is a pure read of `expr`,
  no model calls of its own), finds nothing, and runs exactly as it always
  did; this costs an untyped program nothing. A program that *does* declare
  types is held to them: `run_orchestration` — the single choke point every
  public `orchestrate*` entry point funnels through — calls `typecheck`
  first, and a non-empty result refuses the run outright rather than
  reporting the mismatch alongside a partial answer. This is the same
  "measure before you spend" discipline `RuntimeLimits` already gives
  budgets, extended to types, and it is still additive in the sense
  `docs/SPEC.md`'s "Scope discipline" asks for: nothing is restricted for a
  shape a program did not opt into by declaring it.
- **No grammar change.** `(_ f A B)` is an ordinary `Expr::Call` —
  `typecheck` reads it directly out of the same parsed tree `orchestrate`
  already builds. `_` is reserved the same way `operate` and `.` already
  are (`parse_function`/`parse_bind` refuse to define or bind it), and
  `expand_call` expands a literal `(_ ...)` left inside a program that
  *does* pass its check to the free identity — costing, firing, and
  reporting nothing on the way to the answer that already checked out — so
  a declaration left in place is genuinely inert at run time, never a
  second source of behavior beyond the refusal check itself.
- **Objects are names, not a type language.** No variables, no generics,
  no inference — checked by structural equality over the whole nested
  `Object` (see below), which is already enough to catch the actual failure
  mode (a macro's output threaded into a stage built for a different kind
  of thing entirely) without building unification, variables, or generics a
  model-answer-typed language has no real use for.
- **Products, for `[]`.** `(_ merge ([Pair] A B) C)` declares `merge : (A ×
  B) -> C`, tagged `Pair`; a `[]` square whose mediator is declared this way
  is checked branch-by-branch, in source order, against the corresponding
  factor — the same order `run_square` already labels branches' `RESULT n`
  blocks in.
- **`(.)` is polymorphic**, exactly as its proof requires: it composes with
  any object on either side without being declared at all, since `(-> a .)
  ≡ a` and `(-> . a) ≡ a` hold for every `a`, not merely a declared one.

## Notation

Rebis's own grammar is deliberately, entirely ASCII — no glyph in the
language needs a keyboard layout wider than the one every terminal already
has. The type checker's diagnostics are the one place this document departs
from that on purpose: `Object`'s [`fmt::Display`] renders real
category-theory notation, because a person reading *why* a program was
refused is reading mathematics, not writing source, and the standard
symbols say it more directly than another ASCII rendering of the same
shape would. This is a deliberate choice for this checker specifically —
not a claim that Rebis's source syntax should look any different, and not
a change to it: `(-> A B)` is still exactly how a caller *writes* the type,
in the same ASCII the rest of the language uses.

| Rebis source | Notation | Read as |
|---|---|---|
| `(-> A B)` | `A → B` | the type of a morphism from `A` to `B` |
| `(<- B A)` | `A → B` | the same object, `<-`'s dual spelling |
| `([Tag] A B)` | `Tag⟨A, B⟩` | a tagged categorical product |
| `(* Tag A)` | `Tag A` | `A` under a unary type-level marker (prefix application, as in `Maybe A`) |
| `A → B → C` | — | reads right-associatively, the standard convention: `A → (B → C)`. A domain that is itself an arrow (a genuinely higher-order parameter) is the one case that needs its own parentheses to say so, and `Display` adds them automatically: `(A → B) → C`. |
| `^` (not an `Object` constructor) | `†` | not part of a signature's type grammar, but part of the same picture: `^` is a proven dagger over the whole language (`docs/ALGEBRA.md`, "`^` as a dagger," above) |

Every diagnostic follows a Rust-compiler-shaped pattern — what was
expected, what was actually found, and a one-line hint pointing back here —
rather than a single flat sentence:

```
type mismatch in `->`: expected `Report` (what the next stage consumes),
found `Verdict` (what the producer answers) — hint: the two sides of a
composition must name the same object; declare a matching signature, or
route through a stage that converts one into the other (docs/CATEGORY.md)
```

`kaos rebis check --help` (or `-h`) prints a condensed version of this
table and a worked example from the terminal, for a reader who has the
binary but not this file open.

### A hypercomplex signature

Every constructor nested inside every other one, twice over, in a single
declaration — `src/category.rs`'s own
`a_hypercomplex_signature_parses_and_a_matching_call_typechecks` and
`a_mismatch_five_levels_deep_inside_a_hypercomplex_signature_is_still_caught`:

```rebis
(_ arbitrate
   ([Panel]
     (-> Evidence (* PeerReviewed ([Finding] Claim Confidence)))
     (-> Evidence (* PeerReviewed ([Finding] Claim Confidence)))
     (* Certified ([Verdict] Ruling Rationale)))
   (* Notarized ([Receipt] Signature Timestamp)))
```

In notation: `arbitrate : Panel⟨(Evidence → PeerReviewed
Finding⟨Claim, Confidence⟩), (Evidence → PeerReviewed
Finding⟨Claim, Confidence⟩), Certified Verdict⟨Ruling, Rationale⟩⟩ →
Notarized Receipt⟨Signature, Timestamp⟩`.

`arbitrate`'s domain is a `Panel`-tagged product of three factors: two
identical *morphisms* (not values — a reviewer worker, passed by name,
unapplied, exactly the way `(-> Incident (...))`'s domain earlier in this
document is itself a function type) from `Evidence` to a
`PeerReviewed`-tagged `Finding` pair, and one already-produced
`Certified`-tagged `Verdict` pair. Calling it correctly means passing the
two reviewer macros bare, by name, and calling the third:

```rebis
([(arbitrate)] review review (pre-certify evidence))
```

Break the *second* reviewer's own declared answer three levels down —
`Confidence` to `Certainty` — and `typecheck` still finds exactly the one
factor that disagrees, buried inside an `Arrow` inside a `Tagged` inside
the declared domain's own `Product`: nothing about the signature being
large hides the leaf that does not match.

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
conservative as `_`'s: a macro call whose body is not visible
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

## What each module changes about a running program

`check_budget` (`src/borrow.rs`) changes nothing: it is a pure function
from `&Expr` to a list of diagnostics, called or not, entirely outside
`orchestrate`'s own path. A program that never calls it behaves exactly as
it did before `check_budget` existed.

`typecheck` (`src/category.rs`) is different, and deliberately so: it is
wired into `run_orchestration` itself, the one function every public
`orchestrate*` entry point funnels through, and gates whether the program
runs at all. The change this required was small and singular — one call to
`typecheck` at the top of `run_orchestration`, one new
`RuntimeDiagnostic::TypeMismatch` variant, one early return that never
constructs an `Engine` — but it is a real change to `orchestrate`'s
behavior, not merely an addition beside it. What did **not** change:
`run_flow`, `run_square`, and every other function an engine actually runs
with are untouched, and a program with no `_` declarations takes the exact
same path through `run_orchestration` it always did, since `typecheck`
reports nothing for one. `docs/ALGEBRA.md`'s properties themselves are
still proven against that same, unmodified interpreter core.
