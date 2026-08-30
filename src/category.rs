//! A minimal, opt-in, *enforced* category-theoretic type checker over Rebis
//! programs.
//!
//! Rebis's `->`/`<-` are a proven monoid — associative, with `(.)` as a real
//! identity (`docs/ALGEBRA.md`) — which is precisely the structure a
//! category's morphisms and composition already have. This module does not
//! change that structure or add to it; it names what is already there and
//! lets a caller who wants one declare *objects* (types) for the macros
//! they write, then checks that every `->`/`<-` composition and every `[]`
//! product actually lines up. Unlike `src/borrow.rs`'s advisory
//! `check_budget`, a violation here is enforced: `run_orchestration` (the
//! one choke point every public `orchestrate*` entry point funnels
//! through) refuses to run a program whose own declared types disagree —
//! no engine constructed, nothing fired — rather than reporting the
//! mismatch alongside a partial answer.
//!
//! **Opt-in, but enforced once opted into.** An ordinary Rebis program with
//! no `_` declarations is checked (cheaply — [`typecheck`] is a pure read
//! of `expr`, no model calls of its own), finds nothing, and runs exactly
//! as it always did. A program that *does* declare types is held to them.
//! This is deliberate: Rebis's whole design refuses to charge or restrict a
//! program for a shape it did not choose (`docs/SPEC.md`'s "Scope
//! discipline"), which an untyped program still gets in full — but a
//! program that opted into a promise is not merely advised when it breaks
//! one.
//!
//! **Objects are Rebis expressions, not a separate type language.** A type
//! is written using the language's own operators, recursively, so a
//! signature can describe a genuinely complex shape:
//!
//! - a bare name — `Number`, `Verdict` — the leaf case;
//! - `(-> A B)` / `(<- B A)` — the type of a *morphism itself* from `A` to
//!   `B`, for a macro that takes or returns another macro, not a value;
//! - `([Tag] A B ...)` — a tagged product of factors, `[]`'s own shape
//!   reused at the type level: a mediator declared this way is checked
//!   branch-by-branch against `A`, `B`, ...;
//! - `(* Tag A)` — `A`, marked or refined by `Tag`, `*`'s own "corrected
//!   belief" reading reused for a type that carries a qualifier.
//!
//! These nest freely — `(_ route (-> Incident ([Escalation] Severity
//! Owner)) Plan)` declares `route`'s domain as itself a *function* from
//! `Incident` to a tagged pair of `Severity` and `Owner`. See
//! `docs/CATEGORY.md` for worked examples.
//!
//! **Declaring a signature.** `(_ f A B)` declares `f : A -> B`. `_` is
//! reserved the same way `operate` and `.` already are
//! (`parse_function`/`parse_bind` refuse to define or bind it), and
//! `expand_call` expands a literal `(_ ...)` left inside a program that
//! passes its check to the free identity — costing, firing, and reporting
//! nothing beyond the refusal check itself.

use std::collections::BTreeMap;
use std::fmt;

use crate::syntax::Expr;

/// A type — an object in the category — built recursively from Rebis's own
/// operators rather than a separate type grammar. See the module docs for
/// what each shape means; [`fmt::Display`] renders an `Object` in real
/// category-theory notation (`A → B`, `Tag⟨A, B⟩`, `Tag A`) for diagnostics,
/// and [`Object::to_rebis`] renders the same object back as the literal,
/// parseable Rebis expression it was read from.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Object {
    /// A bare name — the leaf case. Composition is checked by structural
    /// equality over the whole `Object`, so two `Named` objects match only
    /// when their names match exactly.
    Named(String),
    /// `(-> A B)`, or `(<- B A)` (its dual, `(<- a b) ≡ (-> b a)` exactly —
    /// `docs/ALGEBRA.md` — read the same way at the type level): the type of
    /// a *morphism itself*, from `A` to `B`, for a macro whose parameter or
    /// answer is another macro rather than a plain value.
    Arrow(Box<Object>, Box<Object>),
    /// `([Tag] A B ...)`: a tagged product of factors — `[]`'s own product
    /// shape (`docs/CATEGORY.md`'s "`[]` as a product"), reused as a type.
    Product(String, Vec<Object>),
    /// `(* Tag A)`: `A`, marked or refined by `Tag` — `*`'s "correct what
    /// the record believes" reading, reused at the type level for "this
    /// object, qualified."
    Tagged(String, Box<Object>),
}

/// `Object`'s [`Display`] renders real category-theory notation — `→` for
/// [`Object::Arrow`], `⟨⟩` for [`Object::Product`], prefix application for
/// [`Object::Tagged`] — rather than the ASCII Rebis syntax it was parsed
/// from, so a diagnostic reads as the mathematics it is naming. The
/// correspondence, chosen for this checker specifically (Rebis's own
/// grammar keeps every glyph ASCII and does not use these symbols itself):
///
/// | Rebis source | Notation | Standard reading |
/// |---|---|---|
/// | `(-> A B)` | `A → B` | the type of a morphism from `A` to `B` |
/// | `([Tag] A B)` | `Tag⟨A, B⟩` | a tagged product (categorical product, labeled) |
/// | `(* Tag A)` | `Tag A` | `A` under a type-level marker (prefix application, as a unary type constructor) |
///
/// See `docs/CATEGORY.md`'s "Notation" section for the full account,
/// including where `→`'s associativity is made explicit with parentheses
/// below (real math convention takes `→` as right-associative — `A → B →
/// C` reads as `A → (B → C)` — so only a domain that is itself an arrow, a
/// genuinely higher-order parameter, needs its own parentheses to say so).
impl fmt::Display for Object {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Object::Named(name) => formatter.write_str(name),
            Object::Arrow(domain, codomain) => {
                if matches!(domain.as_ref(), Object::Arrow(..)) {
                    write!(formatter, "({domain}) → {codomain}")
                } else {
                    write!(formatter, "{domain} → {codomain}")
                }
            }
            Object::Product(tag, factors) => {
                write!(formatter, "{tag}⟨")?;
                for (index, factor) in factors.iter().enumerate() {
                    if index > 0 {
                        formatter.write_str(", ")?;
                    }
                    write!(formatter, "{factor}")?;
                }
                formatter.write_str("⟩")
            }
            Object::Tagged(tag, inner) => {
                if matches!(inner.as_ref(), Object::Arrow(..) | Object::Tagged(..)) {
                    write!(formatter, "{tag} ({inner})")
                } else {
                    write!(formatter, "{tag} {inner}")
                }
            }
        }
    }
}

impl Object {
    /// Render `self` back as the literal, parseable Rebis source it would
    /// have been read from — the inverse of [`parse_object`]. Used where a
    /// message needs to show a caller exactly what to write, rather than
    /// the mathematics it means; [`Display`] is for everything else.
    #[must_use]
    pub fn to_rebis(&self) -> String {
        match self {
            Object::Named(name) => name.clone(),
            Object::Arrow(domain, codomain) => {
                format!("(-> {} {})", domain.to_rebis(), codomain.to_rebis())
            }
            Object::Product(tag, factors) => {
                let factors: Vec<String> = factors.iter().map(Object::to_rebis).collect();
                format!("([{tag}] {})", factors.join(" "))
            }
            Object::Tagged(tag, inner) => format!("(* {tag} {})", inner.to_rebis()),
        }
    }
}

/// A declared morphism signature: `f : domain -> codomain`, both full
/// [`Object`] expressions.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Signature {
    /// What `f` consumes.
    pub domain: Object,
    /// What `f` answers with.
    pub codomain: Object,
    /// An optional character ceiling on `f`'s own answer: `(_ f A B MAX)`,
    /// where `MAX` is a bare unsigned integer. Orthogonal to `domain`/
    /// `codomain` on purpose — how long an answer may be is a resource
    /// constraint on a morphism's implementation, not a fact about its
    /// categorical shape, so it is carried beside the type rather than
    /// folded into `Object`'s own recursive grammar. Checked at runtime,
    /// not here: [`typecheck`] cannot know an answer's length before one
    /// exists. See `run_orchestration`'s use of this field.
    pub max_chars: Option<usize>,
}

/// One violation this checker found, reported the same way a runtime
/// diagnostic is: plainly, and naming both sides of the mismatch.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct CategoryDiagnostic {
    /// A plain-language description of which two objects failed to compose.
    pub message: String,
}

impl CategoryDiagnostic {
    fn new(message: impl Into<String>) -> Self {
        CategoryDiagnostic {
            message: message.into(),
        }
    }
}

/// The inferred type of one expression: what it consumes and what it
/// answers with, when that is knowable at all. `None` means "untyped" —
/// composes silently with anything, exactly like an ordinary Rebis value
/// composes with anything today.
type Inferred = Option<(Object, Object)>;

/// Every direct child of `expr` this checker recurses into. Mirrors
/// `tree::children` in shape (every structural form is walked), but keeps
/// its own copy: this module reasons about types, not about how a form
/// draws, and the two should stay free to diverge.
fn children(expr: &Expr) -> Vec<&Expr> {
    match expr {
        Expr::Program(items)
        | Expr::Compose(items)
        | Expr::Numeric(items)
        | Expr::Imaginary(items)
        | Expr::Concat(items)
        | Expr::Meta(items)
        | Expr::Flashback(items) => items.iter().collect(),
        Expr::Quote(inner) | Expr::Unquote(inner) | Expr::Invert(inner) => vec![inner],
        Expr::Square { mediator, branches } => {
            let mut out = Vec::with_capacity(branches.len() + 1);
            out.push(mediator.as_ref());
            out.extend(branches.iter());
            out
        }
        Expr::Dream(body)
        | Expr::Thought(body)
        | Expr::Unthought(body)
        | Expr::Load(body)
        | Expr::Effort { body, .. }
        | Expr::Model { body, .. }
        | Expr::Function { body, .. } => vec![body.as_ref()],
        Expr::Bind { value, body, .. } => vec![value.as_ref(), body.as_ref()],
        Expr::Conditional {
            condition,
            when_yes,
            when_no,
        } => vec![condition, when_yes, when_no],
        Expr::Forward(a, b) | Expr::Backflow(a, b) => vec![a.as_ref(), b.as_ref()],
        Expr::Context { context, body } => vec![context.as_ref(), body.as_ref()],
        Expr::Supersede { topic, body } => vec![topic.as_ref(), body.as_ref()],
        Expr::Invariant { check, body } => vec![check.as_ref(), body.as_ref()],
        Expr::Call { args, .. } => args.iter().collect(),
        Expr::Source
        | Expr::Prompt(_)
        | Expr::Symbol(_)
        | Expr::Identity
        | Expr::Ask
        | Expr::Import { .. } => Vec::new(),
    }
}

/// Read one type expression — a bare name, or a nested `->`/`[]`/`*` shape —
/// into an [`Object`]. `None` means `expr` is not a shape this module reads
/// as a type at all (a prompt, a plain call, ...); the declaration it
/// belongs to is then silently not recorded, the same tolerance an
/// unparseable `[]` mediator name gets elsewhere in the interpreter — this
/// checker only ever adds information, never refuses a program for a shape
/// it did not ask this module to understand.
pub(crate) fn parse_object(expr: &Expr) -> Option<Object> {
    match expr {
        Expr::Symbol(name) => Some(Object::Named(name.clone())),
        Expr::Forward(domain, codomain) => Some(Object::Arrow(
            Box::new(parse_object(domain)?),
            Box::new(parse_object(codomain)?),
        )),
        // `(<- a b) ≡ (-> b a)` exactly (docs/ALGEBRA.md) — the same
        // reading, operands pre-swapped.
        Expr::Backflow(consumer, producer) => Some(Object::Arrow(
            Box::new(parse_object(producer)?),
            Box::new(parse_object(consumer)?),
        )),
        Expr::Square { mediator, branches } => {
            let Expr::Symbol(tag) = mediator.as_ref() else {
                return None;
            };
            let factors = branches
                .iter()
                .map(parse_object)
                .collect::<Option<Vec<_>>>()?;
            Some(Object::Product(tag.clone(), factors))
        }
        Expr::Supersede { topic, body } => {
            let tag = match topic.as_ref() {
                Expr::Symbol(name) => name.clone(),
                Expr::Prompt(text) => text.clone(),
                _ => return None,
            };
            Some(Object::Tagged(tag, Box::new(parse_object(body)?)))
        }
        _ => None,
    }
}

/// Collect every `(_ f DOMAIN CODOMAIN)` declaration reachable anywhere in
/// `program`, keyed by `f`'s name. A name declared more than once keeps its
/// last declaration, the same shadowing rule `~` definitions already
/// follow.
fn collect_signatures(program: &Expr, out: &mut BTreeMap<String, Signature>) {
    if let Expr::Call { name, args } = program {
        if name == "_" {
            // Three operands: an ordinary signature. Four: the trailing one
            // is read as a character budget IF it parses as a bare unsigned
            // integer — anything else there is not guessed at, the same
            // conservatism `check_square` already applies to a mediator
            // declared over a non-product domain: a shape this reader does
            // not recognize is left undeclared rather than misread.
            let (target, domain_expr, codomain_expr, max_chars) = match args.as_slice() {
                [Expr::Symbol(target), domain_expr, codomain_expr] => {
                    (target, domain_expr, codomain_expr, None)
                }
                [Expr::Symbol(target), domain_expr, codomain_expr, Expr::Symbol(max)] => {
                    match max.parse::<usize>() {
                        Ok(max_chars) => (target, domain_expr, codomain_expr, Some(max_chars)),
                        Err(_) => return,
                    }
                }
                _ => return,
            };
            if let (Some(domain), Some(codomain)) =
                (parse_object(domain_expr), parse_object(codomain_expr))
            {
                out.insert(
                    target.clone(),
                    Signature {
                        domain,
                        codomain,
                        max_chars,
                    },
                );
            }
        }
    }
    for child in children(program) {
        collect_signatures(child, out);
    }
}

/// The declared signatures in `program`, for a host that wants to enforce
/// [`Signature::max_chars`] at runtime rather than merely read the
/// composition diagnostics [`typecheck`] reports.
///
/// A pure read of `program`, same as [`typecheck`] — no model calls, cheap
/// on a program with no `_` declarations at all (an empty map).
#[must_use]
pub fn signatures(program: &Expr) -> BTreeMap<String, Signature> {
    let mut out = BTreeMap::new();
    collect_signatures(program, &mut out);
    out
}

/// Whether `expr` is the free identity — written `(.)`, or already
/// normalized to `Expr::Identity` — the one morphism this checker treats as
/// compatible with every object on both sides, exactly as `(-> a .) ≡ a`
/// and `(-> . a) ≡ a` hold for every `a` (`docs/ALGEBRA.md`).
fn is_identity(expr: &Expr) -> bool {
    matches!(expr, Expr::Identity)
        || matches!(expr, Expr::Call { name, args } if name == "." && args.is_empty())
}

/// Infer `expr`'s own domain/codomain, recursing through composition so a
/// whole arrow chain or nested square is typed the same way one declared
/// macro call is. Diagnostics for any mismatch found along the way are
/// pushed to `out`; the returned type, when `Some`, is always the type the
/// composed expression would have *if* every check along the way had
/// passed — a best-effort type is still returned after a reported mismatch,
/// so one bad edge does not silence every check downstream of it.
fn infer(
    expr: &Expr,
    sigs: &BTreeMap<String, Signature>,
    out: &mut Vec<CategoryDiagnostic>,
) -> Inferred {
    match expr {
        Expr::Call { name, args } => {
            if is_identity(expr) {
                // A polymorphic identity has no fixed type of its own to
                // report — callers special-case it directly rather than
                // reading a signature back from here.
                return None;
            }
            for arg in args {
                infer(arg, sigs, out);
            }
            sigs.get(name)
                .map(|sig| (sig.domain.clone(), sig.codomain.clone()))
        }
        // `(<- b a) ≡ (-> a b)` exactly (docs/ALGEBRA.md), so `Backflow`
        // checks the same way as `Forward`, its operands pre-swapped.
        Expr::Forward(a, b) | Expr::Backflow(b, a) => compose(a, b, sigs, out),
        // `(% condition when_yes when_no)`: a coproduct's case analysis, and
        // the dual of `[]`'s product below. A product asks each branch to
        // answer its OWN distinct factor, combined; a coproduct asks EVERY
        // branch to answer the SAME object, because which one actually runs
        // is chosen only once, at evaluation time, and whatever composes
        // after this conditional is written against one promise, not two.
        Expr::Conditional {
            condition,
            when_yes,
            when_no,
        } => {
            infer(condition, sigs, out);
            branch_agreement(when_yes, when_no, sigs, out)
        }
        Expr::Square { mediator, branches } => {
            check_square(mediator, branches, sigs, out);
            // The square's own type, for whatever composes it further: a
            // declared mediator's codomain is exactly what leaves the
            // square, the same way any other stage's codomain is what
            // leaves it — so a `->` placed right after a `[]` gets the same
            // boundary check any other two stages get, instead of treating
            // everything the square answers with as unknowable. An
            // undeclared mediator (or one `check_square` already declined
            // to read, e.g. `(.)`) stays `None`, same as before.
            mediator_signature(mediator, sigs)
                .map(|signature| (signature.domain.clone(), signature.codomain.clone()))
        }
        // A bare name referencing a declared macro — not calling it — is a
        // reference to the MORPHISM ITSELF, unapplied: the value `review`
        // (no parens, no arguments) passed where `arbitrate`'s domain
        // declares `(-> Evidence X)` is exactly this case, and its own
        // type is that arrow object, not `X` — `review` has not run, so it
        // has not yet answered with anything of type `X`.
        Expr::Symbol(name) => {
            let signature = sigs.get(name)?;
            let morphism = Object::Arrow(
                Box::new(signature.domain.clone()),
                Box::new(signature.codomain.clone()),
            );
            Some((morphism.clone(), morphism))
        }
        _ => {
            for child in children(expr) {
                infer(child, sigs, out);
            }
            None
        }
    }
}

/// Check and infer one `(-> a b)` (or its `<-` dual, already normalized to
/// this order by the caller): the object `a` answers with must match the
/// object `b` consumes, unless either side is the identity or either side's
/// type is unknown.
fn compose(
    a: &Expr,
    b: &Expr,
    sigs: &BTreeMap<String, Signature>,
    out: &mut Vec<CategoryDiagnostic>,
) -> Inferred {
    let a_identity = is_identity(a);
    let b_identity = is_identity(b);
    let a_type = if a_identity {
        None
    } else {
        infer(a, sigs, out)
    };
    let b_type = if b_identity {
        None
    } else {
        infer(b, sigs, out)
    };

    if a_identity {
        // `(-> . b) ≡ b`: the composed type is exactly `b`'s.
        return b_type;
    }
    if b_identity {
        // `(-> a .) ≡ a`: the composed type is exactly `a`'s.
        return a_type;
    }
    match (a_type, b_type) {
        (Some((a_domain, a_codomain)), Some((b_domain, b_codomain))) => {
            if a_codomain != b_domain {
                out.push(CategoryDiagnostic::new(format!(
                    "type mismatch in `->`: expected `{b_domain}` (what the next \
                     stage consumes), found `{a_codomain}` (what the producer \
                     answers) — hint: the two sides of a composition must name \
                     the same object; declare a matching signature, or route \
                     through a stage that converts one into the other \
                     (docs/CATEGORY.md)"
                )));
            }
            Some((a_domain, b_codomain))
        }
        // Composition's domain is the first stage's; its codomain is the
        // last stage's — but `Inferred` is one (domain, codomain) pair, and
        // when either stage is undeclared, only HALF of that pair is
        // actually knowable. Returning the known side's own pair here used
        // to claim to know the other half too: `(-> known undeclared)`
        // reported the known stage's own codomain as the WHOLE chain's
        // codomain, when the real codomain is whatever the undeclared last
        // stage actually answers — invisible to this checker by
        // definition. A declared macro whose body routes its real answer
        // through one undeclared wrapper (an effort rung, a log line) was
        // then flagged for "not delivering" a promise it never had the
        // chance to break, since the wrapper's own transformation was
        // silently assumed to be the identity. `None` here is the honest
        // reading: an unknown stage anywhere in a chain makes the whole
        // chain's type unknown too, exactly as undeclared already means
        // everywhere else in this module.
        (_, _) => None,
    }
}

/// Check a `%` conditional's two branches against each other: the dual of
/// [`compose`]'s check, for the dual construct. A composition's two SIDES
/// must agree on the one object that passes between them; a coproduct's two
/// CASES must agree on the one object each of them independently answers
/// with, since only one of them ever actually runs, and the domain each case
/// itself consumes must agree for the same reason.
///
/// Identity in either branch passes the other branch's type through
/// unchanged, exactly as [`compose`] already treats an identity side, and an
/// undeclared branch makes the whole conditional's type `None` rather than
/// silently adopting the other branch's — the same lesson [`compose`]'s own
/// comment explains: a branch that is undeclared because it merely wraps its
/// answer in an effort rung must not be flagged for "not delivering" a
/// promise the checker never actually saw it make.
fn branch_agreement(
    when_yes: &Expr,
    when_no: &Expr,
    sigs: &BTreeMap<String, Signature>,
    out: &mut Vec<CategoryDiagnostic>,
) -> Inferred {
    let yes_identity = is_identity(when_yes);
    let no_identity = is_identity(when_no);
    let yes_type = if yes_identity {
        None
    } else {
        infer(when_yes, sigs, out)
    };
    let no_type = if no_identity {
        None
    } else {
        infer(when_no, sigs, out)
    };

    if yes_identity {
        return no_type;
    }
    if no_identity {
        return yes_type;
    }
    match (yes_type, no_type) {
        (Some((yes_domain, yes_codomain)), Some((no_domain, no_codomain))) => {
            if yes_codomain != no_codomain {
                out.push(CategoryDiagnostic::new(format!(
                    "type mismatch in `%`: the two branches of a conditional must \
                     answer with the same object, since only one of them actually \
                     runs — found `{yes_codomain}` when the condition holds and \
                     `{no_codomain}` when it does not — hint: a conditional is a \
                     coproduct's case analysis, and every case must honor the same \
                     promise to whatever composes after it (docs/CATEGORY.md)"
                )));
            }
            if yes_domain != no_domain {
                out.push(CategoryDiagnostic::new(format!(
                    "type mismatch in `%`: the two branches of a conditional are \
                     declared over different domains — found `{yes_domain}` when \
                     the condition holds and `{no_domain}` when it does not — the \
                     two cases of a coproduct must agree on what each consumes, the \
                     same way they must agree on what each answers (docs/CATEGORY.md)"
                )));
            }
            Some((yes_domain, yes_codomain))
        }
        (_, _) => None,
    }
}

/// The declared signature a `[]` mediator names, if any.
///
/// A mediator that actually synthesizes an answer (rather than judging
/// deterministically between the branches as-is) is written as a call —
/// `[(synthesize)]` — not a bare symbol, since a bare symbol is always read
/// as a free, deterministic judge (`pure_symbols`/`run_square`) and never
/// dispatches to a macro at all. Both shapes name a declared signature the
/// same way; `(.)`/`Expr::Identity`, the free-gather mediator
/// (`std-gather-two`), declares nothing and is silently unread here, same as
/// any other undeclared name.
fn mediator_signature<'a>(
    mediator: &Expr,
    sigs: &'a BTreeMap<String, Signature>,
) -> Option<&'a Signature> {
    let name = match mediator {
        Expr::Symbol(name) => name,
        Expr::Call { name, .. } if !is_identity(mediator) => name,
        _ => return None,
    };
    sigs.get(name)
}

/// Check a `[]` mediator whose declared domain is a product: each branch's
/// own codomain must match the corresponding factor, in source order —
/// the same order `run_square` already gives branches their `RESULT n`
/// labels in.
fn check_square(
    mediator: &Expr,
    branches: &[Expr],
    sigs: &BTreeMap<String, Signature>,
    out: &mut Vec<CategoryDiagnostic>,
) {
    for branch in branches {
        infer(branch, sigs, out);
    }
    let Some(signature) = mediator_signature(mediator, sigs) else {
        return;
    };
    // Only reachable with a name in hand, for the arity-mismatch message
    // below — `mediator_signature` already resolved it, so recover it the
    // same way rather than re-matching.
    let (Expr::Symbol(name) | Expr::Call { name, .. }) = mediator else {
        unreachable!("mediator_signature only returns Some for Symbol/Call");
    };
    let Object::Product(_, factors) = &signature.domain else {
        // Declared, but not as a product — a `[]` square is not the shape
        // this signature describes, and guessing which factor a branch was
        // meant to be would be exactly the guess this module refuses to
        // make.
        return;
    };
    if factors.len() != branches.len() {
        // A mediator declared over a different arity than it was actually
        // given branches is its own kind of mismatch, worth reporting even
        // before any branch's own type is looked at.
        out.push(CategoryDiagnostic::new(format!(
            "arity mismatch in `[]`: mediator `{name}` is declared `{}`, a \
             {}-factor product, but was given {} branch(es) — hint: add or \
             remove a branch until the count matches the declared product, \
             or correct the declaration (docs/CATEGORY.md)",
            signature.domain,
            factors.len(),
            branches.len()
        )));
        return;
    }
    for (index, (branch, expected)) in branches.iter().zip(factors).enumerate() {
        if is_identity(branch) {
            continue;
        }
        let mut branch_diagnostics = Vec::new();
        if let Some((_, actual)) = infer(branch, sigs, &mut branch_diagnostics) {
            if &actual != expected {
                out.push(CategoryDiagnostic::new(format!(
                    "type mismatch in `[]`: mediator `{name}`'s product `{}` \
                     expects `{expected}` at position {} (counting from 1), \
                     found `{actual}` — hint: the branch, in source order, \
                     must answer exactly the factor the mediator declared \
                     there (docs/CATEGORY.md)",
                    signature.domain,
                    index + 1,
                )));
            }
        }
    }
}

/// Type-check `program` against every `_` declaration it contains,
/// returning one diagnostic per composition that does not line up.
///
/// An empty result means either "every declared composition checks out" or
/// "nothing in this program declared a type at all" — both are the same
/// answer a checker that only ever adds information should give: nothing
/// was proven wrong. Called automatically by `run_orchestration` before any
/// program runs — see the module docs and `docs/CATEGORY.md` for the
/// enforcement this backs.
#[must_use]
pub fn typecheck(program: &Expr) -> Vec<CategoryDiagnostic> {
    let mut signatures = BTreeMap::new();
    collect_signatures(program, &mut signatures);
    let mut diagnostics = Vec::new();
    walk(program, &signatures, &mut diagnostics);
    diagnostics
}

/// Visit every node in `program`, checking every composition found — not
/// merely the ones reachable by following the top-level shape, since a
/// mistyped arrow nested inside an otherwise-untyped macro body should
/// still be reported.
fn walk(expr: &Expr, sigs: &BTreeMap<String, Signature>, out: &mut Vec<CategoryDiagnostic>) {
    match expr {
        Expr::Forward(..) | Expr::Backflow(..) | Expr::Square { .. } | Expr::Conditional { .. } => {
            infer(expr, sigs, out);
        }
        // A declared macro is checked against its own promise, not only at
        // its call sites: if `f` is declared `A -> B` and its body's own
        // inferred type is knowable, the body's codomain must actually be
        // `B` — a definition that structurally cannot deliver what it
        // declared is exactly as real a mismatch as a bad call site.
        // `infer` already recurses through everything `body` contains
        // (composition or not), so this both fully re-checks the body and
        // makes the extra promise-vs-delivery comparison in one pass.
        //
        // Checked against `crate::agents::normalize`'s reading of the body,
        // not the raw parsed body: an ordinary macro definition's body is a
        // QUOTED template — `'(-> (p-health) (% ...))` — and quoted source
        // stores `(p-health)` as a bare structural group of symbols, not as
        // an `Expr::Call`, because nothing at parse time yet knows `p-health`
        // names a macro. `->`/`%`/`[]` themselves parse as real structural
        // nodes even inside a quote, so a chain's own SHAPE was already
        // visible before this — what was missing is exactly what fills that
        // shape: the calls at each stage. Normalizing first is the same
        // structural reading `expand_macro` already commits to the moment
        // this body actually runs, applied one step earlier so the checker
        // sees the same calls the evaluator will.
        Expr::Function { name, body, .. } => {
            let normalized = match body.as_ref() {
                Expr::Quote(template) => crate::agents::normalize((**template).clone()),
                other => crate::agents::normalize(other.clone()),
            };
            let inferred = infer(&normalized, sigs, out);
            for child in children(body) {
                walk(child, sigs, out);
            }
            if let (Some(signature), Some((_, actual))) = (sigs.get(name), inferred) {
                if actual != signature.codomain {
                    out.push(CategoryDiagnostic::new(format!(
                        "type mismatch in definition: `{name}` is declared `{} \
                         → {}`, but its own body answers `{actual}`, not `{}` \
                         — hint: a definition is checked against its own \
                         promise, not only its call sites; correct the body, \
                         or correct the declared codomain (docs/CATEGORY.md)",
                        signature.domain, signature.codomain, signature.codomain
                    )));
                }
            }
        }
        _ => {
            for child in children(expr) {
                walk(child, sigs, out);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::agents::orchestrate;
    use crate::eval::Oracle;
    use crate::record::Record;
    use crate::syntax::parse;

    struct CountFirings(std::cell::Cell<usize>);

    impl Oracle for CountFirings {
        fn fire(&self, prompt: &str) -> Option<String> {
            self.0.set(self.0.get() + 1);
            Some(prompt.to_string())
        }
    }

    #[test]
    fn a_declaration_left_in_an_orchestrated_program_is_inert() {
        // Left in a program that actually runs (rather than stripped out
        // after `typecheck`), `(_ f A B)` must cost nothing, fire nothing,
        // and report no diagnostic — the same "genuinely inert" claim
        // `docs/CATEGORY.md` makes. The one real prompt in this program
        // must still be the only thing that fires.
        let expr = parse(r#"((_ f A B) "the real work")"#).unwrap();
        let mut record = Record::from_texts::<&str>(&[]);
        let oracle = CountFirings(std::cell::Cell::new(0));
        let result = orchestrate(&expr, &mut record, &oracle);
        assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
        assert_eq!(oracle.0.get(), 1);
        assert_eq!(result.output.as_deref(), Some("the real work"));
    }

    #[test]
    fn a_declared_type_mismatch_refuses_to_run_at_all() {
        // Enforcement, not merely advice: a program that opted into `_`
        // declarations and then violated one is refused outright before
        // `orchestrate` constructs an engine — nothing fires, the same
        // "measure before you spend" discipline `RuntimeLimits` already
        // gives budgets.
        let expr = parse(
            r#"
              ((_ f Number Verdict) (_ g Report Summary)
               (~ f (x) "f") (~ g (x) "g")
               (-> (f 1) (g 2)))
            "#,
        )
        .unwrap();
        let mut record = Record::from_texts::<&str>(&[]);
        let oracle = CountFirings(std::cell::Cell::new(0));
        let result = orchestrate(&expr, &mut record, &oracle);
        assert_eq!(oracle.0.get(), 0, "a refused run must fire nothing");
        assert_eq!(result.output, None);
        assert!(result.firings.is_empty());
        assert_eq!(result.diagnostics.len(), 1);
        assert!(
            matches!(
                &result.diagnostics[0],
                crate::agents::RuntimeDiagnostic::TypeMismatch { message }
                    if message.contains("Verdict") && message.contains("Report")
            ),
            "{:?}",
            result.diagnostics
        );
    }

    #[test]
    fn the_declaration_head_cannot_be_redefined_or_rebound() {
        assert!(parse("(~ _ (a b c) a)").is_err());
        assert!(parse("(= _ \"x\" _)").is_err());
    }

    fn check(source: &str) -> Vec<String> {
        let expr = parse(source).unwrap_or_else(|error| panic!("{source}: {error}"));
        typecheck(&expr)
            .into_iter()
            .map(|diagnostic| diagnostic.message)
            .collect()
    }

    #[test]
    fn an_untyped_program_never_reports_anything() {
        assert!(check(r#"(-> "a" "b")"#).is_empty());
        assert!(check(r#"(-> (-> "a" "b") "c")"#).is_empty());
        assert!(check(r#"([judge] "a" "b")"#).is_empty());
    }

    #[test]
    fn a_matching_composition_reports_nothing() {
        let source = r#"
          ((_ f Number Verdict)
           (_ g Verdict Report)
           (~ f (x) "f")
           (~ g (x) "g")
           (-> (f 1) (g 2)))
        "#;
        assert!(check(source).is_empty());
    }

    #[test]
    fn a_mismatched_composition_is_reported() {
        let source = r#"
          ((_ f Number Verdict)
           (_ g Report Summary)
           (~ f (x) "f")
           (~ g (x) "g")
           (-> (f 1) (g 2)))
        "#;
        let diagnostics = check(source);
        assert_eq!(diagnostics.len(), 1);
        assert!(diagnostics[0].contains("Verdict"), "{diagnostics:?}");
        assert!(diagnostics[0].contains("Report"), "{diagnostics:?}");
    }

    #[test]
    fn a_declared_macros_own_promise_is_not_falsely_broken_by_an_undeclared_wrapper() {
        // A composition's codomain is the LAST stage's — but when that last
        // stage is undeclared (an effort wrapper, a log line, anything a
        // caller chose not to type), the whole chain's type is unknown, not
        // silently equal to whatever the earlier, declared stage answered.
        // `f`'s own declared codomain here (Verdict) is entirely different
        // from what its first internal stage (`step`) answers (Measurement)
        // — correctly so, since `wrap` is what actually produces the real
        // answer, and `wrap` is deliberately undeclared. This used to be
        // reported as `f` failing to deliver its own promise, when in truth
        // nothing about `f`'s body is actually knowable past `step`.
        let source = r#"
          ((_ step X Measurement)
           (_ f Built Verdict)
           (~ step (x) "s")
           (~ f (built) (-> (step) (wrap "judge")))
           (f 1))
        "#;
        assert!(check(source).is_empty(), "{:?}", check(source));
    }

    #[test]
    fn a_mismatch_inside_a_quoted_macro_body_is_reported() {
        // Every ordinary Rebis macro is written `'(...)` — a quoted template
        // — because that is what parameter substitution needs. Inside a
        // quote, `(g 2)` parses as a bare structural group of two symbols,
        // not as `Expr::Call`, because nothing at parse time yet knows `g`
        // names a macro rather than a value. Without normalizing the body
        // first, this checker would never see the call at all and would
        // report nothing regardless of what `g` was declared — silence that
        // looks identical to "checked and fine." This is the shape every
        // real declared macro in a real program is actually written in;
        // `a_mismatched_composition_is_reported` above uses an unquoted body
        // only for test brevity, which is exactly what let this gap through
        // unnoticed.
        let source = r#"
          ((_ f Number Verdict)
           (_ g Verdict Report)
           (_ h Number Report)
           (~ f (x) '"f")
           (~ g (x) '"g")
           (~ h (x) '(-> (f ,x) (g ,x))))
        "#;
        assert!(check(source).is_empty(), "{:?}", check(source));

        let mismatched = r#"
          ((_ f Number Verdict)
           (_ g Report Summary)
           (_ h Number Summary)
           (~ f (x) '"f")
           (~ g (x) '"g")
           (~ h (x) '(-> (f ,x) (g ,x))))
        "#;
        let diagnostics = check(mismatched);
        assert_eq!(diagnostics.len(), 1, "{diagnostics:?}");
        assert!(diagnostics[0].contains("Verdict"), "{diagnostics:?}");
        assert!(diagnostics[0].contains("Report"), "{diagnostics:?}");
    }

    #[test]
    fn a_quoted_bodys_own_codomain_is_checked_against_its_declaration() {
        // The other half of the same gap: `walk`'s "a definition is checked
        // against its own promise" comparison reads the body's INFERRED
        // codomain, which was always `None` for a quoted body before
        // normalizing it first — so a macro declared to answer one thing
        // and structurally certain to answer another was never actually
        // caught, only a bad CALL SITE was.
        let source = r#"
          ((_ g Verdict Report)
           (_ f Number Report)
           (~ g (x) '"g")
           (~ f (x) '(g ,x)))
        "#;
        assert!(check(source).is_empty(), "{:?}", check(source));

        let source = r#"
          ((_ g Verdict Report)
           (_ f Number Summary)
           (~ g (x) '"g")
           (~ f (x) '(g ,x)))
        "#;
        let diagnostics = check(source);
        assert_eq!(diagnostics.len(), 1, "{diagnostics:?}");
        assert!(diagnostics[0].contains("Summary"), "{diagnostics:?}");
        assert!(diagnostics[0].contains("Report"), "{diagnostics:?}");
    }

    #[test]
    fn percent_is_a_coproducts_case_analysis() {
        // The dual of `[]`'s product check: `[]` asks each branch to answer
        // its OWN distinct factor; `%` asks EVERY branch to answer the SAME
        // object, since only one of them ever actually runs and whatever
        // composes after this conditional is written against one promise.
        let matching = r#"
          ((_ yes X Verdict) (_ no X Verdict)
           (~ yes (x) '"y") (~ no (x) '"n")
           (~ h (v) '(% ,v (yes v) (no v))))
        "#;
        assert!(check(matching).is_empty(), "{:?}", check(matching));

        let mismatched_codomain = r#"
          ((_ yes X Verdict) (_ no X Report)
           (~ yes (x) '"y") (~ no (x) '"n")
           (~ h (v) '(% ,v (yes v) (no v))))
        "#;
        let diagnostics = check(mismatched_codomain);
        assert_eq!(diagnostics.len(), 1, "{diagnostics:?}");
        assert!(diagnostics[0].contains("`%`"), "{diagnostics:?}");
        assert!(diagnostics[0].contains("Verdict"), "{diagnostics:?}");
        assert!(diagnostics[0].contains("Report"), "{diagnostics:?}");

        let mismatched_domain = r#"
          ((_ yes X Verdict) (_ no Y Verdict)
           (~ yes (x) '"y") (~ no (x) '"n")
           (~ h (v) '(% ,v (yes v) (no v))))
        "#;
        let diagnostics = check(mismatched_domain);
        assert_eq!(diagnostics.len(), 1, "{diagnostics:?}");
        assert!(diagnostics[0].contains('X'), "{diagnostics:?}");
        assert!(diagnostics[0].contains('Y'), "{diagnostics:?}");
    }

    #[test]
    fn percent_with_an_undeclared_branch_reports_nothing() {
        // The same lesson `compose`'s own fallback teaches, applied to the
        // dual construct: a branch that is undeclared because it merely logs
        // or wraps its answer must not be flagged for "disagreeing" with a
        // declared sibling branch — its own type is genuinely unknown, not
        // silently equal to the identity.
        let source = r#"
          ((_ yes X Verdict)
           (~ yes (x) '"y")
           (~ h (v) '(% ,v (yes v) (log v))))
        "#;
        assert!(check(source).is_empty(), "{:?}", check(source));
    }

    #[test]
    fn a_three_stage_chain_checks_every_boundary() {
        let good = r#"
          ((_ f A B) (_ g B C) (_ h C D)
           (~ f (x) "f") (~ g (x) "g") (~ h (x) "h")
           (-> (f 1) (g 2) (h 3)))
        "#;
        assert!(check(good).is_empty());

        let bad = r#"
          ((_ f A B) (_ g X C) (_ h C D)
           (~ f (x) "f") (~ g (x) "g") (~ h (x) "h")
           (-> (f 1) (g 2) (h 3)))
        "#;
        assert_eq!(check(bad).len(), 1);
    }

    #[test]
    fn backflow_checks_in_its_own_argument_order() {
        // `(<- b a) ≡ (-> a b)`, so the SAME pair mismatches or matches
        // exactly the way the forward form would.
        let mismatched = r#"
          ((_ f A B) (_ g X C)
           (~ f (x) "f") (~ g (x) "g")
           (<- (g 2) (f 1)))
        "#;
        assert_eq!(check(mismatched).len(), 1);

        let matched = r#"
          ((_ f A B) (_ g B C)
           (~ f (x) "f") (~ g (x) "g")
           (<- (g 2) (f 1)))
        "#;
        assert!(check(matched).is_empty());
    }

    #[test]
    fn the_identity_composes_with_anything_on_either_side() {
        let source = r#"
          ((_ f A B)
           (~ f (x) "f")
           (-> (f 1) (.)))
        "#;
        assert!(check(source).is_empty());

        let source_other_side = r#"
          ((_ f A B)
           (~ f (x) "f")
           (-> (.) (f 1)))
        "#;
        assert!(check(source_other_side).is_empty());
    }

    #[test]
    fn a_product_mediator_checks_each_branch_against_its_factor() {
        let good = r#"
          ((_ left Number A)
           (_ right Number B)
           (_ merge ([pair] A B) X)
           (~ left (x) "l") (~ right (x) "r")
           ([merge] (left 1) (right 2)))
        "#;
        assert!(check(good).is_empty());

        let bad = r#"
          ((_ left Number A)
           (_ right Number Q)
           (_ merge ([pair] A B) X)
           (~ left (x) "l") (~ right (x) "r")
           ([merge] (left 1) (right 2)))
        "#;
        assert_eq!(check(bad).len(), 1);
    }

    #[test]
    fn a_call_headed_mediator_is_checked_the_same_way_a_symbol_mediator_is() {
        // `[(synthesize)]`, not `[synthesize]`: a bare symbol is always a
        // free deterministic judge (`pure_symbols`) and never dispatches to
        // a macro, so a mediator that actually synthesizes an answer must
        // be written as a call. The product check reads a declared name the
        // same way regardless of which shape it was written in.
        let good = r#"
          ((_ left Number A) (_ right Number B) (_ synth ([pair] A B) X)
           (~ left (x) "l") (~ right (x) "r") (~ synth () "s")
           ([(synth)] (left 1) (right 2)))
        "#;
        assert!(check(good).is_empty());

        let bad = r#"
          ((_ left Number A) (_ right Number Q) (_ synth ([pair] A B) X)
           (~ left (x) "l") (~ right (x) "r") (~ synth () "s")
           ([(synth)] (left 1) (right 2)))
        "#;
        assert_eq!(check(bad).len(), 1);
    }

    #[test]
    fn a_product_mediator_reports_an_arity_mismatch() {
        let source = r#"
          ((_ merge ([pair] A B) X)
           ([merge] "one"))
        "#;
        let diagnostics = check(source);
        assert_eq!(diagnostics.len(), 1);
        assert!(diagnostics[0].contains('2'), "{diagnostics:?}");
        assert!(diagnostics[0].contains('1'), "{diagnostics:?}");
    }

    #[test]
    fn a_definition_that_cannot_deliver_its_own_declared_codomain_is_reported() {
        let source = r#"
          ((_ f A B) (_ h X Y)
           (~ h (x) "h")
           (~ f (x) (h 1)))
        "#;
        let diagnostics = check(source);
        assert_eq!(diagnostics.len(), 1);
        assert!(diagnostics[0].contains('B'), "{diagnostics:?}");
        assert!(diagnostics[0].contains('Y'), "{diagnostics:?}");
    }

    #[test]
    fn a_definition_that_delivers_its_declared_codomain_is_silent() {
        let source = r#"
          ((_ f A B) (_ h X B)
           (~ h (x) "h")
           (~ f (x) (h 1)))
        "#;
        assert!(check(source).is_empty());
    }

    #[test]
    fn a_mistyped_arrow_nested_inside_an_untyped_wrapper_is_still_found() {
        let source = r#"
          ((_ f A B) (_ g X C)
           (~ f (x) "f") (~ g (x) "g")
           (+ "context" (-> (f 1) (g 2))))
        "#;
        assert_eq!(check(source).len(), 1);
    }

    // ── complex types: ->/[]/* nested as type expressions ──────────────

    #[test]
    fn a_higher_order_domain_is_parsed_and_checked() {
        // `apply-twice : (-> A A) -> A` — apply-twice takes a MORPHISM from
        // A to A (not a value) and answers with an A.
        let source = r#"
          ((_ apply-twice (-> A A) A)
           (_ step A A)
           (~ step (x) "step")
           (~ apply-twice (worker) "applied"))
        "#;
        assert!(check(source).is_empty());
    }

    #[test]
    fn a_tagged_product_composes_with_a_matching_tagged_consumer() {
        let source = r#"
          ((_ classify Incident ([Escalation] Severity Owner))
           (_ route ([Escalation] Severity Owner) Plan)
           (~ classify (x) "c")
           (~ route (x) "r")
           (-> (classify 1) (route 2)))
        "#;
        assert!(check(source).is_empty());
    }

    #[test]
    fn a_squares_declared_codomain_is_checked_against_the_next_stage() {
        // `synth`'s declared codomain (Assessment) must match `decide`'s
        // declared domain (Report, deliberately wrong here) - the boundary
        // right after a `[]`, which `infer`'s Square arm used to report as
        // `None` and therefore never check at all.
        let source = r#"
          ((_ gather-a Repo Diff)
           (_ gather-b Repo TestReport)
           (_ synth ([Findings] Diff TestReport) Assessment)
           (_ decide Report Verdict)
           (~ gather-a (x) "a")
           (~ gather-b (x) "b")
           (~ synth () "s")
           (~ decide () "d")
           (-> ([(synth)] (gather-a 1) (gather-b 1)) (decide)))
        "#;
        let diagnostics = check(source);
        assert_eq!(diagnostics.len(), 1, "{diagnostics:?}");
        assert!(diagnostics[0].contains("Assessment"), "{diagnostics:?}");
        assert!(diagnostics[0].contains("Report"), "{diagnostics:?}");
    }

    #[test]
    fn a_square_whose_declared_codomain_matches_the_next_stage_is_silent() {
        let source = r#"
          ((_ gather-a Repo Diff)
           (_ gather-b Repo TestReport)
           (_ synth ([Findings] Diff TestReport) Assessment)
           (_ decide Assessment Verdict)
           (~ gather-a (x) "a")
           (~ gather-b (x) "b")
           (~ synth () "s")
           (~ decide () "d")
           (-> ([(synth)] (gather-a 1) (gather-b 1)) (decide)))
        "#;
        assert!(check(source).is_empty());
    }

    #[test]
    fn a_tagged_product_does_not_compose_with_a_differently_tagged_consumer() {
        // Same factors, different tag: [Escalation] and [Bundle] are
        // different objects, exactly as two differently-named `Object`s
        // are — a tag is part of the type, not decoration on it.
        let source = r#"
          ((_ classify Incident ([Escalation] Severity Owner))
           (_ route ([Bundle] Severity Owner) Plan)
           (~ classify (x) "c")
           (~ route (x) "r")
           (-> (classify 1) (route 2)))
        "#;
        assert_eq!(check(source).len(), 1);
    }

    #[test]
    fn a_tagged_type_composes_only_with_the_same_tag() {
        // `(* Verified A)` — A, marked Verified — is a different object
        // from bare `A`.
        let source = r#"
          ((_ f X (* Verified A))
           (_ g A Y)
           (~ f (x) "f") (~ g (x) "g")
           (-> (f 1) (g 2)))
        "#;
        assert_eq!(check(source).len(), 1);

        let matched = r#"
          ((_ f X (* Verified A))
           (_ g (* Verified A) Y)
           (~ f (x) "f") (~ g (x) "g")
           (-> (f 1) (g 2)))
        "#;
        assert!(check(matched).is_empty());
    }

    #[test]
    fn a_deeply_nested_type_expression_is_read_correctly() {
        // f : (-> A ([Pair] B (* Marked C))) -> D — a function taking a
        // MORPHISM from A to a tagged pair (B, marked-C), answering D.
        let source = r#"
          ((_ f (-> A ([Pair] B (* Marked C))) D)
           (~ f (worker) "f"))
        "#;
        assert!(check(source).is_empty());
        // The declaration itself must have parsed into the nested shape,
        // not silently failed to one that reports nothing for the wrong
        // reason: confirm by composing a producer whose CODOMAIN is that
        // same nested shape into `f`, whose DOMAIN is that shape — must
        // match exactly, three levels down, or must not.
        let matching = r#"
          ((_ f (-> A ([Pair] B (* Marked C))) D)
           (_ produce Number (-> A ([Pair] B (* Marked C))))
           (~ f (worker) "f") (~ produce (x) "p")
           (-> (produce 1) (f 2)))
        "#;
        assert!(check(matching).is_empty());

        let mismatched_leaf = r#"
          ((_ f (-> A ([Pair] B (* Marked C))) D)
           (_ produce Number (-> A ([Pair] B (* Different C))))
           (~ f (worker) "f") (~ produce (x) "p")
           (-> (produce 1) (f 2)))
        "#;
        assert_eq!(check(mismatched_leaf).len(), 1);
    }

    /// `arbitrate`'s domain, five constructors deep: a `Panel`-tagged
    /// product of two identical higher-order reviewer morphisms and one
    /// pre-certified verdict, answering a notarized receipt. Every
    /// constructor this module has — `Named`, `Arrow`, `Product`,
    /// `Tagged` — appears at least twice, nested inside one another, in
    /// one declaration.
    const ARBITRATE_SIGNATURE: &str = r"
      (_ arbitrate
         ([Panel]
           (-> Evidence (* PeerReviewed ([Finding] Claim Confidence)))
           (-> Evidence (* PeerReviewed ([Finding] Claim Confidence)))
           (* Certified ([Verdict] Ruling Rationale)))
         (* Notarized ([Receipt] Signature Timestamp)))
    ";

    #[test]
    fn a_hypercomplex_signature_parses_and_a_matching_call_typechecks() {
        // The first two factors are declared `(-> Evidence X)` — a
        // MORPHISM, not a value — so `review` is passed bare, by name,
        // unapplied; the third factor is a plain tagged value, so
        // `pre-certify` is actually called.
        let source = format!(
            r#"
              ({ARBITRATE_SIGNATURE}
               (_ review Evidence (* PeerReviewed ([Finding] Claim Confidence)))
               (_ pre-certify Evidence (* Certified ([Verdict] Ruling Rationale)))
               (~ review (e) "review") (~ pre-certify (e) "certify") (~ arbitrate (panel) "rule")
               ([(arbitrate)] review review (pre-certify 3)))
            "#
        );
        assert!(check(&source).is_empty());
    }

    #[test]
    fn a_mismatch_five_levels_deep_inside_a_hypercomplex_signature_is_still_caught() {
        // Second reviewer's OWN declared arrow answers `([Finding] Claim
        // Certainty)` — `Certainty`, not `Confidence` — a mismatch buried
        // inside an Arrow inside a Tagged inside a Product inside the
        // declared domain's own Product. Nothing about the shape being
        // large hides the one factor that disagrees.
        let source = format!(
            r#"
              ({ARBITRATE_SIGNATURE}
               (_ review Evidence (* PeerReviewed ([Finding] Claim Confidence)))
               (_ review-alt Evidence (* PeerReviewed ([Finding] Claim Certainty)))
               (_ pre-certify Evidence (* Certified ([Verdict] Ruling Rationale)))
               (~ review (e) "review") (~ review-alt (e) "review")
               (~ pre-certify (e) "certify") (~ arbitrate (panel) "rule")
               ([(arbitrate)] review review-alt (pre-certify 3)))
            "#
        );
        let diagnostics = check(&source);
        assert_eq!(diagnostics.len(), 1, "{diagnostics:?}");
        assert!(diagnostics[0].contains("Confidence"), "{diagnostics:?}");
        assert!(diagnostics[0].contains("Certainty"), "{diagnostics:?}");
    }
}
