//! The calculus: evaluating expressions against a record, with or without a
//! model in the square.

use std::collections::BTreeSet;

use crate::record::{content_tokens, Concept, Record};
use crate::syntax::{invert_syntax, parse, Error, Expr};

/// Scores are approximate ratios and record collections are memory-bounded in
/// every host; converting their lengths to the public `f32` score is intentional.
#[allow(clippy::cast_precision_loss)]
fn ratio(part: usize, whole: usize) -> f32 {
    part as f32 / whole as f32
}

/// Refine `target` by `by`: keep the part of `target`'s evidence that
/// broadened `by` reaches. The score is the surviving fraction of the target;
/// with no resolvable evidence it degrades to direct term coverage so thin
/// records fail soft.
fn refine(target: &Concept, by: &Concept, record: &Record) -> Concept {
    let tb = record.broaden(&by.terms);
    let eb = record.evidence(&tb);
    let kept: BTreeSet<usize> = target.evidence.intersection(&eb).copied().collect();
    let score = if target.evidence.is_empty() {
        let covered = target.terms.iter().filter(|t| tb.contains(*t)).count();
        if target.terms.is_empty() {
            0.0
        } else {
            ratio(covered, target.terms.len())
        }
    } else {
        ratio(kept.len(), target.evidence.len())
    };
    Concept {
        terms: target.terms.clone(),
        evidence: kept,
        score,
    }
}

/// The square: broaden both occupants and return their common ground —
/// shared evidence, scored by overlap, terms replaced by the bridge.
fn collide(ca: &Concept, cb: &Concept, record: &Record) -> Concept {
    let ta = record.broaden(&ca.terms);
    let tb = record.broaden(&cb.terms);
    let ea = record.evidence(&ta);
    let eb = record.evidence(&tb);
    let shared: BTreeSet<usize> = ea.intersection(&eb).copied().collect();
    let union = ea.union(&eb).count();
    if union == 0 {
        // the record resolves neither occupant: degrade to composition so the
        // atoms survive the collision (thin records fail soft)
        let mut terms = ca.terms.clone();
        terms.extend(cb.terms.iter().cloned());
        return Concept {
            terms,
            evidence: BTreeSet::new(),
            score: 0.0,
        };
    }
    let score = ratio(shared.len(), union);
    let mut bridge = BTreeSet::new();
    for id in &shared {
        if let Some(line) = record.line(*id) {
            for t in ta.union(&tb) {
                if line.contains(t) {
                    bridge.insert(t.clone());
                }
            }
        }
    }
    Concept {
        terms: bridge,
        evidence: shared,
        score,
    }
}

/// Evaluate an expression against the record — the pure calculus.
#[must_use]
pub fn eval(expr: &Expr, record: &Record) -> Concept {
    match expr {
        Expr::Prompt(word) | Expr::Symbol(word) => {
            let mut terms = BTreeSet::new();
            terms.insert(word.clone());
            let evidence = record.evidence(&terms);
            Concept {
                terms,
                evidence,
                score: 1.0,
            }
        }
        // Syntax values are inert in the record calculus. Unquote only has
        // meaning while expanding a quoted macro body.
        Expr::Quote(inner) | Expr::Unquote(inner) => eval(inner, record),
        Expr::Invert(inner) => {
            // Macro expansion belongs to orchestration. With no lexical macro
            // environment, an unresolved call is a fixed point; every other
            // form can be dualized immediately and evaluated normally.
            if matches!(inner.as_ref(), Expr::Call { .. }) {
                eval(inner, record)
            } else {
                eval(&invert_syntax(inner), record)
            }
        }
        // A composition's meaning is the union of its operands' — the same
        // shape as a group in the record calculus, since scoring cares about
        // the terms present, not how the text is assembled at runtime.
        Expr::Program(items) | Expr::Compose(items) | Expr::Concat(items) => {
            let mut terms = BTreeSet::new();
            let mut evidence = BTreeSet::new();
            for item in items {
                let c = eval(item, record);
                terms.extend(c.terms);
                evidence.extend(c.evidence);
            }
            Concept {
                terms,
                evidence,
                score: 1.0,
            }
        }
        Expr::Square { mediator, branches } => {
            let mut branch = Concept {
                terms: BTreeSet::new(),
                evidence: BTreeSet::new(),
                score: 1.0,
            };
            for item in branches {
                let concept = eval(item, record);
                branch.terms.extend(concept.terms);
                branch.evidence.extend(concept.evidence);
            }
            collide(&eval(mediator, record), &branch, record)
        }
        // `%` is a lazy runtime gate. The pure record calculus has no oracle
        // answer with which to choose a branch, so its static meaning is the
        // condition that controls the gate; orchestration evaluates exactly
        // one continuation after the condition answers `0` or `1`.
        Expr::Conditional { condition, .. } => eval(condition, record),
        // one arrow, two readings: `(-> a b)` refines b by a, `(<- a b)`
        // refines a by b — the law (-> a b) ≡ (<- b a) holds by construction
        Expr::Forward(a, b) => refine(&eval(b, record), &eval(a, record), record),
        Expr::Backflow(a, b) => refine(&eval(a, record), &eval(b, record), record),
        // All three are transparent to the calculus: a model binding changes
        // only the host route, an input value is absent from the static record,
        // and a function is a name for its body.
        Expr::Model { body, .. } | Expr::Input { body, .. } | Expr::Function { body, .. } => {
            eval(body, record)
        }
        Expr::Call { args, .. } => eval(&Expr::Compose(args.clone()), record),
        Expr::Import { .. } => Concept {
            terms: BTreeSet::new(),
            evidence: BTreeSet::new(),
            score: 1.0,
        },
    }
}

/// Parse and evaluate a source string against a record.
///
/// # Errors
///
/// Returns a syntax error when `src` is not a valid Rebis program.
pub fn run(src: &str, record: &Record) -> Result<Concept, Error> {
    Ok(eval(&parse(src)?, record))
}

// ── the model seam ──

/// The stable structural location of one concurrently evaluated square branch.
///
/// A scope is empty at the orchestration root. Each nested element records the
/// square occurrence within its parent scope and the branch's source-order
/// position within that square. Hosts can use the value as a map key for
/// branch-local resources such as sessions, sandboxes, or Git worktrees.
#[derive(Clone, Debug, Default, Eq, Hash, Ord, PartialEq, PartialOrd)]
pub struct ExecutionScope(Vec<(usize, usize)>);

impl ExecutionScope {
    /// The orchestration root, before any parallel square branch is entered.
    #[must_use]
    pub const fn root() -> Self {
        Self(Vec::new())
    }

    /// Whether this scope is the orchestration root.
    #[must_use]
    pub fn is_root(&self) -> bool {
        self.0.is_empty()
    }

    /// Derive a branch scope for a square occurrence and zero-based branch.
    ///
    /// Hosts normally receive already-derived scopes through
    /// [`Oracle::begin_parallel`]; this is public for wrappers that need to
    /// mirror the runtime's structural naming.
    #[must_use]
    pub fn branch(&self, square: usize, branch: usize) -> Self {
        let mut path = self.0.clone();
        path.push((square, branch));
        Self(path)
    }
}

impl std::fmt::Display for ExecutionScope {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        if self.is_root() {
            return formatter.write_str("root");
        }
        for (index, (square, branch)) in self.0.iter().enumerate() {
            if index > 0 {
                formatter.write_str("/")?;
            }
            write!(formatter, "s{square}:b{branch}")?;
        }
        Ok(())
    }
}

/// The model seam used by orchestration. One method: fire a prompt, get
/// text. Hosts adapt their model client to this; tests script it. The
/// calculus in this module never fires it — every prompt a model receives
/// is program source (plus the documented `INPUT:`/`RESULT n:` transport
/// labels); the runtime authors no prompt text of its own.
pub trait Oracle {
    /// Answer one prompt, or decline.
    fn fire(&self, prompt: &str) -> Option<String>;

    /// Answer one prompt while preserving host/provider failures.
    ///
    /// Existing infallible adapters only need to implement [`Oracle::fire`].
    /// Production hosts should override this method so execution can distinguish
    /// an intentional decline (`Ok(None)`) from a failed model call (`Err`).
    ///
    /// # Errors
    ///
    /// Returns a host-defined message when the provider cannot complete the call.
    fn try_fire(&self, prompt: &str) -> Result<Option<String>, String> {
        Ok(self.fire(prompt))
    }

    /// Answer a prompt within a stable structural branch scope.
    ///
    /// The default preserves the one-method Oracle contract by forwarding to
    /// [`Oracle::try_fire`]. A host that gives parallel branches isolated
    /// resources can override this method and select them by `scope`. `call`
    /// is the zero-based prompt position within that scope and is stable
    /// regardless of branch completion order.
    ///
    /// # Errors
    ///
    /// Returns a host-defined message when the provider cannot complete the
    /// call.
    fn try_fire_scoped(
        &self,
        prompt: &str,
        _scope: &ExecutionScope,
        _call: usize,
    ) -> Result<Option<String>, String> {
        self.try_fire(prompt)
    }

    /// Answer a prompt with an optional host-defined model selector.
    ///
    /// `model` is `Some` inside an `expr/provider:model` subtree and `None`
    /// when the program inherits the host's default. The default deliberately
    /// ignores the selector and forwards to [`Oracle::try_fire_scoped`], so
    /// existing hosts remain source-compatible; routing-aware hosts override
    /// only this method.
    ///
    /// # Errors
    ///
    /// Returns a host-defined message when the selected provider cannot
    /// complete the call.
    fn try_fire_routed(
        &self,
        prompt: &str,
        _model: Option<&str>,
        scope: &ExecutionScope,
        call: usize,
    ) -> Result<Option<String>, String> {
        self.try_fire_scoped(prompt, scope, call)
    }

    /// Prepare resources for the children of one parallel square.
    ///
    /// Returning `Ok(true)` permits concurrent evaluation. `Ok(false)` asks
    /// the runtime to execute this square sequentially in `parent` instead,
    /// which lets optional isolation hosts fall back safely. The default
    /// needs no resources and permits ordinary in-memory parallelism.
    ///
    /// # Errors
    ///
    /// Returns a host-defined setup failure. Rebis reports it as an oracle
    /// diagnostic and evaluates the square sequentially.
    fn begin_parallel(
        &self,
        _parent: &ExecutionScope,
        _children: &[ExecutionScope],
    ) -> Result<bool, String> {
        Ok(true)
    }

    /// Reconcile and release resources after parallel square children finish.
    ///
    /// Rebis calls this after every child has completed and before the
    /// mediator runs. The default has nothing to reconcile.
    ///
    /// # Errors
    ///
    /// Returns a host-defined reconciliation failure, reported as an oracle
    /// diagnostic. The mediator still runs so it can report or repair the
    /// host-visible state when appropriate.
    fn finish_parallel(
        &self,
        _parent: &ExecutionScope,
        _children: &[ExecutionScope],
    ) -> Result<(), String> {
        Ok(())
    }
}

/// The input seam used by `(& port body)`.
///
/// The language core never reads a file, a socket, or another process. A host
/// maps the symbolic port name to a value under its own policy — a prior run's
/// answer, a concurrently running agent's output, a line typed at a terminal.
///
/// `receive` returns `Some(text)` to bind the port and let the body proceed, or
/// `None` when no value is available and the port stays unbound. The call is
/// synchronous by contract: a host that wants "stop until it receives input"
/// simply blocks inside `receive` until a value arrives (parking the run), so
/// from the program's view the receive just takes as long as it takes.
pub trait Inlet {
    /// Resolve one named input port to its value, or `None` when unavailable.
    fn receive(&self, port: &str) -> Option<String>;
}

// ── the gate application: round-trip fidelity, expressed in the language ──

/// Extract the first well-formed parenthesized Rebis expression embedded in
/// text (a model reply may wrap it in prose). None when nothing parses.
#[must_use]
pub fn parse_embedded(text: &str) -> Option<Expr> {
    for (start, opening) in text.char_indices() {
        if opening != '(' {
            continue;
        }
        let mut depth = 0usize;
        let mut in_prompt = false;
        let mut escaped = false;
        let mut in_comment = false;
        for (relative, character) in text[start..].char_indices() {
            if in_comment {
                if character == '\n' {
                    in_comment = false;
                }
                continue;
            }
            if in_prompt {
                if escaped {
                    escaped = false;
                } else {
                    match character {
                        '\\' => escaped = true,
                        '"' => in_prompt = false,
                        _ => {}
                    }
                }
                continue;
            }
            match character {
                '"' => in_prompt = true,
                // Parentheses inside a `;` comment are not structure.
                ';' => in_comment = true,
                '(' => depth += 1,
                ')' => {
                    depth = depth.saturating_sub(1);
                    if depth == 0 {
                        let end = start + relative + character.len_utf8();
                        if let Ok(expression) = parse(&text[start..end]) {
                            return Some(expression);
                        }
                        break;
                    }
                }
                _ => {}
            }
        }
    }
    None
}

/// Round-trip holonomy of an echo against a task, evaluated on the record —
/// written in the language itself:
///
/// ```text
/// holonomy = 1 − score( (<- task echo) )
/// ```
///
/// how much of the task's evidence the echo fails to explain when flowed
/// backwards. An echo containing no well-formed expression scores 1.0:
/// outside the language there is no round trip.
#[must_use]
pub fn holonomy(task: &str, echo: &str, record: &Record) -> f32 {
    let want = content_tokens(task);
    if want.is_empty() {
        return 0.0;
    }
    let Some(echo_expr) = parse_embedded(echo) else {
        return 1.0;
    };
    let task_expr = Expr::Compose(want.into_iter().map(Expr::Symbol).collect());
    let refined = eval(
        &Expr::Backflow(Box::new(task_expr), Box::new(echo_expr)),
        record,
    );
    1.0 - refined.score
}

/// Deterministic reflection — edge two of the holonomy triangle, with no
/// model and no prompt. The calculus's own tokenizer compresses a candidate
/// answer to the expression of its content tokens.
#[must_use]
pub fn reflect(candidate: &str) -> Expr {
    Expr::Compose(
        content_tokens(candidate)
            .into_iter()
            .map(Expr::Symbol)
            .collect(),
    )
}

/// Promptless holonomy: transport a candidate around the full triangle —
/// task → candidate → [`reflect`] → back onto the task through the record —
/// entirely in the calculus. `0.0` means the loop closes (a faithful answer);
/// `1.0` means it cannot round-trip at all. A candidate with no content
/// tokens scores `1.0`.
#[must_use]
pub fn holonomy_reflected(task: &str, candidate: &str, record: &Record) -> f32 {
    let want = content_tokens(task);
    if want.is_empty() {
        return 0.0;
    }
    let echo = reflect(candidate);
    if matches!(&echo, Expr::Compose(items) if items.is_empty()) {
        return 1.0;
    }
    let task_expr = Expr::Compose(want.into_iter().map(Expr::Symbol).collect());
    let refined = eval(&Expr::Backflow(Box::new(task_expr), Box::new(echo)), record);
    1.0 - refined.score
}
