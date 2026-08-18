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

`(/ provider:model expr)` is the complementary provider boundary. Orchestration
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

### Deliberation

Two things arrive together at the bottom of the ladder, and they are different
questions. `Thinking` says WHERE a call's reasoning goes — `<->` keeps it apart,
`>-<` closes it, `Unsaid` leaves it to the host. `Effort` says HOW MUCH to ask
for — the `low` / `medium` / `high` / `max` rungs of `(: level …)`, or `None`
for no `:` in scope.

```rust
fn try_fire_effort(
    &self,
    prompt: &str,
    attached: &[Attachment],
    model: Option<&str>,
    thinking: Thinking,
    effort: Option<Effort>,
    scope: &ExecutionScope,
    call: usize,
) -> Result<Option<String>, String> {
    // Both, or neither: they are orthogonal, and `(: max (<-> A))` sets both.
}
```

`try_fire_effort` defaults to `try_fire_thinking`, which defaults to
`try_fire_attached`, so a host that has never heard of either concept implements
nothing and runs the program unchanged. That is what makes these wrappers rather
than stores.

A host that honours them should read both, and let the narrower win: `Closed`
asked for no deliberation at all, and no effort overrides that. A host with a
single reasoning switch should treat any effort as "on"; a host with a ladder of
its own should map the four rungs onto it. Neither is asked to invent a rung the
program did not write.

Kaos implements a blocking `ask` — a run that reaches one suspends in an
`awaiting input` state and resumes exactly where it stopped — and a `load`
confined to the run's directory. Its `kaos-agent::attach` module is a worked
example of the provider side: one `Wire` per provider family, images and
documents for Anthropic, images for the OpenAI-compatible hosts and Ollama, and
nothing on the wire for a coding-agent CLI that reads the path itself.

Hosts that exhaustively match the language surface must handle `Expr::Ask`,
`Expr::Load`, `Expr::Context`, `TokenKind::Amp`, `TokenKind::Load`,
`TokenKind::Plus`, and `ExecutionEvent::InputReceived`.

## Claiming a mediator

`([M] A B …)` whose head is pure symbols is judged by the calculus: each branch
answer is scored by round-trip holonomy onto the mediator's own tokens and the
lowest wins. Free, deterministic, and blind to anything outside the run — the
right default, and not the only judgement worth making.

Two that it cannot express, and neither is worth a twenty-third operator:

- **counting agreement.** How many branches said the same thing is arithmetic on
  the answers, not a similarity score. `[consensus]` does not count ballots; it
  prefers whichever branch reads most like the word *consensus*.
- **asking the world.** Whether an answer passes a test suite is a fact a host
  knows and a language cannot.

So a host may claim a mediator by name:

```rust
use rebis_lang::Mediation;

fn mediate(&self, mediator: &str, branches: &[String]) -> Mediation {
    match mediator {
        // The modal answer. Self-consistency, spelled at last.
        "vote" => modal_index(branches).map_or(
            Mediation::Refused { why: "no branch agreed with another".into() },
            Mediation::Chose,
        ),
        // A gate that reaches outside the run needs authority the LANGUAGE
        // cannot check, because it does not know what this run may do.
        "check" if !self.may_run_commands => Mediation::Failed {
            message: "`[check]` needs command authority".into(),
        },
        "check" => branches
            .iter()
            .position(|branch| self.verifier_accepts(branch))
            .map_or(Mediation::Refused { why: "nothing passed".into() }, Mediation::Chose),
        // Everything else means what it means everywhere else.
        _ => Mediation::Declined,
    }
}
```

Four rules, and the first two are the ones that keep this from becoming a
second language:

- **Decline by default, and decline loudly.** A host that claims every name it
  is handed silently redefines `[merger]` and `[judge]` for every program it
  runs. Claim a short, documented list; return `Declined` for the rest.
- **A judgement fires nothing.** The square has already run every branch written
  on the page by the time a host is asked, so a hosted mediator costs exactly
  what a calculus-judged one costs. This is what keeps a program's price
  countable by reading it, and a host that fired a model inside `mediate` would
  break the property the language exists to have.
- **A refusal is not a failure.** `Refused` means the gate ran and nothing
  survived; `Failed` means there was no gate. A run that cannot tell them apart
  cannot tell "verified as wrong" from "never verified", which is the whole
  value of having a gate.
- **A mediator carries no command.** A square's head is one atom, so `[check]`
  can name a gate and cannot carry `rm -rf /` into one. Whatever a hosted gate
  runs is the host's configuration and the operator's decision, never a string
  the program wrote. Keep it that way: a program is a thing people share.

Hosts that exhaustively match the language surface must also handle
`ExecutionEvent::MediatorHosted`.
