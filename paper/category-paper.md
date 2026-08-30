# Rebis's Category-Theoretic Type System: Objects, Composition, and Enforcement

## Abstract

Rebis is an S-expression language whose primitive effect is a language-model
call; `docs/ALGEBRA.md` proves five algebraic properties of its operators
against the real interpreter rather than asserting them from reading source.
One property, read together with the language's own composition operator,
states a category: `->` is associative and has a two-sided identity, `<-` is
the same category read in the opposite direction, `[]` resembles a product's
introduction, `%` is a coproduct's case analysis, and `^` is a dagger. This
paper describes the type system built directly on that structure —
`src/category.rs` — and the companion context-budget checker beside it —
`src/borrow.rs`. The central design claim
is narrow and checked, not aspirational: a type is not a new grammar bolted
onto the language, but an ordinary Rebis expression, built recursively from
the operators the language already has (`->`, `[]`, `*`), read in a position
where the interpreter would otherwise just run it. The checker this produces
is opt-in — an untyped program pays nothing and is never flagged — but
enforced once a program opts in: `run_orchestration`, the single choke point
every public `orchestrate*` entry point funnels through, refuses to run a
program whose own declared types disagree, before a single model call is
made. A declaration may also carry one fact `typecheck` cannot check in
advance — a character ceiling on the macro's own answer — enforced instead
at the one later point it becomes knowable, once an answer exists. The
paper states what is proven, what is a design choice, and what this
checker deliberately does not attempt.

## 1. Motivation and scope

Rebis's values are text — a model's answers — and its forms describe how
those answers flow, converge, and are judged. Nothing in the interpreter
distinguishes a `Number` flowing through an arrow from a `Verdict`; both are
strings, checked at compile time by nothing and at run time only insofar as
`RuntimeLimits` bounds how many times anything may fire. This is a deliberate
property of the language, not an oversight — Rebis has no numerals or
variadic parameters either, and `docs/SPEC.md`'s "Scope discipline" declines
to build machinery for a shape nothing concrete needs yet.

What changed is that `->` itself changed. Before the rewrite this paper's
companion, `docs/ALGEBRA.md`, documents, `run_flow` routed `answers_since` a
shared start — everything a producer's entire subgraph had fired, not merely
its own top-level answer — which made `->` provably *not* associative and
left it with no identity. Composition without associativity or an identity
is not a category; it is merely a operator that happens to chain. Once
`run_flow` was rewritten to route `produced.text()` — the producer's own
answer, and nothing fired before it — `->` became associative with `(.)` as
a genuine two-sided identity, proven in `tests/conformance.rs` against the
real interpreter (`arrow_composition_is_associative`,
`arrow_has_a_real_identity`). A category with unnamed objects checks
nothing: "every program composes with every other program" is true and
useless. The type system in this paper is what became possible, and what
was built, once that stopped being true.

This paper does not claim to bring general-purpose static typing to Rebis.
There is no unification, no type variables, no inference beyond the direct
structural reading a declaration already gives, and no attempt to type
untyped programs by guessing. The scope is exactly: let a caller who wants
to promise something about a macro's shape write that promise down, in the
language's own syntax, and have every place that promise is used checked
against it, with a refusal — not a warning — when it is broken.

## 2. Rebis as a category

Restated from `docs/CATEGORY.md`, with the proofs it cites:

- **Objects.** Every Rebis program, or sub-program, a `->` can route into or
  out of.
- **Morphisms.** `->`, from whatever a program's producer answers to
  whatever its consumer receives.
- **Identity.** `(.)`. `run_identity`'s entire body is `output:
  input.map(...)` — it fires nothing and answers with exactly its input,
  `None` included, not coerced to an empty string. `(-> a .) ≡ a` and
  `(-> . a) ≡ a` for every `a` (`arrow_has_a_real_identity`).
- **Composition.** `run_flow` routes `produced.text()` — a producer's own
  top-level answer, never `answers_since` some earlier start. This is what
  makes `(-> (-> a b) c) ≡ (-> a (-> b c))` (`arrow_composition_is_associative`):
  neither grouping can see further back than the stage immediately before
  it, so both hand the final stage exactly `b`'s answer.

Associative composition with a two-sided identity is the whole of a
category's axioms. `<-` is not a second category beside this one: `(<- a b)
≡ (-> b a)` exactly (`backflow_is_forward_with_its_operands_swapped`), the
identical computation under swapped argument order, so `<-` is `->`'s own
arrow read in the opposite category, `Rebis^op`. `std/category.rebis` names
this vocabulary for a reader arriving from it rather than from the source —
`std-opposite` for `<-`, `std-dagger` for `^` below, `std-case` for `%` once
§4 gives it a real check to name, and `std-bimap`, a product's own functor
action (mapping a *different* morphism over each factor of a `[]`-built
pair, rather than the same worker over both) — without re-defining any of
the language forms themselves.

Three further structures are noted, honestly bounded:

- `[]` **resembles a product's introduction.** Given branches typed `A` and
  `B` and a mediator `m : (A × B) -> C`, the square as a whole behaves as a
  morphism `(A × B) -> C`, and `[]`'s branches are proven "semantically
  unordered and mutually isolated" (`run_square`'s own comment, formalized in
  `docs/ALGEBRA.md`) — each branch reads its own snapshot of the record, so
  no branch can observe another's state, which is the independence a
  product's factors are supposed to have. This paper does not claim `[]` has
  been proven a product in the strict sense, which needs a uniqueness
  property (every other candidate morphism into `A` and `B` factors uniquely
  through `m`) that nothing here checks; "resembles a product closely enough
  to type-check as one" is the claim `src/category.rs` actually relies on.
- `%` **is a coproduct's case analysis — the exact dual.** `(% condition
  when-yes when-no)` runs exactly one of its two branches, lazily; a
  product's branches are independent and both run, a coproduct's cases are
  mutually exclusive and only one runs, which is precisely `%`'s own
  semantics with no adjustment needed. The universal property a coproduct's
  elimination form must satisfy is that every case agrees on what it hands
  to whatever consumes the result — `[A + B, C]`'s two injections both
  target the same `C` — and `src/category.rs`'s `branch_agreement` (§4,
  item 3) checks exactly that: both cases, when both are declared, must
  answer the same object, and must consume the same object, since which one
  actually runs is chosen only at evaluation time and a caller downstream is
  written against one promise, not two. The same honest bound as `[]`
  applies: this is not a proof of the coproduct's full universal property
  (no uniqueness check over candidate morphisms), only that `%` type-checks
  as one closely enough to catch a real disagreement between its cases.
- `^` **is a dagger.** `invert_syntax` is a proven involution — `^(^(E)) =
  E` — that exchanges every arrow's orientation while leaving everything
  without one fixed. A dagger category is a category equipped with a
  contravariant, involutive functor over its morphisms; `^` already is one.
  `^` is not part of the type grammar below — it operates on programs, not
  on declared objects — but it is part of the same structural picture, and
  its own real-notation reading, `†`, is used consistently with the rest.

## 3. Objects: a type is a Rebis expression

An object — `src/category.rs`'s `Object` — is a real recursive enum, not a
flat string tag, and a `(_ f DOMAIN CODOMAIN)` declaration's domain and
codomain slots are each read as an ordinary, arbitrarily nested Rebis
expression:

```rust
pub enum Object {
    Named(String),
    Arrow(Box<Object>, Box<Object>),
    Product(String, Vec<Object>),
    Tagged(String, Box<Object>),
}
```

| Written | Reads as | Meaning |
|---|---|---|
| `A` | `Object::Named("A")` | a plain object — the leaf case |
| `(-> A B)` | `Object::Arrow(A, B)` | the type of a **morphism itself**, from `A` to `B` — a macro passed by name, unapplied, not a value it has produced |
| `(<- B A)` | `Object::Arrow(A, B)` | the same object, `<-`'s dual reading |
| `([Tag] A B)` | `Object::Product("Tag", [A, B])` | a tagged product — `[]`'s own product shape (§2), reused as a type |
| `(* Tag A)` | `Object::Tagged("Tag", A)` | `A`, marked by `Tag` — `*`'s "correct what the record believes" reading, reused for "this object, qualified" |

These compose freely. A declaration is not limited to naming two leaves:

```rebis
(_ route
   (-> Incident ([Escalation] Severity Owner))
   Plan)
```

`route` does not take an `Incident` directly — its domain is itself a
function type, so `route` takes a *worker*, a morphism, that turns an
`Incident` into a tagged pair of `Severity` and `Owner`. `Object` derives
structural equality, so two objects match only when their entire nested
shape agrees: `([Escalation] Severity Owner)` and `([Bundle] Severity
Owner)` are different objects even though their factors agree, exactly as
two differently-named leaves would be. A tag is part of the type, not
decoration on it.

Reading a declaration is total on the shapes above and partial elsewhere:
`parse_object` returns `None` for any expression it does not recognize as a
type (a prompt, an ordinary call, a bare `%` gate, ...), and the enclosing
declaration is then simply not recorded — the same tolerance an
unrecognized `[]` mediator name already gets elsewhere in the interpreter.
This checker only ever adds information; it never refuses a program for a
shape it did not ask this module to understand.

### 3.1 A worked example with every constructor

Every constructor nested inside every other one, twice over, in one
declaration:

```rebis
(_ arbitrate
   ([Panel]
     (-> Evidence (* PeerReviewed ([Finding] Claim Confidence)))
     (-> Evidence (* PeerReviewed ([Finding] Claim Confidence)))
     (* Certified ([Verdict] Ruling Rationale)))
   (* Notarized ([Receipt] Signature Timestamp)))
```

In notation (§5): `arbitrate : Panel⟨(Evidence → PeerReviewed
Finding⟨Claim, Confidence⟩), (Evidence → PeerReviewed
Finding⟨Claim, Confidence⟩), Certified Verdict⟨Ruling, Rationale⟩⟩ →
Notarized Receipt⟨Signature, Timestamp⟩`.

`arbitrate`'s domain is a `Panel`-tagged product of three factors: two
identical *morphisms* — reviewer workers, passed bare, by name, unapplied —
from `Evidence` to a `PeerReviewed`-tagged `Finding` pair, and one
already-produced `Certified`-tagged `Verdict` pair. Calling it correctly
means passing the two reviewer macros by name and calling the third:

```rebis
([(arbitrate)] review review (pre-certify evidence))
```

`[(synthesize)]`, not `[synthesize]`: a bare symbol mediator is always
`run_square`'s free, deterministic judge and never dispatches to a macro at
all, so a mediator that actually synthesizes an answer — rather than
choosing unchanged between its branches — is written as a call. `typecheck`
reads a declared product signature the same way regardless of which shape
the mediator was written in (`src/category.rs`'s
`a_call_headed_mediator_is_checked_the_same_way_a_symbol_mediator_is`).

Change the *second* reviewer's own declared answer three levels down —
`Confidence` to `Certainty` — and `typecheck` still finds exactly the one
factor that disagrees, buried inside an `Arrow` inside a `Tagged` inside the
declared domain's own `Product`
(`a_mismatch_five_levels_deep_inside_a_hypercomplex_signature_is_still_caught`).
Nothing about a signature being large hides the leaf that does not match,
because the check is structural equality over the whole nested value, not a
heuristic over its surface.

## 4. The checker

`typecheck : &Expr -> Vec<CategoryDiagnostic>` walks a parsed program twice:
once to collect every `(_ f DOMAIN CODOMAIN)` declaration into a table keyed
by `f`'s name (a later declaration for the same name shadows an earlier one,
the same rule `~` definitions already follow), and once to check every
composition it can find against that table.

Four shapes are checked:

1. **Sequential composition**, `(-> a b)` (and `(<- b a)`, its dual, checked
   the same way with operands pre-swapped): the object `a` answers with must
   equal the object `b` consumes. `(.)` — written `(.)`, or already
   normalized to `Expr::Identity` — is polymorphic on both sides, exactly as
   its proof requires: `(-> a .) ≡ a` and `(-> . a) ≡ a` hold for every `a`,
   not merely a declared one, so an identity composes with anything without
   itself being declared.
2. **Product composition**, `[]`: a mediator whose declared domain is a
   `Product` is checked branch-by-branch, in source order, against the
   corresponding factor — the same order `run_square` already labels
   branches' `RESULT n` blocks in. A mediator declared over a different
   arity than it was actually given branches is reported before any
   branch's own type is examined. The square as a whole also carries a
   type of its own, for whatever composes it further: when the mediator
   has a declared signature, the square's inferred type is that
   signature's `(domain, codomain)`, so a `->` placed immediately after a
   `[]` is checked against what the mediator actually promised, the same
   as any other two composed stages.
3. **Coproduct case analysis**, `%`: `(% condition when-yes when-no)`'s two
   branches, `branch_agreement`, are checked against EACH OTHER rather than
   against a declaration attached to `%` itself — there is no mediator to
   declare a domain against here, only two cases that must agree. Both
   branches are inferred; if both resolve to a concrete `(domain,
   codomain)` pair, the two codomains must match (what every case answers,
   since only one of them ever actually runs) and the two domains must match
   (what every case itself consumes). Either branch being the identity
   passes the other branch's type through unchanged, exactly as `compose`
   already treats an identity side; either branch being undeclared makes the
   whole conditional's type unknown, exactly as an undeclared side of a
   `->` does (item 4 below) — never silently adopting the declared branch's
   type as if the undeclared one had agreed with it.
4. **A definition against its own promise.** Given `(_ f A B)` and `(~ f
   (params) body)`, if `body`'s own inferred type is knowable, its codomain
   must actually be `B`. This is checked once per definition
   (`src/category.rs`'s `walk`, which recurses through a function body via
   the same `infer` used for call sites), so a macro declared to answer
   `Verdict` whose body structurally composes through to something declared
   `Report` is caught at the definition, the same way a bad call site would
   be — a definition that cannot deliver what it promised is exactly as
   real a mismatch. `body` is read through `crate::agents::normalize` first
   (§4.1): an ordinary macro definition's body is a *quoted* template, and
   inside a quote `(g x)` parses as a bare structural group of two symbols,
   not as `Expr::Call`, because nothing at parse time yet knows `g` names a
   macro — normalizing first is the same structural reading `expand_macro`
   already commits to the moment a call actually runs, applied one step
   earlier so the checker sees the same calls the evaluator will.

Item 3's honesty depends on one more rule, easy to get wrong: a
composition's domain is its first stage's and its codomain is its last
stage's, so when the LAST stage of a chain is undeclared, the chain's
codomain is genuinely unknown — not silently equal to whatever an
earlier, declared stage happened to answer. `compose` returns `None` for
the whole pair whenever either side is unknown, rather than falling back
to whichever side happened to be known. The earlier behavior did fall
back this way, and it produced a real false positive: `(_ f Built
Verdict)` with body `(-> (step) (wrap ...))`, where `step` is declared to
answer `Measurement` and `wrap` is an undeclared effort rung, was reported
as `f` failing to deliver `Verdict` — because the chain's inferred
codomain was silently taken to be `step`'s (`Measurement`), attributing
`wrap`'s entire, invisible transformation to the identity. A macro that
routes its real answer through one untyped wrapper — an ordinary, common
shape, not an edge case — was punished for a promise it never had the
chance to break.

A bare reference to a declared macro's own name — not calling it — types as
the macro's own signature, read as an `Arrow`: passing `review` (no
parentheses, no arguments) where a domain factor declares `(-> Evidence X)`
types `review` as that arrow, which is what lets §3.1's example check at
all. A `Call` to an undeclared name, a literal prompt, or any other
expression this module does not recognize types as `None` — genuinely
unknown, composing silently with everything, never a guessed answer dressed
as one.

### 4.1 Reading a quoted definition: normalizing before inferring

Item 4 above glosses over the one detail that made every declaration in
every real, multi-macro program invisible to this checker for as long as
`%`'s coproduct check did not exist to expose it, and is worth stating in
full. An ordinary Rebis macro is written as a *quoted* template:

```rebis
(~ h-guard (proven)
  '(= result ,proven
      (% (p-passed)
         result
         (h-heal result))))
```

Parsed literally, the quote's contents are DATA, not yet an executable
program: `(p-passed)` and `(h-heal result)` are each stored as
`Expr::Compose` — a bare structural group of symbols — not as `Expr::Call`,
because nothing at parse time yet knows `p-passed` names a macro rather than
a value about to be handed somewhere else. Whether a leading symbol in a
group means "call this" is not decided until the template is actually
applied, at which point `expand_macro` calls a purely structural pass,
`normalize`, that rewrites every `Compose` whose first item is a bare
`Symbol` into the `Call` it means.

`infer` (§4) matches on `Expr::Call` to look a name up in the declared-
signature table. Read against the *raw* parsed body, it therefore cannot see
`p-passed` or `h-heal` as calls at all — only as anonymous groups of
symbols — regardless of whether either has a declared signature.
`->`/`%`/`[]` themselves parse as real structural nodes even inside a quote
(they are language operators, not calls), so a chain's own SHAPE was already
visible; what was invisible was every call filling that shape. The practical
consequence: composition checking worked for a `(-> a b)` written directly,
unquoted, at the very top of a program — which is how every synthetic
example earlier in this paper is written, for brevity — but never for the
overwhelmingly common case, a call nested inside another macro's own
definition, which is how essentially all of a real, non-trivial program's
logic is actually written.

The fix is exactly the reading `expand_macro` already commits to, applied
one step earlier: before `walk` infers a definition's body, it normalizes
that body first (stripping the definition's own outer quote, since that one
quote is the template boundary, not nested data). `normalize` is a pure,
recursive rewrite with no model call of its own — the same "cheap, a pure
read of `expr`" property `typecheck` as a whole already has — so this adds
no cost class the checker did not already have, only correctness. Once
normalized, `(p-passed)` and `(h-heal result)` are ordinary `Expr::Call`
nodes, and every declared signature reachable from a definition's body — not
merely a composition written at the program's outermost level — is checked
the way §4's four rules describe.

`a_mismatch_inside_a_quoted_macro_body_is_reported` and
`a_quoted_bodys_own_codomain_is_checked_against_its_declaration`
(`src/category.rs`) prove this both ways: a mismatch nested inside a quoted
body is now caught, and a quoted body's own inferred codomain is now
compared against its declaration, where before neither ever fired regardless
of what was declared.

### 4.2 Enforcement

`typecheck` is called automatically, not merely offered: `run_orchestration`
— the one private function every public `orchestrate*` entry point
(`orchestrate`, `orchestrate_with_limits`, `orchestrate_parallel`, and the
rest) funnels through — calls it before constructing an `Engine` at all. An
empty result costs nothing further; a non-empty result returns immediately
with `output: None`, no firings, no events, and
`Orchestration::diagnostics` carrying one `RuntimeDiagnostic::TypeMismatch`
per violation, in place of any answer. No engine is constructed, so nothing
fires and nothing costs a call — the refusal is unconditional, not a
partial run reported alongside a partial answer.

```rebis
(
  (_ classify Incident Severity)
  (_ triage    Severity Plan)
  (~ classify (report) (-> report "What severity is this?"))
  (~ triage (severity) (-> severity "What is the response plan?"))
  (-> (classify "disk full on db-3") (triage "...")))
```

If `triage`'s declared domain disagreed with `classify`'s declared codomain,
`orchestrate` on this program would refuse outright, before the first
`"What severity is this?"` prompt ever reaches a model — `src/category.rs`'s
`a_declared_type_mismatch_refuses_to_run_at_all` proves exactly this,
including that the oracle it is given fires zero times.

This is the one place the type system changes the interpreter's own
behavior, not merely adds beside it, and the change was kept small and
singular: one call to `typecheck` at the top of `run_orchestration`, one new
`RuntimeDiagnostic` variant, one early return. `run_flow`, `run_square`, and
every other function an engine actually runs with are untouched, and a
program with no `_` declarations takes the exact same path through
`run_orchestration` it always did, since `typecheck` reports nothing for
one — the enforcement is real, but it is not a tax on the language's
existing, overwhelming majority of untyped programs.

### 4.3 Declarations across module boundaries

A real program is not one file. `main.rebis` in a typical build is a short
entry point that imports the modules holding the actual logic, and every
declaration worth writing lives in one of those imported files, not in the
entry file itself. Two further gaps, independent of §4.1's, meant a
declaration written exactly this way — the ordinary way — was never checked
either, and both are fixed the same way: by making the checker see what the
real evaluator would see, one step earlier.

**A module could not contain a declaration at all.** `Engine::compile_module`
validates a module's top-level shape before importing it: only `~`
definitions and `#` imports were recognized, a rule written before `_`
declarations existed and never revisited once they did. A module whose top
level held `(_ f A B)` beside its `~ f` — the ordinary way to write one —
was rejected outright as "not shaped like a module," so nothing in that
file imported successfully: not the declaration, not the definition beside
it, nothing. `is_type_declaration` now names this one additional shape a
module's top level may hold, exported as nothing (a declaration names no
callable macro) but no longer a reason to refuse the whole file.

**A resolved declaration still was not where the checker looked.**
`run_orchestration` calls `typecheck`/`signatures` on `expr` — the raw
parsed entry file — before an `Engine` exists to resolve anything. An entry
file that only imports another module never itself contains a `_`
declaration; every one it needs lives in a file `expr` alone does not
reach. `resolve_for_typecheck` (used inside `run_orchestration`) and its
public counterpart `resolve_modules` (used by the standalone `rebis`
binary's `check`/`typecheck` commands) now recursively resolve every
`(# module)` reachable from the entry program — respecting the same
module-import budget and cache the real `Engine` uses, so nothing is
resolved twice — and fold each module's definitions AND declarations into
one merged program before `typecheck`/`signatures` ever run. A declaration
found three imports deep is exactly as real a promise as one written at the
top of `main.rebis`.

`a_type_declaration_living_in_an_imported_module_is_still_enforced`
(`tests/conformance.rs`) proves the whole path end to end, in the ordinary
shape a real program is written in — an entry file importing a module that
holds the logic — both accepting a correct pipeline and refusing a broken
one before a single prompt fires.

### 4.4 Reservation and inertness

`_` is reserved the same way `operate` and `.` already are:
`parse_function`/`parse_bind` refuse to define or bind a macro named `_`, so
a declaration's own head can never collide with anything a program defines.
Left inside a program that *does* pass its check, a literal `(_ ...)` is
genuinely inert at run time: `expand_call` expands it to the free identity —
firing nothing, costing nothing, reporting nothing — rather than falling
through to an `UndefinedMacro` diagnostic. Deleting every `_` declaration
from a program that already type-checks changes nothing about what it does.

### 4.5 A fourth operand: a runtime-checked answer length

A declaration may carry one more fact about `f`, orthogonal to its shape:
`(_ f A B MAX)`, where `MAX` is a bare unsigned integer, declares a
character ceiling on `f`'s own answer. This is the one part of the `_`
system that cannot be checked by `typecheck` — a composition's shape is
knowable before anything runs, but an answer's length is not knowable
until the answer exists — so it is checked at the one later point where it
becomes knowable: `Engine::run_node`, once a declared macro's call has
resolved to a value, compares its length (the free, exact `[length]`
reading — no token estimate) against `MAX`.

Within budget, nothing changes. Over budget, `f`'s answer becomes nothing
— the same "declined" reading an unbound `=` value already receives —
and a new `RuntimeDiagnostic::OverBudget` names `f`, the declared ceiling,
and the actual length. The answer is never truncated: this checker's
conservatism runs in both directions — it never guesses a type for an
undeclared name, and it never guesses at a shortened form of an answer a
caller did not ask it to produce. Cutting a model's own words at an
arbitrary character boundary is exactly the kind of invented answer
`typecheck` refuses to construct elsewhere, and it would commonly land
mid-word or mid-token.

A three-operand declaration is never budget-checked — nothing about an
existing, undeclared-length program changes — and a fourth operand that is
not a bare unsigned integer is left undeclared entirely, the same
conservatism §4's `Product`-domain check already applies to an
unrecognized shape. A caller who wants a *shorter* answer instead of a
*declined* one has a standard-library alternative that needed no
interpreter change at all: `std-bounded`/`std-bounded-retry`
(`std/assurance.rebis`) hand an over-budget draft to a caller-supplied
reviser and recheck with the same free `[length]` comparison, recursing
— an ordinary `%` gate over a macro, the same shape every other unbounded
library recursion already relies on the runtime's `macro_expansions` limit
to bound.

## 5. Notation

Rebis's own grammar is deliberately, entirely ASCII. The type checker's
diagnostics depart from that on purpose: `Object`'s `Display` renders real
category-theory notation, because a message explaining *why* a program was
refused is communicating mathematics, not asking to be typed back in. This
is a choice for this checker's own output, not a change to the language's
source syntax, which stays exactly the ASCII shown throughout this paper.

| Rebis source | Notation | Read as |
|---|---|---|
| `(-> A B)` | `A → B` | the type of a morphism from `A` to `B` |
| `(<- B A)` | `A → B` | the same object, `<-`'s dual spelling |
| `([Tag] A B)` | `Tag⟨A, B⟩` | a tagged categorical product |
| `(* Tag A)` | `Tag A` | `A` under a unary type-level marker (prefix application, as in `Maybe A`) |
| `A → B → C` | — | right-associative by convention: `A → (B → C)`. A domain that is itself an arrow — a genuinely higher-order parameter — is the one case needing its own parentheses, and `Display` adds them: `(A → B) → C` |
| `^` | `†` | not an `Object` constructor — `^` operates on programs, not declared types — but part of the same picture (§2) |

`Object::to_rebis` renders the same value back as the literal, parseable
source in the "Rebis source" column, for a message that needs to show what
to *write* rather than what a shape *means*.

Every diagnostic follows one shape — what was expected, what was actually
found, and a one-line hint — rather than a flat sentence:

```
type mismatch in `->`: expected `Report` (what the next stage consumes),
found `Verdict` (what the producer answers) — hint: the two sides of a
composition must name the same object; declare a matching signature, or
route through a stage that converts one into the other (docs/CATEGORY.md)
```

## 6. The companion resource checker

A category answers "does this composition make sense." It says nothing
about *size* — how many words, how much branch fan-in, one prompt's
`INPUT:` section actually receives, which is what turns directly into
tokens and cost. Nothing in the interpreter bounds this statically today;
`RuntimeLimits` (`model_calls`, `macro_expansions`, module imports) only
bounds it at run time, after a call has already been made. `src/borrow.rs`'s
`check_budget` moves a piece of that earlier: given a `Budget` (a word
ceiling per prompt, a branch-fan-in ceiling per `[]`), it walks a program's
static shape and reports every site that would exceed it, before anything
runs.

The name is chosen for what the module does, not as a literal transplant of
Rust's borrow checker: Rebis has no aliasing problem for one to find. `[]`
branches are already proven isolated (§2), so there is no live-reference
conflict to catch; what `check_budget` tracks instead is the one genuinely
unbounded resource Rebis has — how much text a written program's own shape
can pile into one place. It is exactly as conservative as `typecheck`: a
macro call whose body is not visible contributes an unknown, never a
guessed number, and an unbounded `Budget` reports nothing at all.

Unlike `typecheck`, `check_budget` is not wired into `run_orchestration` —
it remains a pure function from `&Expr` to a list of diagnostics, called or
not, entirely outside `orchestrate`'s own path. A program that never calls
it behaves exactly as it did before `check_budget` existed. The asymmetry is
deliberate: a category mismatch is a program that will not do what its own
declarations promise, worth refusing outright; a budget is a caller-specific
policy (what counts as "too many words" is not a fact about the program the
way a type mismatch is), and is offered as a tool a host applies under its
own judgment rather than as a second thing every `orchestrate*` call is
implicitly held to.

§4.5's answer-length budget sits between these two, and is worth placing
precisely: like `check_budget`, it is about size, not shape. Like
`typecheck`, it is enforced, wired into the same `_` declaration and the
same `run_orchestration` path, not an opt-in second call a host may or may
not make. The distinction that keeps both designs coherent rather than
redundant is *when* the relevant fact becomes knowable: `check_budget`'s
word/fan-in counts are static — visible in the source before anything
runs, which is exactly why they can be a pure, optional pre-flight
function — while an answer's actual length is not knowable until a model
has already answered, which is why it could not be `check_budget`'s to
report and had to be checked where `typecheck`'s own enforcement already
lives.

A third pure, opt-in reader, `src/guard.rs`'s `check_generation_guards`,
completes the family by naming what neither shape nor size covers: risk. A
`><` form runs a model's own answer as executable structure the moment it
parses, and `docs/AGENT_GUIDE.md` already prescribes bounding it with a
lazy gate, an imaginary space, an expansion budget, a supervisor port, or
an invariant — three of which (`%`, `{}`, `@`) are visible in the parse
tree and checkable the same way a composition or a word count is. Like
`check_budget` and unlike `typecheck`, it is advisory: an unguarded `><`
is a risk a caller may have already bounded some other way this reader
cannot see (an expansion limit, a supervisor inlet), not a broken promise,
so it is never wired into `run_orchestration`.

## 7. What was deliberately not built

- **No unification, no type variables, no generics.** Composition is
  checked by structural equality over a fully concrete `Object`. A
  polymorphic macro — one macro usable at more than one type — is not
  expressible; it would need to be declared once per concrete instantiation,
  or left undeclared and unchecked. This is the same trade-off `[]`'s own
  free-form mediator names already made: enough structure to catch a real
  mismatch, none of the machinery a model-answer-typed language has no
  established use for yet.
- **No inference.** An expression's type is read structurally from a
  declaration or not at all; nothing here guesses a type for an
  undeclared name from how it is used.
- **`[]`'s mediator, not the language's `Square` construction, is what is
  extended.** A branch's own type is read the same way a call's is,
  recursively, so nested squares and nested arrows both type-check, but the
  *product* reading is specific to a mediator declared with a `Product`
  domain — a symbol mediator with no declaration is a free, deterministic
  judge exactly as it always was, entirely untouched.
- **No attempt to type `$`, `?`, `!`, or the numeric plane.** `%` has since
  gained its own object-level treatment (§2, §4 item 3) — a coproduct's case
  analysis, checked the same way `[]`'s product reading is. `$`'s monoid
  structure and `?`/`!`'s asymmetric idempotence remain outside this
  checker's scope; a caller can still declare a category signature for a
  macro built from either, and the reasoning stays over the macro's
  boundary, not its internals.

Each of these is a decision, not an oversight, made the way `docs/SPEC.md`'s
"Scope discipline" already makes them elsewhere in the language: build
machinery for a shape a concrete case actually needs, not for a shape a
richer type theory could in principle support.

## 8. Relation to other type disciplines

Rebis's checker sits closest to a **nominal, structural type system with no
inference** — closer to a typed record calculus than to Hindley–Milner,
since there is no unification and no principal-type inference, and closer
to a contract system than to a dependent type theory, since a declaration
is a promise about shape, not a proof carried through evaluation. What
distinguishes it operationally is where the type language comes from: there
is no separate grammar for types, parsed by different code, living beside
the language's expression grammar the way a `.d.ts` file lives beside
JavaScript. An `Object` is read by re-interpreting the *same* `Expr` a
`->`/`[]`/`*`-headed sub-program already parses to, in a position where the
interpreter is not asked to run it. The type language is exactly as
powerful, and exactly as constrained, as the fragment of Rebis's own
expression grammar `parse_object` recognizes — which is also why it is
straightforward to extend (a new `Object` constructor is a new arm in one
`match`) and straightforward to audit (there is only ever one grammar to
read).

## 9. A real-world program: loki's self-proving, self-healing pipeline

Every listing so far is a fixture, sized to isolate one claim. This section
is not: it is the actual, running declaration set from `loki`, a Rebis
program that designs, writes, tests, and repairs a digital audio
workstation across many autonomous rounds, and it is the case that first
surfaced §4.1 and §4.3 — a synthetic fixture never would have, because a
fixture is not built as an entry file importing five modules of real logic.

**The build pipeline is an endomorphism chain.** One capability moves
through design, implementation, proof, and healing every round:

```rebis
(_ b-shape Capability Shape)
(_ b-write Shape Built)
(_ b-build Capability Built)
(_ p-prove Built Built)
(_ h-guard Built Built)
```

`b-build`'s codomain and `p-prove`/`h-guard`'s shared domain and codomain
are the same object, `Built`, deliberately — proving and healing a round's
output does not change what KIND of thing is flowing through the round,
only whether it is allowed to reach the ledger next. `p-prove` and
`h-guard` are each declared `Built → Built`: in the vocabulary of §1,
these are two *endomorphisms* of the same object, and `loki/cycle`
composes them directly, `(h-guard (p-prove built))`, exactly the way the
endomorphisms of any one object in a category form a monoid under
composition, with `(.)` as the identity a round that changed nothing
would be. Declaring `p-prove`/`h-guard` this way and then chaining them
means a real category law — associativity — is what makes it correct to
read `(h-guard (p-prove built))` as one combined repair-and-proof step
without caring how it associates with whatever ran before `b-build`.

**Healing is where the coproduct check actually earns its place.**
`h-guard`'s own definition is a `%`:

```rebis
(~ h-guard (proven)
  '(= result ,proven
      (% (p-passed)
         result
         (h-heal result))))
```

Both cases must answer `Built` — the passing case answers `result` (already
known `Built`, since `proven`'s own call site is `p-prove`'s output), and
the healing case answers whatever `h-heal` produces. Before §4.1's fix,
neither branch was visible to the checker at all: this body is a quoted
template like every other, `result` and `(h-heal result)` were each a bare
structural group, and `h-guard`'s declared `Built → Built` was accepted
in total silence regardless of whether `h-heal` actually delivered a
`Built` — silence that read exactly like a passing check. `h-heal` is left
deliberately undeclared (it is a bounded recursion through `h-attempt`, not
one fixed shape — declaring a shape merely observed, rather than one
genuinely promised, is exactly what §7 declines to do elsewhere), so
`branch_agreement` correctly reports nothing for this particular
definition today — but it now REACHES that conclusion by actually reading
both branches, rather than by never looking, and a version of `h-heal`
that gained a declared, disagreeing signature tomorrow would be caught the
same round it was written.

**The rewrite pipeline is a second, independent chain, through the same
discipline:**

```rebis
(_ w-shape-of-failure Metrics Weakness)
(_ w-what-to-change   Weakness Proposal)
(_ w-rehearse         Proposal RehearsalVerdict)
(_ w-apply            Proposal Applied)
(_ w-adopt-or-revert  Applied Outcome)
(_ w-evolve           Proposal Outcome)
```

`w-adopt-or-revert` is the interesting case for §4 item 3, the coproduct
check: its body's top form is a three-way `%` — a touched-protected-file
refusal, a failed-health-check refusal, and a judged keep-or-revert — and
every case must still answer `Outcome`, whichever one actually ran. Two
independently declared, independently written chains (`b-*`/`p-*`/`h-*`
building and proving; `w-*` rewriting the prompts that do the building and
proving) share not one macro, only the discipline: sixteen `(_ f A B)`
declarations across five imported modules, all now genuinely read by the
same one checker, because `main.rebis` itself is a two-line entry file
importing `loki/cycle`, which imports the rest — the ordinary shape §4.3
describes, not the single-file shape every earlier fixture in this paper
used for brevity.

## 10. Reproducing the claims in this paper

Every property this paper states as proven is guarded by a named test:

- `arrow_composition_is_associative`, `arrow_has_a_real_identity`,
  `backflow_is_forward_with_its_operands_swapped` (`docs/ALGEBRA.md`,
  `tests/conformance.rs`) — the categorical structure §2 describes.
- `a_declared_type_mismatch_refuses_to_run_at_all` — enforcement (§4.2):
  zero firings, `output: None`, one `TypeMismatch` diagnostic.
- `a_hypercomplex_signature_parses_and_a_matching_call_typechecks` and
  `a_mismatch_five_levels_deep_inside_a_hypercomplex_signature_is_still_caught`
  (`src/category.rs`) — §3.1's worked example, both the accepting and the
  refusing case.
- `a_declaration_left_in_an_orchestrated_program_is_inert` — §4.4's
  inertness claim, with a firing counter proving the one real prompt in the
  program is the only thing that runs.
- `a_squares_declared_codomain_is_checked_against_the_next_stage` and
  `a_square_whose_declared_codomain_matches_the_next_stage_is_silent`
  (`src/category.rs`) — §4's claim that a `[]` square carries a checkable
  type of its own, not only its branches.
- `a_declared_macros_own_promise_is_not_falsely_broken_by_an_undeclared_wrapper`
  (`src/category.rs`) — §4's composition-through-an-undeclared-stage fix:
  a chain ending in an untyped wrapper infers as unknown, not as whatever
  an earlier, declared stage happened to answer.
- `a_mismatch_inside_a_quoted_macro_body_is_reported` and
  `a_quoted_bodys_own_codomain_is_checked_against_its_declaration`
  (`src/category.rs`) — §4.1's normalize-before-inferring fix: a mismatch
  nested inside a real, quoted macro body is caught, and a quoted body's own
  inferred codomain is compared against its declaration, where neither ever
  fired before regardless of what was declared.
- `percent_is_a_coproducts_case_analysis` and
  `percent_with_an_undeclared_branch_reports_nothing` (`src/category.rs`) —
  §2 and §4 item 3's coproduct check: matching branches are silent,
  a codomain or domain disagreement between them is caught with the
  disagreeing objects named, and an undeclared branch reports nothing rather
  than being flagged against its declared sibling.
- `a_type_declaration_living_in_an_imported_module_is_still_enforced`
  (`tests/conformance.rs`) — §4.3's module-boundary fix, end to end: a
  pipeline split across an entry file and an imported module both runs
  correctly when its declarations agree and is refused, with zero firings,
  when they do not.
- `an_answer_over_the_declared_budget_declines_and_is_reported`,
  `an_answer_within_the_declared_budget_is_untouched_and_silent`,
  `a_declared_signature_with_no_fourth_operand_is_never_budget_checked`,
  and `a_fourth_operand_that_is_not_a_bare_unsigned_integer_is_never_guessed_at`
  (`tests/max_chars_budget.rs`) — §4.5's runtime budget: decline-not-
  truncate, silence within budget, and both conservatism claims about the
  fourth operand's shape.
- `a_draft_over_budget_is_retried_until_it_actually_fits` and
  `a_draft_already_within_budget_is_never_revised`
  (`tests/std_bounded.rs`) — §4.5's `std-bounded` alternative, proven
  against a scripted oracle that returns two over-budget answers before a
  valid one.
- `a_generation_inside_a_gates_branch_is_guarded`,
  `a_generation_as_the_gates_own_condition_is_not_guarded_by_it`,
  `a_generation_inside_an_imaginary_space_is_guarded`,
  `a_generation_inside_an_invariants_body_is_guarded`, and
  `a_generation_as_the_invariants_own_check_is_not_guarded_by_it`
  (`src/guard.rs`) — §6's third checker: each of the three static guards
  actually guards, and each form's own condition/check position (which
  always fires) correctly does not.

`paper/check-listings.py` additionally parses every Rebis listing in this
paper with the same `rebis check` a caller would run, so a listing here
that failed to parse would fail the repository's own build, not merely
this prose.
