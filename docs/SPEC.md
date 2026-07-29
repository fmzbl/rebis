# Rebis 0.0.1 language specification

```text
program := expr+ EOF
expr    := primary ('/' model)?
primary := prompt | symbol | '\'' primary | ',' primary | '(' form ')'
prompt  := '"' characters '"'
form    := '~' symbol '(' symbol* ')' expr
         | '#' module
         | '<' expr '>' expr+
         | '$' expr+
         | '&' symbol expr+
         | '^' expr
         | '%' expr expr expr
         | '->' expr expr+ | '<-' expr expr+
         | symbol expr* | expr+
model   := nonempty host selector using ASCII alphanumeric, '.', '-', '_', ':', '/'
comment := ';' characters-to-end-of-line     (whitespace; literal in prompts)
```

Two or more top-level expressions form an implicit program sequence. This
sequence is not parenthesized: its definitions share program scope and its
executable forms run in source order. Parentheses retain their existing group,
call, arrow, square, definition, and import meanings.

A quoted string is the only form that fires a model. Escapes include `\\"`,
`\\\\`, `\\n`, `\\r`, and `\\t`; every other backslash escape is a syntax
error rather than an implicit rewrite. A bare atom is a symbol, never a prompt.
A `;` outside a quoted prompt begins a comment extending to the end of the
line; the lexer treats it exactly as whitespace (it also terminates a word).
Comments are not represented in the syntax tree: formatting emits canonical
source without them, and inside a quoted prompt `;` is ordinary prompt text.

## Model bindings

`E/model` evaluates `E` with `model` as the host route for every model call in
that subtree. The suffix is lexical: an inner binding overrides the current
one, and completing that inner expression restores its parent binding. An
expression with no active binding sends `None` to the host and therefore uses
the host default. A binding changes neither deterministic record evaluation nor
the value returned by `E`, and the binding itself never fires a model.

The suffix must be adjacent to a self-delimiting primary—a closing prompt quote
or `)`—so `"work"/ollama:qwen4:4b` and `(-> A B)/claude:opus5` are bindings.
Whitespace ends the postfix relationship. A slash within a scanned bare word
remains part of that symbol, so `std/loops` is never split into a model suffix.
Provider and model interpretation is deliberately outside the language; Rebis
only validates the selector's safe character set and passes it to `Oracle`.

Bindings apply uniformly to groups, flows, squares, their mediator or branches,
composed prompts, calls, and definitions. A macro body defined beneath an
active binding retains that lexical route; an unbound definition invoked from
a bound subtree inherits the caller's active route. Formatting preserves the
suffix, and syntax inversion recursively preserves it around the inverted body.

`(~ name (parameter ...) body)` installs a macro abstraction in its containing
group. `(name argument ...)` expands it. Arguments remain unevaluated Rebis
syntax; application performs structural,
capture-avoiding substitution and never interpolates prompt text. Calls supply
exactly one argument per parameter. Parameter names within one definition must
be unique.

A quoted macro body emits syntax rather than executing it. Within that quote,
`,` splices an argument expression into the emitted tree:

```rebis
(
  (~ twice (work)
    '(-> ,work ,work))

  (twice "Improve this code."))
```

This expands to `(-> "Improve this code." "Improve this code.")`. Quote and
unquote operate on parsed syntax nodes; they never interpolate characters into
a raw prompt. An unquote outside a quoted macro template is inert and invalid
as an executable program.

Macros are higher-order. If a parameter occurs in call-head position, its
argument must be a bare macro symbol and becomes the callee. Thus
`(~ apply (worker x) '(,worker ,x))` makes `(apply inspect "parser")` expand to
`(inspect "parser")`. Rebis has named macros but no anonymous
abstractions, closures, currying, or partial application.

`(# module)` imports a definition-only module through the host's
`ModuleResolver`. A module contains one `~` definition, or a group containing
only `~` definitions and other `#` imports. Imports are lexical, cached per run,
and may re-export definitions from nested imports. Later definitions/imports in
the same group shadow earlier names. Module names are validated
`/`-separated paths such as `engineering` or `std/loops`; each segment contains
ASCII letters, numbers, `-`, or `_`.

The core performs no I/O. Missing modules, resolver failures, invalid module
bodies, cycles, and the 64-module import limit are typed runtime diagnostics.
This resolver boundary allows Kaos hypersigils, embedded standard-library
modules, and future package stores to share the same language semantics.

`([M] A B ...)` runs its branches in source order and supplies their answers to
mediator program `M` as labeled `RESULT n` blocks. `(-> A B)` routes answers
from `A` to `B`. `(<- B A)` expresses the same flow from the consumer side:
`(<- B A) ≡ (-> A B)`.

## String composition

`($ A B ...)` **interpolates** its operands into one string and yields that
string. It is pure text construction — nothing inside `$` fires or runs. Each
operand contributes text:

- a **prompt** contributes its exact characters;
- a **symbol** contributes its name (after macro substitution, a bound symbol is
  the prompt it was bound to, so it contributes that prompt's characters);
- a **macro call** contributes its *expanded text* — it is not fired;
- a **nested composition** contributes its assembled text;
- any **other expression** is a program, not a string, so it contributes nothing
  and does not run (a computed value reaches a prompt through `->`, not `$`).

Composition is an operator, not in-string interpolation: it never inspects the
interior of a quoted string, so a `$` written inside a prompt is ordinary prompt
text. The assembled string is itself a prompt in the position the `$` sits, so
it fires there (a group child, a branch, an arrow producer) and stays inert as
an operand of an enclosing `$`. Interpolation adds no model calls.

There is no binding keyword: **variables are macro parameters.** A macro
`(~ f (a b) body)` binds `a` and `b` lexically in `body`, and a call `(f x y)`
supplies the values, which may be reused freely — woven as text by `$` — with no
extra model call per use. A **text constant** is a macro whose body is a prompt;
because `$` interpolates a macro's text without firing it, `(~ topic () "the
fall of Rome")` is usable directly inside `$` with no quoting.

## Input ports

`(& port body)` binds the name `port` to a host-supplied value for the extent of
`body`. The value is resolved through the `Inlet` seam — `receive(port) ->
Option<String>` — the input counterpart of the `Oracle` boundary: the core never
reads a file, socket, or process; the host maps the port name to a value under
its own policy. `receive` is synchronous by contract, so a host that wants to
block until a value arrives simply blocks inside it, parking the run.

Within `body`, the bound port used where a value flows — an arrow producer, a
`$` operand — yields the received text as its result; no model fires for the
port itself, and the value travels through the ordinary arrow transport
(`INPUT:` / `RESULT n:`). If the inlet returns `None`, the port is unbound: the
runtime records an `InputUnavailable` diagnostic and runs `body` anyway, so a
program's structure is intact under a host that never wires the port. The port
name shadows any macro binding of the same name for the body, exactly as a
function parameter does. Deterministic record evaluation treats the port as its
body: the value is external input, not present in the static record.

## Syntax inversion

`(^ E)` computes the orientation dual `I(E)` as a pure syntax transformation:

```text
I((-> A B)) = (<- I(A) I(B))
I((<- A B)) = (-> I(A) I(B))
I((^ E))    = E
```

`I` maps recursively over programs, groups, mediator squares (mediator and
branches), quotes, and unquotes without reordering their children. Prompts,
symbols, imports, macro definitions, and an entire `$` composition are fixed
points; in particular, arrow-looking syntax inside `$` remains inert text
structure and is not transformed. Calls are the macro inversion boundary, so a
definition and its use in one inverted scope are not dualized twice. The
definition is involutive for every syntax tree: `I(I(E)) = E`.

A macro call beneath `^` is deferred until its structural expansion is
available, then the expanded result is dualized. This applies recursively to
calls revealed by another expansion and consumes the ordinary macro-expansion
budget. `%` itself is dualized recursively without swapping its 1/0
continuations. In deterministic evaluation, where no macro scope exists, an
unresolved call is a fixed point. Syntax inversion authors no prompt, performs
no model call, preserves branch/source order, and is an orientation dual rather
than a semantic inverse of arbitrary work described by prompts.

## Quote

Quote (`'`) marks a macro body as an output **template**: the quoted syntax is
returned by expansion instead of executing during it, and `,` (unquote) splices
caller syntax into it. The expanded template then runs. This is `'`'s only role;
there is no separate "data string" — a text constant is an ordinary prompt-bodied
macro (see *String composition*).

Definitions and arrows do not invoke a model themselves. An arrow always has at
least two operands; a one-operand arrow is a syntax error rather than a no-op.
Hosts must bound calls, generated text, and time.
Repeated parameters can duplicate model firings, so expanded call count must be
treated as a host-controlled resource. The reference orchestrator permits at
most 256 macro expansions per run. The reference parser accepts at most 1 MiB
of source and 256 levels of structural or prefix nesting.

## Runtime diagnostics and events

Syntactically valid programs may still fail at runtime. The reference
orchestrator reports typed diagnostics for undefined macros, arity mismatches,
macro-expansion exhaustion, invalid conditional results, and host oracle
failures. These are never silently converted into successful `nothing` values.

Execution also emits typed events for prompt start/completion, routed arrow
values, mediator starts, conditional branch selection, macro expansion, syntax
inversion, and diagnostics. `orchestrate_with_observer` delivers each event synchronously so a
host can render live progress. The returned `Orchestration` retains the same
events and diagnostics for reproducibility.

`RuntimeLimits` lets a host set macro-expansion, module-import, and model-call
budgets. The reference defaults are 256 expansions, 64 distinct module loads,
and 1,024 model calls. A call is rejected before crossing the `Oracle` boundary
when its budget is exhausted.

## Percent control and loops

`%` is the only core lazy control form:

```rebis
(% condition when-one when-zero)
```

The condition runs first. Its final model answer must be exactly `1` or `0`
(ignoring surrounding whitespace). `1` selects `when-one`; `0` selects
`when-zero`. Only the selected branch is
executed. A non-boolean or missing answer selects neither branch and emits an
`InvalidCondition` diagnostic. The form always has exactly three operands, so
the branches are explicit continuations rather than an overloaded square
shape.

`[]` is only the eager mediator square. Its branches run first, then the
mediator receives their ordered results, even when the mediator is a macro
call. This keeps mediation and control flow independent.

Because a `~` body may call its own name, a `%` gate is enough to express
runtime loops without a recursion operator:

```rebis
(~ loop (value step stop)
  (% (stop value)
    value
    (loop (step value) step stop)))
```

The embedded `std/control` module builds `std-if`, `std-when`,
`std-unless`, and `std-guard` on this primitive. Those wrappers route their
condition through `std-binary`; the canonical protocol uses `$` to assemble a
single instruction prompt and the runtime still validates the exact `0`/`1` answer.

## Deterministic mediation

A square whose bracketed mediator is **pure symbols** — a symbol, or a compose
of symbols, containing at least one symbol and no other effective node — does
not run its mediator as a program and fires no model for mediation. `^` wrappers
around that symbol tree do not change the classification because symbols are
fixed points. The calculus judges instead:

1. Branches run as usual and their accepted answers are collected in source
   order (absent answers and `nothing` are dropped).
2. The mediator's symbols, tokenized by the calculus, are the judged task.
   The idiomatic spelling is a single hyphenated symbol
   (`[verified-root-cause]`), since the tokenizer splits on non-alphanumeric
   characters; a multi-word head such as `[(check value)]` parses as an
   ordinary call mediator, never as a conditional.
3. Each accepted answer is reflected to its content tokens and transported
   back onto the task through a record built from the accepted answers'
   own lines. The result is the answer's holonomy in `0..=1`.
4. The lowest holonomy wins; ties resolve to source order. An answer at
   exactly `1.0` cannot round-trip and is refused. The winning answer is the
   square's result and a `MediatorResolved` event reports its 1-based index
   and holonomy percentage. When every answer is refused the square yields
   no output.

The runtime authors no prompt text anywhere: a model only ever receives
quoted program prompts, plus the documented `INPUT:` / `RESULT n:` transport
labels that carry routed answers.

## Concurrent branch evaluation

Ordering in Rebis is expressed by arrows, and only by arrows. The branches of
an ordinary square are therefore semantically unordered and mutually isolated:
each evaluates against a snapshot of the record with a branch-scoped
definition table, and no branch can observe a sibling's answers or
definitions. A runtime may evaluate them concurrently.

The reference runtime exposes this through `orchestrate_parallel`, bounded by
`RuntimeLimits::with_max_concurrency` (default 4, applied per square). The
orchestration's observable structure is independent of the schedule: firings,
events, diagnostics, and the mediator's `RESULT n` labels always merge in
branch source order, and a concurrency bound of `1` is byte-identical to
sequential evaluation. Model-call, expansion, and module budgets are shared
across concurrent branches.

Sequential forms stay sequential: arrow stages (each consumes the previous
answer), group children (source order), and `%` (condition first, then only the
selected branch).
