//! `(_ f A B MAX)`'s runtime half: a declared macro whose answer exceeds
//! `MAX` characters declines (its answer becomes nothing) and the violation
//! is reported as `RuntimeDiagnostic::OverBudget`, rather than the answer
//! being silently truncated.

use rebis_lang::{orchestrate, parse, Oracle, Record, RuntimeDiagnostic};

struct ScriptedOracle {
    answer: &'static str,
}

impl Oracle for ScriptedOracle {
    fn fire(&self, _prompt: &str) -> Option<String> {
        Some(self.answer.to_string())
    }
}

#[test]
fn an_answer_over_the_declared_budget_declines_and_is_reported() {
    let expr = parse(
        r#"
          ((_ draft Topic Report 5)
           (~ draft (x) "d")
           (draft 1))
        "#,
    )
    .unwrap();
    let mut record = Record::from_texts::<&str>(&[]);
    let oracle = ScriptedOracle {
        answer: "this answer is much longer than five characters",
    };
    let result = orchestrate(&expr, &mut record, &oracle);
    assert_eq!(result.output, None, "an over-budget answer must decline");
    assert_eq!(result.diagnostics.len(), 1, "{:?}", result.diagnostics);
    match &result.diagnostics[0] {
        RuntimeDiagnostic::OverBudget {
            name,
            max_chars,
            actual_chars,
        } => {
            assert_eq!(name, "draft");
            assert_eq!(*max_chars, 5);
            assert_eq!(*actual_chars, "this answer is much longer than five characters".chars().count());
        }
        other => panic!("expected OverBudget, got {other:?}"),
    }
}

#[test]
fn an_answer_within_the_declared_budget_is_untouched_and_silent() {
    let expr = parse(
        r#"
          ((_ draft Topic Report 50)
           (~ draft (x) "d")
           (draft 1))
        "#,
    )
    .unwrap();
    let mut record = Record::from_texts::<&str>(&[]);
    let oracle = ScriptedOracle { answer: "short" };
    let result = orchestrate(&expr, &mut record, &oracle);
    assert_eq!(result.output.as_deref(), Some("short"));
    assert_eq!(result.diagnostics, vec![]);
}

#[test]
fn a_declared_signature_with_no_fourth_operand_is_never_budget_checked() {
    // The existing (_ f A B) shape, unchanged: nothing about ordinary
    // declarations should start being length-checked just because the
    // fourth-operand shape now exists.
    let expr = parse(
        r#"
          ((_ draft Topic Report)
           (~ draft (x) "d")
           (draft 1))
        "#,
    )
    .unwrap();
    let mut record = Record::from_texts::<&str>(&[]);
    let oracle = ScriptedOracle {
        answer: "an answer of any length at all, however long, is fine here",
    };
    let result = orchestrate(&expr, &mut record, &oracle);
    assert_eq!(
        result.output.as_deref(),
        Some("an answer of any length at all, however long, is fine here")
    );
    assert_eq!(result.diagnostics, vec![]);
}

#[test]
fn a_fourth_operand_that_is_not_a_bare_unsigned_integer_is_never_guessed_at() {
    // Same conservatism as an unrecognized product domain in check_square:
    // a shape this reader does not recognize leaves the signature
    // undeclared rather than misreading it.
    let expr = parse(
        r#"
          ((_ draft Topic Report NotANumber)
           (~ draft (x) "d")
           (draft 1))
        "#,
    )
    .unwrap();
    let mut record = Record::from_texts::<&str>(&[]);
    let oracle = ScriptedOracle {
        answer: "an answer of any length at all is fine since nothing was actually declared",
    };
    let result = orchestrate(&expr, &mut record, &oracle);
    assert_eq!(
        result.output.as_deref(),
        Some("an answer of any length at all is fine since nothing was actually declared")
    );
    assert_eq!(result.diagnostics, vec![]);
}
