# Hosting Rebis

Rebis is dependency-free and performs no network I/O. A host owns the record,
model provider, budgets, policy, and persistence. The adapter boundary is the
small `Oracle` trait:

```rust
use rebis_lang::Oracle;

struct HostOracle;

impl Oracle for HostOracle {
    fn fire(&self, prompt: &str) -> Option<String> {
        self.try_fire(prompt).ok().flatten()
    }

    fn try_fire(&self, prompt: &str) -> Result<Option<String>, String> {
        // Return Ok(None) only for an intentional decline. Preserve provider,
        // authentication, and timeout failures as Err messages.
        todo!("provider call for {prompt}")
    }

    fn try_fire_routed(
        &self,
        prompt: &str,
        model: Option<&str>,
        scope: &rebis_lang::ExecutionScope,
        call: usize,
    ) -> Result<Option<String>, String> {
        // `None` means the host default. Parse `Some` with the host's own
        // provider/model registry, while `scope` and `call` identify this
        // firing stably inside parallel squares.
        todo!("provider call for {model:?}, {scope:?}, call {call}: {prompt}")
    }
}
```

Parse before any provider call. Build the initial `Record` only from sources
the user has authorized. Then call `orchestrate(expr, record, oracle)` and keep
the returned output, `Firing` trace, typed events, and diagnostics. Interactive
hosts should use `orchestrate_with_observer` to render events as they occur.

## Syntax and editor compatibility

Hosts that exhaustively match the public language surface must handle
`Expr::Invert`, `Expr::Model`, `TokenKind::Invert`, `TokenKind::Model`, and
`ExecutionEvent::SyntaxInverted`.
`invert_syntax(&Expr)` exposes the same pure dualizer used by orchestration.
Editors should preserve `(^ E)` as a unary structural node (rather than lowering
it to arrows at format time), highlight `^` as an operator, and attach exactly
one child in graph schemas. Existing serialized trees need no migration unless
they contain the new variant; unknown-variant handling should remain explicit.

The operator adds no provider capability and crosses no model boundary by
itself. Macro expansion beneath it uses the normal expansion budget, and only
the prompts in the resulting graph can reach `Oracle`.

`expr/provider:model` is the complementary provider boundary. Orchestration
passes the active selector to `Oracle::try_fire_routed`; `None` means the host
default. The trait's default implementation ignores the selector and forwards
to `try_fire_scoped`, preserving existing hosts. A routing-aware host should
validate the opaque selector against its own configured providers and return a
normal oracle error for an unavailable model. Nested bindings have already
been resolved before the call, so the method receives exactly one effective
selector. Editors should store the binding as metadata on the annotated form,
not as an extra graph node.

## Modules

`(# name)` is resolved through the separate `ModuleResolver` capability. The
resolver receives a validated `ModuleName`; it returns Rebis source but never
executes it. Use `orchestrate_with_runtime` when a host supports modules:

```rust
use rebis_lang::{ModuleName, ModuleResolver};

struct Modules;

impl ModuleResolver for Modules {
    fn resolve(&self, name: &ModuleName) -> Result<Option<String>, String> {
        // Route `std/...` to an embedded future standard library and other
        // names to an approved user hypersigil store.
        todo!("resolve {name}")
    }
}
```

The core accepts only definition/import module bodies, caches compiled exports,
detects cycles, and limits a run to 64 distinct loads. A resolver must still
confine names to its intended storage root and treat module source as untrusted.

## Input ports

`(& port body)` receives external input through the `Inlet` capability — the
input counterpart of `Oracle`. Use `orchestrate_with_inlet` to supply one:

```rust
use rebis_lang::Inlet;

struct HostInlet;

impl Inlet for HostInlet {
    fn receive(&self, port: &str) -> Option<String> {
        // Return the value for `port`, or None when none is available. This is
        // synchronous: to implement "stop until it receives input", block here
        // until a value arrives (e.g. park the run, wait for a delivery).
        todo!("resolve input port {port}")
    }
}
```

The core never fetches input itself; the host maps the port name to a value
under its own policy — a prior run's answer, another running agent's output, a
line typed at a terminal. Returning `None` leaves the port unbound and yields an
`InputUnavailable` diagnostic while the body still runs. Kaos implements a
blocking inlet: a run that reaches an unfilled port suspends in an `awaiting
input` state and resumes from exactly where it stopped once a value is
delivered. Hosts that exhaustively match the language surface must handle
`Expr::Input`, `TokenKind::Amp`, and `ExecutionEvent::InputReceived`.

The host should impose time, token, response-size, and concurrency limits;
redact secrets from evidence; make retries explicit; and treat model answers as
untrusted record additions. Rebis never executes tool calls found in an answer.
Use `orchestrate_with_limits` to set the core macro-expansion, module-import,
and model-call budgets. The model-call limit is checked before invoking the
oracle, making it a hard provider-cost boundary.

Atom prompts are the atoms verbatim; hosts must not prepend, rewrite, or expand
them. Parenthesis depth is reported on each firing. Mediator prompts are
issued only for squares that lack common ground. Arrows are local deterministic
judges and never cross the provider boundary. Consequently the syntax tree
gives a conservative call bound before execution.

For deterministic tests, use a scripted oracle that returns fixed answers and
assert both the final score and firing count. The crate's incident-triage test
demonstrates this pattern and pins its documented behavior.
