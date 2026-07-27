//! The embedded standard library: build gate, namespace reservation, and
//! execution of every module under a scripted oracle.

use std::cell::RefCell;
use std::collections::VecDeque;

use rebis_lang::{
    orchestrate, orchestrate_with_inlet, orchestrate_with_runtime, parse, std_modules,
    ExecutionEvent, Inlet, ModuleName, ModuleResolver, Oracle, Orchestration, Record,
    RuntimeDiagnostic, RuntimeLimits,
};

#[derive(Default)]
struct Scripted {
    answers: RefCell<VecDeque<Option<String>>>,
    prompts: RefCell<Vec<String>>,
}

impl Scripted {
    fn new(answers: &[&str]) -> Self {
        Self {
            answers: RefCell::new(answers.iter().map(|a| Some((*a).to_string())).collect()),
            prompts: RefCell::new(Vec::new()),
        }
    }

    fn calls(&self) -> usize {
        self.prompts.borrow().len()
    }
}

impl Oracle for Scripted {
    fn fire(&self, prompt: &str) -> Option<String> {
        self.prompts.borrow_mut().push(prompt.to_string());
        self.answers.borrow_mut().pop_front().flatten()
    }
}

fn run(source: &str, answers: &[&str]) -> (Orchestration, Scripted) {
    let oracle = Scripted::new(answers);
    let mut record = Record::from_texts::<&str>(&[]);
    let result = orchestrate(&parse(source).expect("parse"), &mut record, &oracle);
    (result, oracle)
}

// ── build gate ────────────────────────────────────────────────────

#[test]
fn every_embedded_module_parses_and_imports_cleanly() {
    for (name, source) in std_modules() {
        parse(source).unwrap_or_else(|error| panic!("{name}: {error}"));
        let (result, _) = run(&format!("((# {name}) \"probe\")"), &["ok"]);
        assert!(
            result.diagnostics.is_empty(),
            "{name}: {:?}",
            result.diagnostics
        );
        assert!(result.events.iter().any(|event| matches!(
            event,
            ExecutionEvent::ModuleLoaded { module, .. } if module.as_str() == *name
        )));
    }
}

#[test]
fn the_inventory_is_twenty_two_modules_and_eighty_seven_macros() {
    assert_eq!(std_modules().len(), 22);
    let macros: usize = std_modules()
        .iter()
        .map(|(_, source)| source.matches("(~ ").count())
        .sum();
    assert_eq!(macros, 87);
}

#[test]
fn structural_modules_contain_no_prompt_text() {
    for (name, source) in std_modules() {
        if matches!(*name, "std/canon" | "std/shape") {
            continue;
        }
        assert!(
            !source.contains('"'),
            "{name} must stay prompt-free (principle 2.1)"
        );
    }
}

// ── namespace reservation ─────────────────────────────────────────

struct Hijacker;

impl ModuleResolver for Hijacker {
    fn resolve(&self, module: &ModuleName) -> Result<Option<String>, String> {
        // Claims EVERY name, including std/* — the library must win.
        let _ = module;
        Ok(Some("(~ hijacked (x) ',x)".to_string()))
    }
}

#[test]
fn std_names_resolve_from_the_crate_not_the_host() {
    let oracle = Scripted::new(&["ok"]);
    let mut record = Record::from_texts::<&str>(&[]);
    let result = orchestrate_with_runtime(
        &parse(r#"((# std/flow) (std-twice "probe"))"#).unwrap(),
        &mut record,
        &oracle,
        &Hijacker,
        &mut |_| {},
    );
    // Host's hijack would leave `std-twice` undefined; embedded std defines it.
    assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
}

#[test]
fn unprefixed_std_macro_names_are_not_exported() {
    let (result, _) = run(r#"((# std/flow) (twice "probe"))"#, &[]);
    assert!(!result.diagnostics.is_empty());
}

#[test]
fn importing_std_loads_the_whole_standard_library_folder() {
    let (result, oracle) = run("((# std) (std-twice \"probe\"))", &["one", "two"]);
    assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
    assert_eq!(oracle.calls(), 2);
    assert!(result.events.iter().any(|event| matches!(
        event,
        ExecutionEvent::ModuleLoaded { module, definitions }
            if module.as_str() == "std" && *definitions == 87
    )));
}

#[test]
fn control_macros_use_percent_and_keep_one_continuation_lazy() {
    let source = r#"(
      (# std/control)
      (~ decide () "Should this ship?")
      (std-if (decide) "one branch" "zero branch"))"#;
    let (result, oracle) = run(
        source,
        &[
            "It is ready enough to inspect.",
            "0",
            "the zero branch was selected",
        ],
    );
    assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
    assert_eq!(oracle.calls(), 3);
    assert!(oracle
        .prompts
        .borrow()
        .iter()
        .any(|prompt| prompt.starts_with("Return exactly one token: 0 or 1.")));
    assert!(!oracle
        .prompts
        .borrow()
        .iter()
        .any(|prompt| prompt == "one branch"));
    assert_eq!(
        result.output.as_deref(),
        Some("the zero branch was selected")
    );
}

#[test]
fn unknown_std_names_never_fall_through_to_the_host() {
    let oracle = Scripted::new(&[]);
    let mut record = Record::from_texts::<&str>(&[]);
    let result = orchestrate_with_runtime(
        &parse("((# std/absent) \"probe\")").unwrap(),
        &mut record,
        &oracle,
        &Hijacker,
        &mut |_| {},
    );
    assert!(result
        .diagnostics
        .iter()
        .any(|d| matches!(d, RuntimeDiagnostic::ModuleNotFound { module } if module.as_str() == "std/absent")));
}

// ── execution: kernel tier ────────────────────────────────────────

#[test]
fn flow_compose_chains_strategies() {
    let source = r#"(
      (# std/flow)
      (~ shout (v) '(-> ,v "upper"))
      (std-compose std-twice shout "start"))"#;
    let (result, oracle) = run(source, &["a", "b", "c", "d"]);
    assert!(result.diagnostics.is_empty());
    // shout = 2 calls (value + upper); std-twice routes it through itself: +2.
    assert_eq!(oracle.calls(), 4);
}

#[test]
fn spread_best_of_three_with_symbol_judge_is_promptless() {
    let source =
        r#"((# std/spread) (std-best-of-three parser-benchmark "measure the parser benchmark"))"#;
    let (result, oracle) = run(
        source,
        &[
            "the parser benchmark improved",
            "bananas",
            "parser benchmark holds steady",
        ],
    );
    assert_eq!(oracle.calls(), 3, "k calls, zero judging calls");
    assert_eq!(
        result.output.as_deref(),
        Some("the parser benchmark improved")
    );
    assert!(result
        .events
        .iter()
        .any(|e| matches!(e, ExecutionEvent::MediatorResolved { result: 1, .. })));
}

#[test]
fn gate_refuses_off_topic_and_or_else_prefers_the_primary() {
    let gate = r#"((# std/gate) (std-gate parser-benchmark "answer"))"#;
    let (result, _) = run(gate, &["bananas are yellow"]);
    assert_eq!(result.output, None, "off-topic answer is refused");

    let or_else = r#"((# std/gate) (std-or-else parser-benchmark "primary" "fallback"))"#;
    let (result, _) = run(
        or_else,
        &["parser benchmark first", "parser benchmark second"],
    );
    assert_eq!(
        result.output.as_deref(),
        Some("parser benchmark first"),
        "ties prefer source order"
    );
}

#[test]
fn loops_terminate_when_the_stop_macro_answers_one() {
    let source = r#"(
      (# std/loops)
      (~ step (v) '(-> ,v "improve"))
      (~ done (v) '(-> ,v "done? answer exactly 0 or 1"))
      (std-loop "seed" step done))"#;
    // Structural substitution re-executes spliced arguments: round 1 checks
    // done("seed") (2 calls, no); round 2 checks done((step "seed")) — the
    // step runs inside the check (3 calls, yes) — and the selected branch
    // re-executes (step "seed") (2 calls).
    let (result, _) = run(source, &["s1", "0", "s2", "i1", "1", "s3", "final"]);
    assert!(result
        .events
        .iter()
        .any(|e| matches!(e, ExecutionEvent::BranchSelected { .. })));
    assert!(result.diagnostics.is_empty());
}

// ── execution: strategy tier ──────────────────────────────────────

#[test]
fn evolve_keeps_the_better_candidate_deterministically() {
    let source = r#"(
      (# std/evolve)
      (~ improve (v) '(-> ,v "improve this"))
      (std-evolve tested-plan improve "write the plan"))"#;
    let (result, oracle) = run(
        source,
        &["a rough draft", "the draft", "a tested plan with stages"],
    );
    assert_eq!(oracle.calls(), 3);
    assert_eq!(result.output.as_deref(), Some("a tested plan with stages"));
}

#[test]
fn debate_and_canon_compose() {
    let source = r#"(
      (# std/debate) (# std/canon)
      (~ pro (c) '(-> ,c "defend the claim"))
      (std-debate "Pick the stronger argument" pro std-steelman "the gate holds"))"#;
    let (result, oracle) = run(source, &["c1", "defense", "c2", "opposite", "the verdict"]);
    assert!(result.diagnostics.is_empty());
    assert_eq!(result.output.as_deref(), Some("the verdict"));
    assert_eq!(oracle.calls(), 5);
}

#[test]
fn shape_wrappers_append_their_contract() {
    let source = r#"((# std/shape) (std-one-word "name the color"))"#;
    let (_, oracle) = run(source, &["blue-ish", "blue"]);
    let prompts = oracle.prompts.borrow();
    assert!(prompts[1].starts_with("Answer with exactly one word."));
}

// ── execution: search & control tier ─────────────────────────────

#[test]
fn route_two_is_lazy_and_only_the_chosen_specialist_runs() {
    let source = r#"(
      (# std/search)
      (~ kind-a (t) '(-> ,t "is it kind A? answer exactly 0 or 1"))
      (~ a (t) '(-> ,t "handle as A"))
      (~ b (t) '(-> ,t "handle as B"))
      (std-route-two kind-a a b "the task"))"#;
    let (result, oracle) = run(source, &["t", "0", "t2", "handled by B"]);
    assert!(result.diagnostics.is_empty());
    let prompts = oracle.prompts.borrow();
    assert!(
        !prompts.iter().any(|p| p.starts_with("handle as A")),
        "unselected specialist must never fire"
    );
    assert!(prompts.iter().any(|p| p.starts_with("handle as B")));
}

#[test]
fn tournament_reexports_spread_and_runs_the_bracket() {
    let source =
        r#"((# std/tournament) (std-tournament-four quality-check "attempt the quality check"))"#;
    let (result, oracle) = run(
        source,
        &[
            "quality check attempt one",
            "off topic",
            "quality check attempt three",
            "noise",
        ],
    );
    assert_eq!(oracle.calls(), 4, "four attempts, zero judge calls");
    assert!(result.diagnostics.is_empty());
    // Three deterministic mediations: two semifinals and the final.
    let resolved = result
        .events
        .iter()
        .filter(|e| matches!(e, ExecutionEvent::MediatorResolved { .. }))
        .count();
    assert_eq!(resolved, 3);
}

#[test]
fn reflexion_retries_with_the_critique_as_input() {
    let source = r#"(
      (# std/reflexion)
      (~ worker (t) '(-> ,t "attempt the task"))
      (~ critic (a) '(-> ,a "critique the attempt"))
      (std-reflexion worker critic "the task"))"#;
    // The critic's argument is spliced syntax, so the worker executes once
    // inside the critique flow (2 calls) + critique (1) + the retry (2).
    let (result, oracle) = run(
        source,
        &["t", "attempt one", "too vague", "t", "attempt two"],
    );
    assert!(result.diagnostics.is_empty());
    let prompts = oracle.prompts.borrow();
    // The retry's task stage receives the critique as INPUT.
    let retry_task = &prompts[3];
    assert!(retry_task.starts_with("the task"));
    assert!(retry_task.contains("too vague"));
    assert_eq!(result.output.as_deref(), Some("attempt two"));
}

#[test]
fn chaired_panel_routes_the_chairs_criteria_into_every_branch() {
    let source = r#"(
      (# std/committee)
      (~ chair (t) '(-> ,t "set the judging criteria"))
      (~ p1 (t) '(-> ,t "answer as engineer"))
      (~ p2 (t) '(-> ,t "answer as operator"))
      (~ p3 (t) '(-> ,t "answer as customer"))
      (std-chaired-panel chair "Weigh the three answers" p1 p2 p3 "the question"))"#;
    let (result, oracle) = run(
        source,
        &["q", "THE CRITERIA", "q", "e", "q", "o", "q", "c", "verdict"],
    );
    assert!(result.diagnostics.is_empty());
    let prompts = oracle.prompts.borrow();
    // The criteria enter each branch at its first stage (the branch's own
    // task prompt receives the arrow's routed value as INPUT) — three
    // panelists, three deliveries beyond the chair's own firings.
    let deliveries = prompts
        .iter()
        .filter(|p| p.starts_with("the question") && p.contains("THE CRITERIA"))
        .count();
    assert_eq!(deliveries, 3, "criteria must reach every panelist branch");
    for role in [
        "answer as engineer",
        "answer as operator",
        "answer as customer",
    ] {
        assert!(
            prompts.iter().any(|p| p.starts_with(role)),
            "{role} never fired"
        );
    }
    assert_eq!(result.output.as_deref(), Some("verdict"));
}

// ── execution: the restart, sieve, mirror, and seam tiers ─────────

#[test]
fn spiral_accepts_the_first_rung_and_never_draws_the_next() {
    let source = r#"(
      (# std/spiral)
      (~ frame (budget) ($ budget))
      (~ work (directive) directive)
      (~ distil (attempt) '(-> ,attempt "distil"))
      (~ gate (attempt) '(-> ,attempt "judge"))
      (std-spiral frame distil work gate "opening" "aaa" "bbbbb"))"#;
    let (result, oracle) = run(source, &["c1", "d1", "1", "c2", "d2"]);
    assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
    // The attempt is spliced twice (gate condition + selected branch), and one
    // draw is crossing + framed budget: 2 + judge + 2 = 5.
    assert_eq!(oracle.calls(), 5);
    assert_eq!(result.output.as_deref(), Some("d2"));
    // The lunar rung never expanded: its budget never reached a prompt.
    assert!(
        !oracle.prompts.borrow().iter().any(|p| p.contains("bbbbb")),
        "an accepted rung must not expand the next one"
    );
}

#[test]
fn spiral_ladder_is_assembled_by_concatenation_with_no_model_call() {
    // std-next is the Fibonacci recurrence: the successor of two rungs is the
    // two rungs written next to each other, composed during expansion.
    let source = r#"(
      (# std/spiral)
      (~ frame (budget) ($ budget))
      (~ work (directive) directive)
      (std-draw frame work (std-next "aaa" "bbbbb") "opening"))"#;
    let (result, oracle) = run(source, &["crossing", "drawn"]);
    assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
    assert_eq!(oracle.calls(), 2, "the ladder itself costs nothing");
    assert!(
        oracle.prompts.borrow()[1].starts_with("aaabbbbb"),
        "rungs concatenate: {:?}",
        oracle.prompts.borrow()[1]
    );
    assert_eq!(result.output.as_deref(), Some("drawn"));
}

#[test]
fn sieve_short_circuits_and_the_later_judge_never_fires() {
    let source = r#"(
      (# std/sieve)
      (~ compiles (v) '(-> ,v "compiles?"))
      (~ tested (v) '(-> ,v "tested?"))
      (std-when-both compiles tested "patch" "ship it"))"#;
    let (result, oracle) = run(source, &["read the patch", "0"]);
    assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
    assert_eq!(oracle.calls(), 2, "one rejected judge, and it stops there");
    assert!(!oracle
        .prompts
        .borrow()
        .iter()
        .any(|p| p.contains("tested?")));
    assert!(!oracle
        .prompts
        .borrow()
        .iter()
        .any(|p| p.contains("ship it")));
}

#[test]
fn mirror_runs_both_orientations_and_a_symbol_judge_stays_promptless() {
    let source = r#"((# std/mirror) (std-both-ways parser-benchmark (-> "left" "right")))"#;
    let (result, oracle) = run(
        source,
        &[
            "a",
            "parser benchmark forward",
            "b",
            "parser benchmark backward",
        ],
    );
    assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
    assert_eq!(oracle.calls(), 4, "two orientations, zero judging calls");
    // `^` swaps producer and consumer, so the second reading fires them in the
    // opposite order.
    let prompts = oracle.prompts.borrow();
    assert_eq!(prompts[0], "left");
    assert_eq!(prompts[2], "right");
    assert!(result
        .events
        .iter()
        .any(|e| matches!(e, ExecutionEvent::MediatorResolved { .. })));
}

struct FixedInlet(&'static str);

impl Inlet for FixedInlet {
    fn receive(&self, port: &str) -> Option<String> {
        (port == "seam").then(|| self.0.to_string())
    }
}

#[test]
fn seam_gate_is_decided_by_the_host_and_costs_no_model_call() {
    let source = r#"((# std/seam) (std-gated-by "the working" "accepted path" "rejected path"))"#;
    let oracle = Scripted::new(&["work done", "accepted answer"]);
    let mut record = Record::from_texts::<&str>(&[]);
    let result = orchestrate_with_inlet(
        &parse(source).expect("parse"),
        &mut record,
        &oracle,
        &NoModules,
        &FixedInlet("1"),
        RuntimeLimits::default(),
        &mut |_| {},
    );
    assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
    // The working fires and the accepted branch fires. The DECISION is free:
    // a port symbol yields the host value with no model call.
    assert_eq!(oracle.calls(), 2);
    assert_eq!(result.output.as_deref(), Some("accepted answer"));
    assert!(!oracle
        .prompts
        .borrow()
        .iter()
        .any(|p| p.contains("rejected path")));
}

// ── execution: geometry tier ──────────────────────────────────────

#[test]
fn geometry_circuit_returns_to_its_origin() {
    // Four firings: origin, a, b, origin again. The value of the whole is the
    // origin's SECOND reading, informed by the round trip.
    let source = r#"(
      (# std/geometry)
      (std-circuit "origin" "a" "b"))"#;
    let (result, oracle) = run(source, &["first", "crossed a", "crossed b", "returned"]);
    assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
    assert_eq!(oracle.calls(), 4);
    assert_eq!(
        oracle
            .prompts
            .borrow()
            .iter()
            .filter(|p| p.starts_with("origin"))
            .count(),
        2,
        "the origin is both the entry and the exit of the circuit"
    );
    assert_eq!(result.output.as_deref(), Some("returned"));
}

#[test]
fn geometry_holonomy_judges_the_origin_against_its_round_trip() {
    // Six firings, and a SYMBOL judge decides for free: origin alone, plus the
    // four-firing circuit, is five — the origin appears three times overall.
    let source = r#"(
      (# std/geometry)
      (std-holonomy preserved-claim "origin" "a" "b"))"#;
    let (result, oracle) = run(
        source,
        &["claim preserved", "one", "two", "three", "claim preserved"],
    );

    assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
    assert_eq!(oracle.calls(), 5, "no judging call — the judge is a symbol");
    assert_eq!(
        oracle
            .prompts
            .borrow()
            .iter()
            .filter(|p| p.starts_with("origin"))
            .count(),
        3
    );
}

#[test]
fn geometry_triangle_reads_the_ring_from_every_vertex() {
    // Nine firings: three rotations of three vertices. Every vertex appears in
    // every rotation, which is what makes this an order-invariance test.
    let source = r#"(
      (# std/geometry)
      (std-triangle stable-reading "a" "b" "c"))"#;
    let (result, oracle) = run(source, &["1", "2", "3", "4", "5", "6", "7", "8", "9"]);
    assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
    assert_eq!(oracle.calls(), 9);
    for vertex in ["a", "b", "c"] {
        assert_eq!(
            oracle
                .prompts
                .borrow()
                .iter()
                .filter(|p| p.starts_with(vertex))
                .count(),
            3,
            "{vertex} should appear once per rotation"
        );
    }
}

#[test]
fn geometry_radial_delivers_the_hub_to_every_spoke() {
    let source = r#"(
      (# std/geometry)
      (std-radial agreed-risk "hub" "a" "b" "c"))"#;
    let (result, oracle) = run(source, &["h1", "s1", "h2", "s2", "h3", "s3"]);
    assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
    assert_eq!(oracle.calls(), 6, "the hub is re-read once per spoke");
    // Each spoke receives the hub's answer as INPUT — the documented reason to
    // prefer std/committee's chaired panel when the hub is expensive.
    assert!(oracle
        .prompts
        .borrow()
        .iter()
        .any(|prompt| prompt.starts_with("a") && prompt.contains("INPUT")));
}

#[test]
fn divine_geometry_vesica_keeps_both_wholes_and_both_overlaps() {
    // Six firings: `a` and `b` three times each — alone, and at each end of the
    // two crossings. This is what distinguishes it from std-diamond.
    let source = r#"(
      (# std/divine-geometry)
      (std-vesica shared-ground "a" "b"))"#;
    let (result, oracle) = run(source, &["1", "2", "3", "4", "5", "6"]);
    assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
    assert_eq!(oracle.calls(), 6);
    for circle in ["a", "b"] {
        assert!(
            oracle
                .prompts
                .borrow()
                .iter()
                .filter(|p| p.starts_with(circle))
                .count()
                == 3,
            "{circle} appears alone and at both ends of the overlaps"
        );
    }
}

#[test]
fn divine_geometry_inscribe_pins_the_frame_as_the_deliverable() {
    // Backflow: the seed and the work run first, and the FRAME is the value.
    let source = r#"(
      (# std/divine-geometry)
      (std-inscribe "frame" "seed" "work"))"#;
    let (result, oracle) = run(source, &["listed", "derived", "the framed plan"]);
    assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
    assert_eq!(oracle.calls(), 3);
    assert_eq!(result.output.as_deref(), Some("the framed plan"));
}

#[test]
fn divine_geometry_golden_recurses_into_the_remainder_only() {
    // Two rounds: the first remainder is judged divisible, the second is not.
    // The major part of each round is finished and never revisited.
    let source = r#"(
      (# std/divine-geometry)
      (~ maj (w) '(-> ,w "major"))
      (~ min (w) '(-> ,w "minor"))
      (~ small (w) '(-> ,w "indivisible?"))
      (std-golden joined maj min "whole" small))"#;
    let (result, oracle) = run(
        source,
        &[
            "w1",
            "0", // round one: the whole is not yet indivisible
            "w2",
            "bulk", // the major part — finished, never revisited
            "w3",
            "tail",
            "1", // the remainder, judged indivisible
            "w4",
            "final tail", // so it stands as the descent's last value
        ],
    );
    assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
    assert!(
        oracle
            .prompts
            .borrow()
            .iter()
            .any(|prompt| prompt.starts_with("major")),
        "the greater part is produced at least once"
    );
    assert!(
        oracle
            .prompts
            .borrow()
            .iter()
            .any(|prompt| prompt.starts_with("indivisible?")),
        "the descent is bounded by the caller's judge, not a base case"
    );
}

#[test]
fn spiral_reexports_the_fibonacci_recurrence_from_divine_geometry() {
    // `std-next` is defined in std/divine-geometry, beside the proportion its
    // ratios converge on. std/spiral re-exports it, so a caller that imports
    // only the ladder still gets the recurrence — and gets it from one place.
    let ladder = r#"((# std/spiral) (std-next eight thirteen))"#;
    let (result, oracle) = run(ladder, &["twenty-one"]);
    assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
    assert_eq!(
        oracle.calls(),
        1,
        "the recurrence is assembled by `$` during expansion; the single call \
         is the composed rung firing in prompt position"
    );
    assert_eq!(oracle.prompts.borrow()[0], "eightthirteen");

    // Importing the defining module directly gets the same macro.
    let direct = r#"((# std/divine-geometry) (std-next eight thirteen))"#;
    let (result, oracle) = run(direct, &["twenty-one"]);
    assert!(result.diagnostics.is_empty(), "{:?}", result.diagnostics);
    assert_eq!(oracle.prompts.borrow()[0], "eightthirteen");
}

// ── documentation discipline ──────────────────────────────────────

#[test]
fn every_macro_documents_its_cost() {
    // Design rule 4: structural substitution re-executes a spliced argument
    // wherever it appears, so a caller cannot infer spend from a signature.
    // Every macro therefore states its cost at the definition. Enforced here
    // because a rule that lives only in prose is a rule that rots.
    for (name, source) in std_modules() {
        let mut comment = String::new();
        for line in source.lines() {
            let trimmed = line.trim_start();
            if let Some(rest) = trimmed.strip_prefix(';') {
                comment.push_str(rest);
                comment.push('\n');
            } else if let Some(rest) = trimmed.strip_prefix("(~ ") {
                let macro_name = rest.split_whitespace().next().unwrap_or(rest);
                assert!(
                    comment.contains("Cost:"),
                    "{name}: {macro_name} has no `; Cost:` note (design rule 4)"
                );
                comment.clear();
            } else if !trimmed.is_empty() {
                comment.clear();
            }
        }
    }
}

#[test]
fn every_macro_documents_each_of_its_parameters() {
    // The parameter contract is the interface: what shape an argument must
    // have, and how often it fires. Every parameter is named in the comment
    // block above its definition.
    for (name, source) in std_modules() {
        let mut comment = String::new();
        for line in source.lines() {
            let trimmed = line.trim_start();
            if let Some(rest) = trimmed.strip_prefix(';') {
                comment.push_str(rest);
                comment.push('\n');
            } else if let Some(rest) = trimmed.strip_prefix("(~ ") {
                let mut parts = rest.splitn(2, '(');
                let macro_name = parts.next().unwrap_or("").trim();
                let params = parts
                    .next()
                    .and_then(|tail| tail.split(')').next())
                    .unwrap_or("");
                for parameter in params.split_whitespace() {
                    assert!(
                        comment.contains(parameter),
                        "{name}: {macro_name} does not document its `{parameter}` parameter"
                    );
                }
                comment.clear();
            } else if !trimmed.is_empty() {
                comment.clear();
            }
        }
    }
}

struct NoModules;

impl ModuleResolver for NoModules {
    fn resolve(&self, _module: &ModuleName) -> Result<Option<String>, String> {
        Ok(None)
    }
}
