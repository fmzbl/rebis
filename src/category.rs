//! A minimal, opt-in category-theoretic type checker over Rebis programs.
//!
//! Rebis's `->`/`<-` are a proven monoid — associative, with `(.)` as a real
//! identity (`docs/ALGEBRA.md`) — which is precisely the structure a
//! category's morphisms and composition already have. This module does not
//! change that structure or add to it; it names what is already there and
//! lets a caller who wants one declare *objects* (named types) for the
//! macros they write, then checks that every `->`/`<-` composition and every
//! `[]` product actually lines up, before a single model call is made.
//!
//! **Opt-in and additive.** An ordinary Rebis program with no `category`
//! declarations produces no diagnostics at all — every expression with an
//! unknown or undeclared type is treated as compatible with everything,
//! never flagged. This is deliberate: Rebis's whole design refuses to charge
//! or restrict a program for a shape it did not choose (`docs/SPEC.md`'s
//! "Scope discipline"), and a type checker that rejected untyped code would
//! violate that on day one. A mismatch is only ever reported between two
//! sides that both declared a type and disagree.
//!
//! **What an object is.** Just a name — `Number`, `Verdict`, `Patch` — not a
//! structured type language with variables, generics, or inference. This is
//! the same choice `[]`'s free-form mediator names already made: enough
//! structure to catch a real mismatch, none of the machinery a language
//! whose values are model answers has no use for.
//!
//! **The two composition shapes this checks**, matching Rebis's own two
//! composition operators exactly:
//!
//! - `->`/`<-` — sequential composition. `f : A -> B` followed by `g : B ->
//!   C` composes to `A -> C`; `f : A -> B` followed by `h : D -> E` where `B
//!   ≠ D` is reported.
//! - `[]` — product composition. A mediator declared `m : (A B) -> C` over
//!   two branches expects the first to answer as an `A` and the second as a
//!   `B`; a branch whose own declared codomain disagrees is reported.
//!
//! **Declaring a signature.** `(category f A B)` declares `f : A -> B` (a
//! macro of one semantic input, one output — the ordinary case); `(category
//! f (A B) C)` declares `f : (A × B) -> C`, a macro over a product, the
//! shape a `[]` mediator has. `category` is reserved the same way `operate`
//! and `.` already are, and is read only by [`typecheck`] — but a
//! declaration left inside a program that is actually run is genuinely
//! inert: `expand_call` expands it to the free identity, so it fires
//! nothing, costs nothing, and reports no diagnostic. No new token and no
//! grammar change; the checker itself is a read of the same `Expr` tree the
//! parser already builds.

use std::collections::BTreeMap;

use crate::syntax::Expr;

/// The name of an object (type) in the category — a tag, not a structured
/// type. Composition is checked by name equality alone.
pub type Object = String;

/// A declared morphism signature: `f : domain -> codomain`. `domain` holds
/// more than one object only for a product morphism, the shape a `[]`
/// mediator's declared signature has.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Signature {
    /// The object(s) `f` consumes — one, ordinarily; more than one only for
    /// a declared product morphism (a `[]` mediator's shape).
    pub domain: Vec<Object>,
    /// The single object `f` answers with. Every Rebis form answers with
    /// exactly one value, so a codomain is never a product.
    pub codomain: Object,
}

impl Signature {
    /// The ordinary, one-argument case: `domain -> codomain`.
    #[must_use]
    pub fn arrow(domain: impl Into<Object>, codomain: impl Into<Object>) -> Self {
        Signature {
            domain: vec![domain.into()],
            codomain: codomain.into(),
        }
    }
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
type Inferred = Option<(Vec<Object>, Object)>;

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

/// Collect every `(category f A B)` / `(category f (A B) C)` declaration
/// reachable anywhere in `program`, keyed by `f`'s name. A name declared
/// more than once keeps its last declaration, the same shadowing rule
/// `~` definitions already follow.
fn collect_signatures(program: &Expr, out: &mut BTreeMap<String, Signature>) {
    if let Expr::Call { name, args } = program {
        if name == "category" {
            if let Some(signature) = parse_declaration(args) {
                if let Some(Expr::Symbol(target)) = args.first() {
                    out.insert(target.clone(), signature);
                }
            }
        }
    }
    for child in children(program) {
        collect_signatures(child, out);
    }
}

/// Read a `category` call's own operands into a [`Signature`], accepting
/// both the plain `(f A B)` and product `(f (A B) C)` shapes. Anything else
/// — wrong arity, a non-symbol object name — is silently not a declaration,
/// the same tolerance an unrecognised `[]` mediator name gets elsewhere:
/// this checker only ever adds information, never refuses a program for a
/// shape it did not ask this module to understand.
fn parse_declaration(args: &[Expr]) -> Option<Signature> {
    match args {
        [Expr::Symbol(_), Expr::Symbol(domain), Expr::Symbol(codomain)] => Some(Signature {
            domain: vec![domain.clone()],
            codomain: codomain.clone(),
        }),
        // `(A B)` in unquoted operand position parses as a call — `A`
        // heading it, `B` as its one argument — the same application
        // reading every other bare parenthesized group gets. A product
        // domain's factors are read back out of exactly that shape.
        [Expr::Symbol(_), Expr::Call { name: head, args: rest }, Expr::Symbol(codomain)] => {
            let mut domain = vec![head.clone()];
            for factor in rest {
                match factor {
                    Expr::Symbol(name) => domain.push(name.clone()),
                    _ => return None,
                }
            }
            Some(Signature {
                domain,
                codomain: codomain.clone(),
            })
        }
        _ => None,
    }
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
fn infer(expr: &Expr, sigs: &BTreeMap<String, Signature>, out: &mut Vec<CategoryDiagnostic>) -> Inferred {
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
            sigs.get(name).map(|sig| (sig.domain.clone(), sig.codomain.clone()))
        }
        // `(<- b a) ≡ (-> a b)` exactly (docs/ALGEBRA.md), so `Backflow`
        // checks the same way as `Forward`, its operands pre-swapped.
        Expr::Forward(a, b) | Expr::Backflow(b, a) => compose(a, b, sigs, out),
        Expr::Square { mediator, branches } => {
            check_square(mediator, branches, sigs, out);
            None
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
    let a_type = if a_identity { None } else { infer(a, sigs, out) };
    let b_type = if b_identity { None } else { infer(b, sigs, out) };

    if a_identity {
        // `(-> . b) ≡ b`: the composed type is exactly `b`'s.
        return b_type;
    }
    if b_identity {
        // `(-> a .) ≡ a`: the composed type is exactly `a`'s.
        return a_type;
    }
    match (&a_type, &b_type) {
        (Some((a_domain, a_codomain)), Some((b_domain, _))) => {
            // Sequential composition expects `b` to be an ordinary,
            // one-argument morphism; a `b` declared over a product is a
            // `[]` mediator's shape, not an arrow's, and is left unchecked
            // here rather than guessed at.
            if let [only] = b_domain.as_slice() {
                if only != a_codomain {
                    out.push(CategoryDiagnostic::new(format!(
                        "cannot compose: the producer answers as `{a_codomain}`, \
                         but the consumer expects `{only}`"
                    )));
                }
            }
            b_type.map(|(_, b_codomain)| (a_domain.clone(), b_codomain))
        }
        _ => a_type.or(b_type),
    }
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
    let Expr::Symbol(name) = mediator else {
        return;
    };
    let Some(signature) = sigs.get(name) else {
        return;
    };
    if signature.domain.len() != branches.len() {
        // A mediator declared over a different arity than it was actually
        // given branches is its own kind of mismatch, worth reporting even
        // before any branch's own type is looked at.
        out.push(CategoryDiagnostic::new(format!(
            "mediator `{name}` is declared over {} object(s) but was given {} branch(es)",
            signature.domain.len(),
            branches.len()
        )));
        return;
    }
    for (branch, expected) in branches.iter().zip(&signature.domain) {
        if is_identity(branch) {
            continue;
        }
        let mut branch_diagnostics = Vec::new();
        if let Some((_, actual)) = infer(branch, sigs, &mut branch_diagnostics) {
            if &actual != expected {
                out.push(CategoryDiagnostic::new(format!(
                    "mediator `{name}` expects `{expected}` here, but this branch answers as `{actual}`"
                )));
            }
        }
    }
}

/// Type-check `program` against every `category` declaration it contains,
/// returning one diagnostic per composition that does not line up.
///
/// An empty result means either "every declared composition checks out" or
/// "nothing in this program declared a type at all" — both are the same
/// answer a checker that only ever adds information should give: nothing
/// was proven wrong.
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
        Expr::Forward(..) | Expr::Backflow(..) | Expr::Square { .. } => {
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
        Expr::Function { name, body, .. } => {
            let inferred = infer(body, sigs, out);
            if let (Some(signature), Some((_, actual))) = (sigs.get(name), inferred) {
                if actual != signature.codomain {
                    out.push(CategoryDiagnostic::new(format!(
                        "`{name}` is declared to answer as `{}`, but its own body answers as `{actual}`",
                        signature.codomain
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
    fn a_category_declaration_left_in_an_orchestrated_program_is_inert() {
        // Left in a program that actually runs (rather than stripped out
        // after `typecheck`), `(category f A B)` must cost nothing, fire
        // nothing, and report no diagnostic — the same "genuinely inert"
        // claim `docs/CATEGORY.md` makes. The one real prompt in this
        // program must still be the only thing that fires.
        let expr = parse(r#"((category f A B) "the real work")"#).unwrap();
        let mut record = Record::from_texts::<&str>(&[]);
        let oracle = CountFirings(std::cell::Cell::new(0));
        let result = orchestrate(&expr, &mut record, &oracle);
        assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
        assert_eq!(oracle.0.get(), 1);
        assert_eq!(result.output.as_deref(), Some("the real work"));
    }

    #[test]
    fn category_cannot_be_redefined_or_rebound() {
        assert!(parse("(~ category (a b c) a)").is_err());
        assert!(parse("(= category \"x\" category)").is_err());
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
          ((category f Number Verdict)
           (category g Verdict Report)
           (~ f (x) "f")
           (~ g (x) "g")
           (-> (f 1) (g 2)))
        "#;
        assert!(check(source).is_empty());
    }

    #[test]
    fn a_mismatched_composition_is_reported() {
        let source = r#"
          ((category f Number Verdict)
           (category g Report Summary)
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
    fn a_three_stage_chain_checks_every_boundary() {
        let good = r#"
          ((category f A B) (category g B C) (category h C D)
           (~ f (x) "f") (~ g (x) "g") (~ h (x) "h")
           (-> (f 1) (g 2) (h 3)))
        "#;
        assert!(check(good).is_empty());

        let bad = r#"
          ((category f A B) (category g X C) (category h C D)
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
          ((category f A B) (category g X C)
           (~ f (x) "f") (~ g (x) "g")
           (<- (g 2) (f 1)))
        "#;
        assert_eq!(check(mismatched).len(), 1);

        let matched = r#"
          ((category f A B) (category g B C)
           (~ f (x) "f") (~ g (x) "g")
           (<- (g 2) (f 1)))
        "#;
        assert!(check(matched).is_empty());
    }

    #[test]
    fn the_identity_composes_with_anything_on_either_side() {
        let source = r#"
          ((category f A B)
           (~ f (x) "f")
           (-> (f 1) (.)))
        "#;
        assert!(check(source).is_empty());

        let source_other_side = r#"
          ((category f A B)
           (~ f (x) "f")
           (-> (.) (f 1)))
        "#;
        assert!(check(source_other_side).is_empty());
    }

    #[test]
    fn a_product_mediator_checks_each_branch_against_its_factor() {
        let good = r#"
          ((category left Number A)
           (category right Number B)
           (category merge (A B) X)
           (~ left (x) "l") (~ right (x) "r")
           ([merge] (left 1) (right 2)))
        "#;
        assert!(check(good).is_empty());

        let bad = r#"
          ((category left Number A)
           (category right Number Q)
           (category merge (A B) X)
           (~ left (x) "l") (~ right (x) "r")
           ([merge] (left 1) (right 2)))
        "#;
        assert_eq!(check(bad).len(), 1);
    }

    #[test]
    fn a_product_mediator_reports_an_arity_mismatch() {
        let source = r#"
          ((category merge (A B) X)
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
          ((category f A B) (category h X Y)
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
          ((category f A B) (category h X B)
           (~ h (x) "h")
           (~ f (x) (h 1)))
        "#;
        assert!(check(source).is_empty());
    }

    #[test]
    fn a_mistyped_arrow_nested_inside_an_untyped_wrapper_is_still_found() {
        let source = r#"
          ((category f A B) (category g X C)
           (~ f (x) "f") (~ g (x) "g")
           (+ "context" (-> (f 1) (g 2))))
        "#;
        assert_eq!(check(source).len(), 1);
    }
}
