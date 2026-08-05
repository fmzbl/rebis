//! What a Rebis expression evaluates to.
//!
//! Until this module existed, the answer was always `String`. That one fact is
//! why the language could not do anything a Lisp does with lists: `'` and `<>`
//! have always PRODUCED syntax, and the runtime threw it away because there was
//! no value kind to carry it. `(= p '(1 2) p)` reported `UnboundValue`, and
//! `($ "list=" '(1 2 3))` interpolated to `"list="`.
//!
//! So the language gains no operator here, and no `Expr` variant. It gains one
//! value kind, and the gaps close from the operators already written.
//!
//! # Why syntax and text, and nothing else
//!
//! Quantities deliberately do NOT get a variant. A quantity crossing out of the
//! numeric plane is its decimal text and a numeral crossing back in reads as
//! itself — SPEC property 3, and the reason `|($ n 1)|` composes with a `(= n
//! …)` written in the text plane. Adding `Value::Number` would break that
//! composition to buy nothing, so `Value` is `Text | Syntax` and stays that way.
//!
//! Syntax earns a kind because it is the one thing that cannot be reconstructed
//! from its rendering. Text to syntax is exactly the step that costs a firing,
//! which is what the next section is about.
//!
//! # The rule that keeps cost readable
//!
//! Rebis's claim is that one written prompt is one firing, so a program's price
//! can be counted by reading it. An unrestricted `eval` would end that: a
//! program could assemble prompt text at runtime and run it, and the page would
//! no longer say what it costs.
//!
//! > **Text may fill a hole in syntax. Text may never become structure.**
//!
//! [`Value::Syntax`] has exactly two written constructors — `'` and `<>` — and
//! one earned constructor, `><`, which fires. Interpolation puts text into
//! operand position only. No path turns a [`Value::Text`] into operators.
//!
//! Under that rule, running a syntax value is safe and `eval` needs no operator
//! of its own. The set of prompts a run can produce stays bounded by what was
//! written plus what was paid for — the invariant stated precisely, and enforced
//! by which constructors exist rather than by a check someone has to remember.

use crate::syntax::Expr;

/// A value a Rebis expression answers with.
///
/// Cloneable and comparable, because the record, the trace and the canvas all
/// hold one, and a value that could not be compared could not be a `%`
/// condition.
///
/// `PartialEq` but not `Eq`, following [`Expr`], which carries a score.
#[derive(Debug, Clone, PartialEq)]
pub enum Value {
    /// An answer, a prompt's text, a quantity's figures — anything a model said
    /// or a program assembled.
    Text(String),
    /// A program as data: what `'` quotes, what `<>` reads, what `><` earns.
    ///
    /// The syntax itself rather than a rendering of it. Rebis is homoiconic, so
    /// holding the text would have made interpolation work and quietly broken
    /// both splicing and execution.
    ///
    /// **Boxed, and that is load-bearing.** [`Expr`] is a wide enum, so an
    /// unboxed variant made `Value` 56 bytes against a `String`'s 24 — and
    /// every `NodeResult` sits on the Rust stack. `(-> <> "…")` recurses until
    /// the expansion budget stops it at 256 frames, which fits comfortably at
    /// 24 bytes a frame and overflows the stack at 56. The regression showed up
    /// only when the shipped collection was run: `source/self`'s `self-explain`
    /// is exactly that form.
    Syntax(Box<Expr>),
}

impl Value {
    /// A text value, from anything that can become a `String`.
    #[must_use]
    pub fn text(text: impl Into<String>) -> Value {
        Value::Text(text.into())
    }

    /// The value as text.
    ///
    /// Syntax renders canonically, through the same formatter the mandala and
    /// the record use. One rendering serves all three: what a program reads of
    /// itself is what the formatter prints and the canvas draws, and a value
    /// that rendered differently in a trace than on the page would make the
    /// trace unusable for the one thing it is for.
    #[must_use]
    pub fn render(&self) -> String {
        match self {
            Value::Text(text) => text.clone(),
            Value::Syntax(expr) => crate::syntax::format(expr),
        }
    }

    /// Syntax as a value, boxed for the caller.
    #[must_use]
    pub fn syntax(expr: Expr) -> Value {
        Value::Syntax(Box::new(expr))
    }

    /// The text, borrowed, when this is already text.
    ///
    /// `None` for syntax rather than a rendering, so a caller that needs the
    /// characters has to say whether it wants the cheap borrow or the render.
    #[must_use]
    pub const fn as_text(&self) -> Option<&String> {
        match self {
            Value::Text(text) => Some(text),
            Value::Syntax(_) => None,
        }
    }

    /// The value as an owned `String`, rendering syntax if that is what it is.
    #[must_use]
    pub fn into_text(self) -> String {
        match self {
            Value::Text(text) => text,
            Value::Syntax(expr) => crate::syntax::format(expr.as_ref()),
        }
    }

    /// The syntax, when this is syntax.
    #[must_use]
    pub fn as_syntax(&self) -> Option<&Expr> {
        match self {
            Value::Syntax(expr) => Some(expr.as_ref()),
            Value::Text(_) => None,
        }
    }

    /// Is this text that says nothing?
    ///
    /// A refusal and an empty answer are the same thing to every caller that
    /// asks. Syntax is never blank — an empty program does not parse.
    #[must_use]
    pub fn is_blank(&self) -> bool {
        match self {
            Value::Text(text) => text.trim().is_empty(),
            Value::Syntax(_) => false,
        }
    }
}

impl From<String> for Value {
    fn from(text: String) -> Value {
        Value::Text(text)
    }
}

impl From<&str> for Value {
    fn from(text: &str) -> Value {
        Value::Text(text.to_string())
    }
}

impl From<Expr> for Value {
    fn from(expr: Expr) -> Value {
        Value::syntax(expr)
    }
}

impl std::fmt::Display for Value {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str(&self.render())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::syntax::parse;

    #[test]
    fn syntax_renders_through_the_one_formatter_everything_else_uses() {
        let program = parse(r#"(-> "one" "two")"#).expect("parse");
        let value = Value::syntax(program.clone());
        assert_eq!(value.render(), crate::syntax::format(&program));
        // And it re-parses, which is what makes it data rather than a picture
        // of data.
        assert_eq!(parse(&value.render()).expect("reparse"), program);
    }

    #[test]
    fn text_is_carried_unchanged() {
        let value = Value::text("  spaced  ");
        assert_eq!(value.render(), "  spaced  ");
        assert_eq!(value.as_text().map(String::as_str), Some("  spaced  "));
        assert_eq!(value.as_syntax(), None);
    }

    #[test]
    fn a_refusal_and_an_empty_answer_are_the_same_to_a_caller() {
        assert!(Value::text("").is_blank());
        assert!(Value::text("   \n ").is_blank());
        assert!(!Value::text("x").is_blank());
        // An empty program does not parse, so syntax is never blank.
        assert!(!Value::syntax(parse("\"a\"").expect("parse")).is_blank());
    }

    #[test]
    fn the_two_kinds_never_compare_equal_even_when_they_render_alike() {
        let program = parse(r#""hello""#).expect("parse");
        let rendered = crate::syntax::format(&program);
        assert_ne!(Value::syntax(program), Value::text(rendered));
    }
}
