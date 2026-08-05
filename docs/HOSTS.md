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

## Obtaining, and files

`(&)` and `(&: source)` obtain values through the `Inlet` capability — the
input counterpart of `Oracle`. Use `orchestrate_with_inlet` to supply one:

```rust
use rebis_lang::{Attachment, Inlet, Received};

struct HostInlet;

impl Inlet for HostInlet {
    /// `(&)` — no source named, so the host chooses one.
    ///
    /// Synchronous: to implement "stop until it receives input", block here
    /// until a value arrives (park the run, wait for a delivery). `label` is
    /// the name an enclosing `(= name …)` will bind the value to, when there
    /// is one, so a host that asks a person can say what it is asking for. It
    /// is a courtesy — nothing routes on it.
    fn ask(&self, label: Option<&str>) -> Option<Received> {
        todo!("obtain a value for {label:?}")
    }

    /// `(&: source)` — the program named something.
    ///
    /// Defaulted to `None`, so a host grants access by WRITING this method
    /// rather than by forgetting to forbid it. A program may name a file; it
    /// cannot open one. Confine names to an intended root: a Rebis program is
    /// a thing people share, so running one should not be an act of trust it
    /// does not look like.
    fn load(&self, source: &str) -> Option<Received> {
        let bytes = read_within_the_project(source)?;
        Some(match media_type(source) {
            // Text becomes the value: interpolate it, route it, recall on it.
            None => Received { text: String::from_utf8(bytes).ok()?, attachments: vec![] },
            // A picture has no useful text, so the value is its NAME and the
            // bytes travel beside the prompt rather than described into it.
            Some(media_type) => Received {
                text: source.to_string(),
                attachments: vec![Attachment {
                    media_type,
                    name: source.to_string(),
                    bytes,
                }],
            },
        })
    }
}
```

The core never fetches anything itself. Returning `None` yields an
`InputUnavailable` diagnostic and the program continues — a program that reads
a file is not a program that requires one.

### Attachments

Files reach a model through `Oracle::try_fire_attached`, defaulted to
`try_fire_routed` — so a text-only host implements nothing, and a program that
attaches a picture still runs under it with the picture unseen.

```rust
fn try_fire_attached(
    &self,
    prompt: &str,
    attached: &[Attachment],
    model: Option<&str>,
    scope: &ExecutionScope,
    call: usize,
) -> Result<Option<String>, String> {
    // `attached` is everything in scope, outermost `+` first.
}
```

Two rules a host should follow:

- **Refuse rather than drop.** A provider that cannot carry a PDF should say
  so, not send the prompt without it — a confident answer about a picture the
  model never saw, with nothing in the transcript to explain it, is worse than
  an error.
- **The prompt is not rewritten.** What the model reads is still the program's
  own text. A file is beside the prompt, never described into it: the runtime
  authors no prompt text of its own, here as everywhere.

Kaos implements a blocking `ask` — a run that reaches one suspends in an
`awaiting input` state and resumes exactly where it stopped — and a `load`
confined to the run's directory. Its `kaos-agent::attach` module is a worked
example of the provider side: one `Wire` per provider family, images and
documents for Anthropic, images for the OpenAI-compatible hosts and Ollama, and
nothing on the wire for a coding-agent CLI that reads the path itself.

Hosts that exhaustively match the language surface must handle `Expr::Ask`,
`Expr::Load`, `Expr::Context`, `TokenKind::Amp`, `TokenKind::Load`,
`TokenKind::Plus`, and `ExecutionEvent::InputReceived`.
