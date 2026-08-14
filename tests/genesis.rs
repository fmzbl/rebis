//! `std/genesis` — a fixed seed that evolves while it runs.
//!
//! The claim worth testing is not that it generates something. It is that the
//! seed never changes, that a draft is not run until a person says so, and that
//! what one round learned reaches the next without entering the record.

mod support;

use rebis_lang::{
    orchestrate_with_inlet, parse, Inlet, ModuleName, ModuleResolver, Received, Record,
    RuntimeLimits,
};
use std::cell::RefCell;
use support::{empty_record, ScriptedOracle};

struct NoModules;

impl ModuleResolver for NoModules {
    fn resolve(&self, _module: &ModuleName) -> Result<Option<String>, String> {
        Ok(None)
    }
}

/// A host that answers every seam from a queue, so a whole session runs
/// unattended and the order of the questions is what the test reads.
struct Person {
    answers: RefCell<Vec<String>>,
    asked: RefCell<usize>,
}

impl Person {
    fn with(answers: &[&str]) -> Self {
        Person {
            answers: RefCell::new(answers.iter().map(|s| (*s).to_string()).collect()),
            asked: RefCell::new(0),
        }
    }
}

impl Inlet for Person {
    fn ask(&self, _label: Option<&str>) -> Option<Received> {
        *self.asked.borrow_mut() += 1;
        let mut queue = self.answers.borrow_mut();
        (!queue.is_empty()).then(|| Received {
            text: queue.remove(0),
            attachments: Vec::new(),
        })
    }
}

fn run(source: &str, answers: &[&str], replies: &[&str]) -> (Option<String>, Vec<String>, usize) {
    let scripted: Vec<Option<&str>> = replies.iter().map(|r| Some(*r)).collect();
    let oracle = ScriptedOracle::answers(&scripted);
    let person = Person::with(answers);
    let mut record: Record = empty_record();
    let result = orchestrate_with_inlet(
        &parse(&format!("((# std/genesis) {source})")).expect("parse"),
        &mut record,
        &oracle,
        &NoModules,
        &person,
        RuntimeLimits::default(),
        &mut |_| {},
    );
    let asked = *person.asked.borrow();
    (result.output, oracle.prompts(), asked)
}

// ── the seam is where the person is ────────────────────────────────────────

/// A wish costs nothing: it is an obtain, and an obtain fires no model.
#[test]
fn asking_what_to_build_fires_nothing() {
    let (output, prompts, asked) = run("(std-wish)", &["a program that greets"], &[]);
    assert_eq!(output.as_deref(), Some("a program that greets"));
    assert!(
        prompts.is_empty(),
        "a wish must not cost a call: {prompts:?}"
    );
    assert_eq!(asked, 1, "and it asks exactly once");
}

/// A draft is TEXT. This is the property the whole module turns on: `><` would
/// have run it, and a draft nobody has read is what must not run.
#[test]
fn a_draft_is_written_and_not_run() {
    let (output, prompts, _) = run(
        r#"(std-drafted "a program that greets")"#,
        &[],
        // If this were `><` the answer would be parsed and RUN, and this
        // deliberately-broken source would be a diagnostic rather than an answer.
        &["(this is not ( valid rebis"],
    );
    assert_eq!(
        output.as_deref(),
        Some("(this is not ( valid rebis"),
        "the draft comes back as text, exactly as answered"
    );
    assert_eq!(prompts.len(), 1, "one firing to draft: {prompts:?}");
    assert!(
        prompts[0].contains("ONLY Rebis source"),
        "the drafting protocol is what was sent"
    );
}

/// The correcting loop turns on what the person says and ends when they accept.
#[test]
fn a_note_revises_and_approval_ends_the_settling() {
    let (output, prompts, asked) = run(
        r#"(std-settle "a greeter" "(first draft)")"#,
        &[
            "no, it should ask for a name",
            "add an input seam",
            "yes that is right",
        ],
        // draft judged (2 firings), revised (1), judged again (2).
        &["a", "0", "(second draft)", "b", "1"],
    );
    assert_eq!(
        output.as_deref(),
        Some("(second draft)"),
        "settling answers with the source the person accepted"
    );
    assert_eq!(asked, 3, "asked three times: judge, note, judge");
    assert!(
        prompts
            .iter()
            .any(|p| p.contains("The person who asked for it says")),
        "the note reached the revision: {prompts:?}"
    );
}

// ── the seed is fixed; the plane is not ────────────────────────────────────

/// What a round learned reaches the next round's draft, and does so through the
/// imaginary plane rather than the record.
#[test]
fn a_lesson_crosses_rounds_without_entering_the_record() {
    let mut record: Record = empty_record();
    let before = record.len();
    let oracle = ScriptedOracle::answers(&[Some("(a draft)"), Some("x"), Some("1"), Some("kept")]);
    let person = Person::with(&["yes"]);
    let source = r#"((# std/genesis) (std-round "a greeter"))"#;
    let result = orchestrate_with_inlet(
        &parse(source).expect("parse"),
        &mut record,
        &oracle,
        &NoModules,
        &person,
        RuntimeLimits::default(),
        &mut |_| {},
    );
    assert_eq!(
        result.output.as_deref(),
        Some("(a draft)"),
        "the settled source crosses out of the space"
    );
    // A space discards its working. Only what crossed is real, so the record
    // grew by the answer and not by the drafting, the judging, or the lesson.
    assert!(
        record.len() - before <= 1,
        "the round's working became evidence: {} new lines",
        record.len() - before
    );
}

/// The file on disk is what it was. Stated as a test because it is the module's
/// central claim and the easiest thing to break by adding a convenience.
#[test]
fn the_seed_writes_nothing_anywhere() {
    let source = rebis_lang::std_modules()
        .iter()
        .find(|(name, _)| *name == "std/genesis")
        .map(|(_, source)| *source)
        .expect("std/genesis is embedded");
    // No obtain-by-name, which is the only form that could reach a file.
    assert!(
        !source.contains("(&:"),
        "the seed loads no file; it evolves through the plane"
    );
    // And the one place generated code runs is reached only through approval.
    let executed = source.match_indices("'(>< ").count();
    assert_eq!(
        executed, 1,
        "exactly one `><` in the module, in std-executed"
    );
}
