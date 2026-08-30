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
| `(Coproduct (* X A) (* Y B))` | `Coproduct([("X",A),("Y",B)])` | `X A + Y B` | an n-ary tagged sum — see "## Coproducts and exhaustiveness," below |
| `(var A)` | `Var(id)` | `?a` | an explicit, universally quantified type variable — see "## Generics," below |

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

**"Knowable" is honest about what a composition through an undeclared
stage actually tells you.** A chain's domain is its first stage's; its
codomain is its last stage's — but when the last stage is undeclared (an
effort wrapper, a log line, anything a caller chose not to type), the
codomain is genuinely unknown, not silently equal to whatever an earlier,
declared stage happened to answer. `(-> (known-stage) (undeclared-wrapper
...))` infers as `None` as a whole, even though `known-stage` has a real
signature — attributing its codomain to the entire chain would let a
macro that routes its real answer through one untyped wrapper be reported
as failing to deliver a promise it never had the chance to break, since
the wrapper's own transformation was silently assumed to be the identity.
See `a_declared_macros_own_promise_is_not_falsely_broken_by_an_undeclared_wrapper`.

A `[]` square with a declared mediator has its own output type too, not
only its branches: `infer` resolves the mediator's declared signature (the
same lookup `check_square` uses to check the branches) and reports the
square as an object of that signature's `(domain, codomain)` — so a `->`
placed right after a `[]` gets the same boundary check any other two
stages get, rather than treating the square's own answer as unknowable.
See `a_squares_declared_codomain_is_checked_against_the_next_stage`.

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
- **Objects are checked by unification, not raw equality — but generics
  stay opt-in and let-bound.** Two concrete objects still have to agree
  exactly, structurally, the same as always; `(var Name)` and inference for
  undeclared macros (see "## Generics," below) add unification variables
  underneath that equality, not a general type language on top of it. There
  is still no subtyping, no higher-kinded polymorphism, and no dependent
  typing — a variable is generalized only where a caller wrote `_` or
  `(var ...)` by hand, never inferred as a sweeping default.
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
| `(Coproduct (* X A) (* Y B))` | `X A + Y B` | a tagged categorical sum |
| `(var A)` | `?a` | a universally quantified type variable, generalized at the declaration and freshly instantiated at every use |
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

## Generics: `(var Name)`, explicit and inferred

`(var A)` writes an explicit, universally quantified type variable into a
declaration — an ordinary call, read specially only where a `_`
declaration's domain or codomain is being parsed, so this needed no grammar
change at all. Two uses of `(var A)` *inside the same declaration* name the
same variable; a different declaration's `(var A)` is unrelated, even if it
reuses the letter:

```rebis
(_ echo (var A) (var A))
(~ echo (x) x)
```

`echo` consumes and answers the same object, whatever it is — and because
it is *declared*, every reference to it is checked against a **fresh
instantiation** of its variable, not the same one shared everywhere. Two
compositions elsewhere in the same program can use `echo` at two different
concrete objects without either use interfering with the other:

```rebis
(-> (produce-number 1) (echo))   ; binds A to Number, here
(-> (produce-report 1) (echo))   ; binds A to Report, here — unrelated
```

This is ordinary let-polymorphism (Hindley–Milner's own discipline, not
unrestricted polymorphism): a variable is generalized once, at the
declaration, and instantiated fresh at every use — never left free inside
a body, and never inferred as a default for a plain, non-generic
declaration. See `src/category.rs`'s
`a_generic_declaration_is_reused_at_two_different_concrete_types` and
`a_generic_declaration_still_catches_a_genuine_mismatch` (a shared variable
still enforces a real constraint — `echo`'s domain and codomain are the
*same* object, so composing its answer into something that expects a
different one is still caught).

**An undeclared `~` macro is inferred, not merely skipped.** Before this
session, a macro with no `_` line was entirely invisible to the checker.
Now it gets a *provisional* signature — a fresh variable for what it
answers, solved by checking its own body the same way a declared macro's
body is checked against its promise, plus a fresh variable for what it
consumes when it has exactly one parameter. Composition sites elsewhere
that use it see whatever got solved:

```rebis
(_ g Verdict Report)
(~ f (x) (g x))     ; f is never declared — inferred as Verdict -> Report
(~ g (x) "g")

(_ h Report Summary)
(~ h (x) "h")
(-> (f 1) (h 2))     ; checked, using f's INFERRED signature
```

This inferred signature is **monomorphic across the whole program** — one
shared, best-effort type, not a fresh instantiation per use. That is the
deliberate line between "checked at all" (free, automatic) and "reusable
generically at different concrete types" (write the `_` line): an
undeclared macro used at two genuinely different types in two different
places has its variable bound by the *first* use encountered, and a second,
incompatible use is reported as a real mismatch — see
`an_inferred_macros_type_is_shared_monomorphically_across_the_program`.
Promoting a macro from inferred to declared (adding a plain `_` line, or a
`(var ...)`-generic one) is what turns that shared binding into a per-use
fresh one.

Inference is also single-pass and definition-order sensitive: it does not
build a dependency graph or iterate to a fixed point, so a macro used in a
composition *before* its own `~` definition is reached may have its
variables bound from that first use rather than from its body. Define a
macro before using it in a composition for the most useful diagnostics —
the same practical advice ordinary unification-based inference always
comes with when it isn't given a dependency order to solve in.

**A plain call's single argument is now checked, too.** Previously,
`domain` was only ever consulted through composition (`->`/`<-`, a `[]`
mediator's branches, a `%` conditional's own agreement) — an ordinary call
`(f x)` was never checked against `f`'s declared domain at all. It now is,
for the one unambiguous shape: exactly one argument, whose own type is
itself knowable:

```rebis
(_ f Number Verdict)
(_ produce X Report)
(f (produce 1))    ; produce answers Report, f wants Number — refused
```

Calls with zero or more than one argument stay unchecked positionally, on
purpose — `domain` names what a macro consumes via composition, not a
per-parameter shape, and guessing which of several arguments that would be
is exactly the guess this module has always refused to make. See
`a_plain_call_with_one_argument_is_now_checked_against_the_declared_domain`
and `a_call_with_zero_or_several_arguments_is_not_checked_positionally`.

## Coproducts and exhaustiveness

`(Coproduct (* Tag1 A1) (* Tag2 A2) ...)` declares an n-ary tagged sum — the
dual of `[]`'s product, generalized past `%`'s own built-in binary case. A
macro declared over a coproduct domain, whose (normalized) body is itself a
`%`-tree — nested conditionals, since Rebis has no other case-analysis form
— is checked for **exhaustiveness**: exactly one leaf branch per declared
variant, in the same order they were declared.

```rebis
(_ dispatch (Coproduct (* Click A) (* Key B) (* Resize C)) Reply)
(~ dispatch (e)
  (% (is-click)
     (handle-click 1)
     (% (is-key) (handle-key 1) (handle-resize 1))))
```

Three variants, three leaves — checked. Drop the `Resize` handling and the
tree only has two leaves; `typecheck` refuses the run, naming the declared
variant count against the leaf count it actually found. See
`a_coproduct_domain_reports_an_inexhaustive_dispatch`.

**This is an arity-and-agreement check, not a name-correlated pattern
match.** `%`'s own condition is a bare boolean — it carries no tag
information this checker could use to prove *specifically* that a given
leaf handles the `Resize` case rather than, say, `Key` written twice by
mistake. Leaves are matched to variants purely by position, left to right
through the nesting. Every leaf's own answer is still required to agree
with every other leaf's (the ordinary, pre-existing `%` case-agreement
check, applied recursively down the whole tree) and with the macro's own
declared codomain (the ordinary "body vs. its own promise" check every
declared macro already gets) — so codomain mismatches are still caught, just
by the checks that already existed, not by a second, redundant one. Real
name-correlated exhaustiveness (matching a specific leaf to a specific tag)
would need Rebis to grow actual pattern-matching syntax over a coproduct's
tags — a larger, separate language change, out of scope here.

## A fourth operand: `(_ f A B MAX)`

A declaration may name one more thing about `f`, orthogonal to its shape:
how long its own answer is allowed to be, in characters.

```rebis
(_ headline Report Summary 80)
(~ headline (r) (-> r "Write a one-line headline."))
(headline "Q3 numbers came in ahead of plan across every region.")
```

`typecheck` cannot enforce this the way it enforces domain/codomain — a
composition's shape is known before anything runs, but an answer's length
is not knowable until the answer exists. So this is the one part of the
`_` system checked at *run* time rather than parse time: once `headline`'s
call resolves to a value, `Engine::run_node` compares its length (in
characters, the free and exact `[length]` reading, not a token estimate)
against `80`. Within budget, nothing changes. Over budget, `headline`'s
answer becomes nothing — the same "declined" reading an unbound `=` value
already gets — and `RuntimeDiagnostic::OverBudget` names the macro, the
declared ceiling, and the actual length.

**Declined, never truncated.** This module refuses to guess at what a
caller did not ask for — `[round]` never picks a precision nobody named,
`check_square` never guesses which factor an unrecognized shape was meant
to be, and cutting a model's own words at an arbitrary character is
exactly that kind of guess, made worse by how naturally it lands mid-word
or mid-token. A caller who wants a *shorter* answer instead of a *declined*
one reaches for `std-bounded` (`std/assurance.rebis`, next section)
explicitly, which revises in the caller's own words rather than mutilating
the model's.

**Only ever additive to the fourth operand.** A `(_ f A B)` declaration —
three operands, no budget — is never budget-checked; nothing about
existing programs changes. A fourth operand that is not a bare unsigned
integer is left undeclared entirely, the same conservatism `check_square`
already applies to a mediator declared over a non-product domain: an
unrecognized shape is never guessed at, only skipped.

`crate::category::signatures(program)` exposes every declared `Signature`
(including `max_chars`) to a host that wants to enforce or inspect the
same budgets outside `orchestrate` — `run_orchestration` itself is just
its first, built-in caller.

## Bounding an answer without declaring a type: `std-bounded`

A caller who wants a length ceiling without committing to `_`'s
composition checking at all has a second, standard-library route:
`std-bounded`/`std-bounded-retry` (`std/assurance.rebis`). Where `(_ f A B
MAX)` *declines* an over-budget answer, `std-bounded` *retries* — a
caller-supplied `reviser` gets the over-budget draft as `INPUT` and
returns a shorter attempt, checked again with the same free `[length]`
comparison, until one actually fits:

```rebis
(# std/assurance)
(~ draft () "Write a product announcement.")
(~ shorten (text) (-> text "Rewrite this to fit the limit, keeping the meaning."))
(std-bounded draft shorten 280)
```

No interpreter changes were needed for this — it is ordinary Rebis, a
`%` gate over a `[length]` comparison recursing through itself, the same
shape every other unbounded library recursion (`std-repair-until`,
`std/linear`'s `std-power-of`) already relies on the runtime's
`macro_expansions` limit to bound. Pick `_`'s `MAX` when an answer that
cannot be shortened should refuse rather than loop; pick `std-bounded`
when a caller-supplied revision is an acceptable, even expected, part of
reaching a valid answer.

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

## A third static reader: `src/guard.rs`

A category answers "does this composition make sense" and a budget answers
"is this too big." Neither says anything about **risk** — specifically, the
one place Rebis lets a model's own words become executable structure: `><`.
`docs/AGENT_GUIDE.md` already says what to do about it in prose ("bound it
with a lazy gate, imaginary space, expansion budget, supervisor port, or
invariant"); `src/guard.rs`'s [`check_generation_guards`] makes three of
those five checkable rather than merely written down — a `%` gate (lazy: the
branch never even fires unless chosen), a `{}` imaginary space (bounded: a
bad generation's blast radius is contained to the space), and an `@`
invariant (checked: every arrow the generation's output might route through
is verified). An expansion budget and a supervisor port are runtime concepts
with no shape in the parse tree, so this module does not claim to check
them — only what a static reader can actually see.

```rebis
(% "is the plan settled?"
   (>< "write the next step as a program")
   "not yet")
```

Guarded: the generation only fires if the gate selects that branch. Remove
the `%` and call `><` bare at the top level, and `check_generation_guards`
reports it — the same diagnostic `kaos rebis check`'s `guards` line prints.

**Purely advisory, like `check_budget`, not enforced like `typecheck`.** An
unguarded `><` is a real risk, not a broken promise the way a type mismatch
is — a caller may have already bounded it some other way (an expansion
limit, a supervisor inlet) this module cannot see, and refusing to run on a
static heuristic alone would be exactly the false confidence `docs/SPEC.md`'s
"Scope discipline" warns against building. `check_generation_guards` is
never called from `run_orchestration`; a program with an unguarded `><` runs
exactly as it always did unless a host chooses to call this and act on it.

## What each module changes about a running program

`check_budget` (`src/borrow.rs`) and `check_generation_guards`
(`src/guard.rs`) change nothing: both are pure functions from `&Expr` to a
list of diagnostics, called or not, entirely outside `orchestrate`'s own
path. A program that never calls either behaves exactly as it did before
they existed.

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

`(_ f A B MAX)`'s runtime half touches one more place, deliberately
small: `Engine::run_node` reads `f`'s declared `max_chars` (if any) off
the same signature map `typecheck` already built, once, before `Engine`
is constructed, and compares it against the actual answer after a call
resolves. A program with no fourth operand anywhere is unaffected — the
comparison is only ever made when a signature declares one.
