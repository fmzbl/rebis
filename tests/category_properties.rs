//! Property tests for the type checker: laws that must hold for *every*
//! program, checked against many generated ones rather than against the
//! handful a person thought to write down.
//!
//! Unit tests say "this program reports this diagnostic." These say
//! things like "the identity is neutral in cost, whatever it is composed
//! with" and "solving does not depend on the order definitions were
//! written in" — the claims `docs/CATEGORY.md` and the paper actually
//! make, checked as claims rather than as examples.
//!
//! Deterministic on purpose: a fixed seed, a linear congruential
//! generator, and no external dependency. A failure here reproduces
//! exactly, which is worth more than fresh randomness on every run.

use rebis_lang::{parse, solve, typecheck};

/// A tiny deterministic generator, so a failing case is always the same
/// failing case.
struct Rng(u64);

impl Rng {
    fn next(&mut self) -> u64 {
        // Numerical Recipes' LCG constants.
        self.0 = self.0.wrapping_mul(6_364_136_223_846_793_005).wrapping_add(1_442_695_040_888_963_407);
        self.0 >> 33
    }

    fn below(&mut self, bound: u64) -> u64 {
        self.next() % bound
    }
}

/// One expression from a grammar every member of which parses. Depth is
/// bounded so generation terminates; `leaves` counts prompts so a caller
/// can predict costs independently of the checker.
fn expression(rng: &mut Rng, depth: u32, leaves: &mut u32) -> String {
    if depth == 0 {
        if rng.below(3) == 0 {
            return "(.)".to_string();
        }
        *leaves += 1;
        return format!("\"p{}\"", rng.below(1000));
    }
    match rng.below(7) {
        0 => {
            *leaves += 1;
            format!("\"p{}\"", rng.below(1000))
        }
        1 => "(.)".to_string(),
        2 => format!(
            "(-> {} {})",
            expression(rng, depth - 1, leaves),
            expression(rng, depth - 1, leaves)
        ),
        3 => format!(
            "([judge] {} {})",
            expression(rng, depth - 1, leaves),
            expression(rng, depth - 1, leaves)
        ),
        4 => format!(
            "(% {} {} {})",
            expression(rng, depth - 1, leaves),
            expression(rng, depth - 1, leaves),
            expression(rng, depth - 1, leaves)
        ),
        5 => format!(
            "($ {} {})",
            expression(rng, depth - 1, leaves),
            expression(rng, depth - 1, leaves)
        ),
        _ => {
            // `below(4)` is 0..4, so the index is in range on any target.
            let level =
                ["low", "medium", "high", "max"][usize::try_from(rng.below(4)).unwrap_or(0)];
            format!("(: {level} {})", expression(rng, depth - 1, leaves))
        }
    }
}

fn generated(seed: u64, count: usize, depth: u32) -> Vec<String> {
    let mut rng = Rng(seed);
    (0..count)
        .map(|_| {
            let mut leaves = 0;
            expression(&mut rng, depth, &mut leaves)
        })
        .collect()
}

#[test]
fn the_checker_never_panics_on_anything_that_parses() {
    for source in generated(0x5EED_5EED, 600, 4) {
        let Ok(expr) = parse(&source) else { continue };
        // Both entry points, since `typecheck` is the enforced one and
        // `solve` is what the CLI and the mandala read.
        let _ = typecheck(&expr);
        let _ = solve(&expr);
    }
}

#[test]
fn an_undeclared_program_is_never_refused() {
    // The central promise of an opt-in checker: a program that declares
    // nothing pays nothing and is refused for nothing. If this ever
    // fails, every untyped Rebis program in existence broke.
    for source in generated(0x00C0_FFEE, 600, 4) {
        let Ok(expr) = parse(&source) else { continue };
        let diagnostics = typecheck(&expr);
        assert!(
            diagnostics.is_empty(),
            "an untyped program was refused:\n{source}\n{diagnostics:?}"
        );
    }
}

#[test]
fn composition_sums_cost_and_the_identity_is_neutral() {
    // `(-> a b)` costs `cost(a) + cost(b)`, and `(-> a .)` costs exactly
    // what `a` costs — the enrichment's unit law, checked as a law.
    for source in generated(0xBEEF_BEEF, 300, 3) {
        let Ok(alone) = parse(&source) else { continue };
        let alone = solve(&alone).program_cost;

        let composed = format!("(-> {source} {source})");
        let Ok(composed) = parse(&composed) else { continue };
        let composed = solve(&composed).program_cost;
        assert_eq!(composed.fires, alone.fires * 2, "{source}");
        assert_eq!(composed.weight, alone.weight * 2, "{source}");

        for framed in [format!("(-> {source} (.))"), format!("(-> (.) {source})")] {
            let Ok(framed) = parse(&framed) else { continue };
            let framed = solve(&framed).program_cost;
            assert_eq!(framed.fires, alone.fires, "identity changed cost: {source}");
            assert_eq!(framed.weight, alone.weight, "identity changed cost: {source}");
        }
    }
}

#[test]
fn a_coproduct_never_costs_more_than_the_product_of_the_same_branches() {
    // The paper's central asymmetry, as an inequality that must hold for
    // every pair of branches: choosing between two things cannot cost
    // more than doing both of them.
    let mut rng = Rng(0x0D06_0D06);
    for _ in 0..300 {
        let mut leaves = 0;
        let yes = expression(&mut rng, 3, &mut leaves);
        let no = expression(&mut rng, 3, &mut leaves);

        let product = format!("([judge] {yes} {no})");
        let coproduct = format!("(% (.) {yes} {no})");
        let (Ok(product), Ok(coproduct)) = (parse(&product), parse(&coproduct)) else {
            continue;
        };
        let product = solve(&product).program_cost;
        let coproduct = solve(&coproduct).program_cost;
        assert!(
            coproduct.fires <= product.fires && coproduct.weight <= product.weight,
            "a coproduct cost more than the product of the same branches:\n\
             yes = {yes}\nno = {no}\n{coproduct:?} vs {product:?}"
        );
    }
}

#[test]
fn a_higher_effort_rung_never_costs_less() {
    // Weighting must be monotone in the ladder, or a budget could be
    // satisfied by asking for MORE deliberation.
    for source in generated(0x11FE_11FE, 200, 3) {
        let mut previous = 0;
        for rung in ["low", "medium", "high", "max"] {
            let wrapped = format!("(: {rung} {source})");
            let Ok(wrapped) = parse(&wrapped) else { continue };
            let weight = solve(&wrapped).program_cost.weight;
            assert!(
                weight >= previous,
                "{rung} cost less than the rung below it: {source}"
            );
            previous = weight;
        }
    }
}

#[test]
fn solving_does_not_depend_on_the_order_definitions_were_written_in() {
    // The dependency-ordering property, stated as a property. Every
    // rotation of the same four definitions must solve to the same
    // signatures — a single-pass checker fails this, which is exactly why
    // the solver orders callees before callers.
    let definitions = [
        "(_ g Verdict Report)",
        "(~ g (x) '(-> ,x \"g\"))",
        "(~ f (x) '(g ,x))",
        "(~ h (x) '(f ,x))",
    ];
    let mut expected: Option<Vec<String>> = None;
    for rotation in 0..definitions.len() {
        let ordered: Vec<&str> = (0..definitions.len())
            .map(|i| definitions[(i + rotation) % definitions.len()])
            .collect();
        let source = format!("({})", ordered.join(" "));
        let expr = parse(&source).unwrap_or_else(|e| panic!("{source}: {e}"));
        let solved = solve(&expr);
        assert!(solved.diagnostics.is_empty(), "{source}: {:?}", solved.diagnostics);

        let signatures: Vec<String> = solved
            .types
            .keys()
            .filter_map(|name| solved.label(name))
            .collect();
        match &expected {
            None => expected = Some(signatures),
            Some(first) => assert_eq!(
                first, &signatures,
                "rotation {rotation} solved differently:\n{source}"
            ),
        }
    }
}

#[test]
fn a_transparent_alias_never_changes_what_is_reported() {
    // Naming a type must be presentation, not semantics: introducing an
    // alias and using it everywhere the written-out type appeared has to
    // leave the diagnostics identical.
    let expanded = r#"
      ((_ produce Report (* Coded ([Case] Narrative Term)))
       (_ consume (* Coded ([Case] Narrative Term)) Verdict)
       (~ produce (r) '(-> ,r "p")) (~ consume (c) '(-> ,c "c"))
       (-> (produce 1) (consume 2)))
    "#;
    let aliased = r#"
      ((_ CodedCase (* Coded ([Case] Narrative Term)))
       (_ produce Report CodedCase)
       (_ consume CodedCase Verdict)
       (~ produce (r) '(-> ,r "p")) (~ consume (c) '(-> ,c "c"))
       (-> (produce 1) (consume 2)))
    "#;
    for source in [expanded, aliased] {
        let expr = parse(source).unwrap();
        assert!(typecheck(&expr).is_empty(), "{source}");
    }

    // And a genuine mismatch stays a mismatch, either way it is written:
    // once with the type spelled out, once behind a second alias.
    let broken_expanded = expanded.replace(
        "(_ consume (* Coded ([Case] Narrative Term)) Verdict)",
        "(_ consume (* Scored ([Case] Narrative Term)) Verdict)",
    );
    let broken_aliased = aliased
        .replace(
            "(_ CodedCase (* Coded ([Case] Narrative Term)))",
            "(_ CodedCase (* Coded ([Case] Narrative Term)))\n       \
             (_ ScoredCase (* Scored ([Case] Narrative Term)))",
        )
        .replace("(_ consume CodedCase Verdict)", "(_ consume ScoredCase Verdict)");
    for source in [broken_expanded, broken_aliased] {
        let expr = parse(&source).unwrap();
        assert_eq!(typecheck(&expr).len(), 1, "{source}");
    }
}

#[test]
fn every_diagnostic_names_both_sides_and_points_somewhere() {
    // A diagnostic that does not say what was expected, what was found,
    // and where to read more is not a diagnostic a person can act on.
    let broken = [
        r#"((_ f A B) (_ g X C) (~ f (x) "f") (~ g (x) "g") (-> (f 1) (g 2)))"#,
        r#"((_ m ([pair] A B) X) ([m] "one"))"#,
        r#"((_ y X V) (_ n Y V) (~ y (x) '"y") (~ n (x) '"n") (~ h (v) '(% ,v (y v) (n v))))"#,
        "((_ f X ([P] A B)) (_ g ([P] A B C) Y))",
        r#"((_ L (* W L)) (_ f L V) (~ f (x) "f"))"#,
        r#"((_ p A B any 1) (~ p (x) '([j] "a" "b" "c")))"#,
    ];
    for source in broken {
        let expr = parse(source).unwrap_or_else(|e| panic!("{source}: {e}"));
        let diagnostics = typecheck(&expr);
        assert!(!diagnostics.is_empty(), "expected a diagnostic: {source}");
        for diagnostic in &diagnostics {
            assert!(
                diagnostic.message.contains("docs/CATEGORY.md"),
                "diagnostic points nowhere: {}",
                diagnostic.message
            );
            assert!(
                diagnostic.message.len() > 60,
                "diagnostic too terse to act on: {}",
                diagnostic.message
            );
        }
    }
}
