//! The numeric plane — `| … |`.
//!
//! The other pole of the emblem. Inside the boundary the values are quantities,
//! and every operator means what its abstract sense becomes when applied to
//! one: `$` assembles, and the free monoid on one generator is the naturals, so
//! it adds; `[M]` converges many into one, so it folds; `^` is an involution,
//! so it negates; `/` interprets under a regime, so it is the modulus.
//!
//! And because `^` is an involution it is a half turn, so the plane has the
//! thing whose square is that: `i`, the quarter turn. It needs no operator of
//! its own — `($ 2 ([product] 3 i))` is `2+3i` out of glyphs that were already
//! here — only the readings a turn has that a fold cannot give: `[flat]`,
//! `[turned]`, `[conjugate]`, `[norm]`. What a turn does not extend to says so
//! rather than guessing: `[less]`, `[more]`, `[max]`, `[min]` and `/` all want a
//! line to work on, and a turned quantity is off to one side of it.
//!
//! **Nothing here fires.** That is what keeps cost readable off the page: you
//! can see the boundary, and you know what is inside it spends nothing. It is
//! also why this is a separate file — the rule that the plane is free is a
//! property of everything in it, and a reader checking that claim should be
//! able to read one thing.
//!
//! A child module rather than a sibling, because it works on [`Engine`]'s own
//! state — the ports a name is bound in, the record a crossing reads, the trace
//! `[calls]` counts — and a child can see what its parent keeps private.

use std::cmp::Ordering;

use super::{gematria, symbol_text, Engine, Functions};
use crate::number::{Number, NumberError};
use crate::syntax::Expr;
use crate::value::Value;

impl Engine<'_> {
    /// Evaluate one form as a quantity — the numeric plane's whole reading.
    ///
    /// Each operator keeps its abstract meaning and finds what that becomes
    /// when the values are numbers: `$` assembles, so it adds; `[M]` converges
    /// many into one, so it folds; `^` is an involution, so it negates; `/`
    /// interprets under a regime, so it is the modulus. Nothing here fires a
    /// model, which is what makes the plane free.
    pub(super) fn quantity(
        &mut self,
        expr: &Expr,
        functions: &Functions,
    ) -> Result<Number, NumberError> {
        // The numeric plane has no trampoline: every nested form is a Rust
        // frame, and a recursive macro here descends one level per call. It is
        // the tightest of the three recursive paths and the one that sets the
        // ceiling.
        if !self.enter() {
            return Err("nested deeper than the runtime can follow".to_string());
        }
        let answer = self.quantity_inner(expr, functions);
        self.leave();
        answer
    }

    // One exhaustive match over the AST, like `substitute` and `freshen`: the
    // length tracks the language rather than any complexity worth extracting.
    #[allow(clippy::too_many_lines)]
    fn quantity_inner(
        &mut self,
        expr: &Expr,
        functions: &Functions,
    ) -> Result<Number, NumberError> {
        match expr {
            // A numeral is itself; any other word is a name to look up. That is
            // the rule that lets a value bound in the text plane be used here.
            Expr::Symbol(name) => match self.ports.get(name) {
                Some(bound) => Number::parse(&bound.render()),
                None => self.shifted(Number::parse(name).map_err(|_| {
                    format!("`{name}` is neither a quantity nor a name bound to one")
                })?),
            },
            // A prompt cannot be asked here, so it must already read as one.
            // Text becomes quantity through a crossing — `([gematria] "…")` —
            // rather than by a default reading nobody chose.
            Expr::Prompt(text) => self.shifted(Number::parse(text).map_err(|_| {
                format!(
                    "{text:?} is text, not a quantity — read it with a crossing \
                     like `([gematria] …)` or `([length] …)`"
                )
            })?),
            // `$` assembles. The free monoid on one generator is the natural
            // numbers under addition, so assembling quantity IS adding it — and
            // the empty assembly is the identity, which is zero.
            Expr::Concat(items) => items.iter().try_fold(Number::ZERO, |total, item| {
                total.add(self.quantity(item, functions)?)
            }),
            // `^` is an involution in both planes: orientation there, sign here.
            Expr::Invert(inner) => Ok(self.quantity(inner, functions)?.negated()),
            // `/` interprets its body under a regime. A model there, a modulus
            // here — clock arithmetic, and the digital roots numerology needs.
            Expr::Model { selector, body } => {
                let regime = Number::parse(selector.as_str())
                    .map_err(|_| format!("`{selector}` is not a regime"))?;
                self.quantity(body, functions)?.modulo(regime)
            }
            // A lambda applied inside the numeric plane, same rule as outside.
            Expr::Compose(items) if matches!(items.first(), Some(Expr::Function { name, .. }) if name.is_empty()) =>
            {
                let Some(Expr::Function { params, body, .. }) = items.first() else {
                    unreachable!("guarded above")
                };
                let (params, body) = (params.clone(), body.as_ref().clone());
                let args = self.spread(&items[1..]);
                match self.apply("", params, &body, &args) {
                    Some(expanded) => self.quantity(&expanded, functions),
                    None => Err("a lambda did not apply".to_string()),
                }
            }
            // A sequence answers with its last, exactly as a group does.
            Expr::Program(items) | Expr::Compose(items) | Expr::Numeric(items) => {
                let mut last = Number::ZERO;
                for item in items {
                    last = self.quantity(item, functions)?;
                }
                Ok(last)
            }
            // `[M]` converges many into one — a fold, with `M` naming the
            // operation, and the crossings from the other plane living in the
            // same slot because a crossing IS a mediation.
            Expr::Square { mediator, branches } => {
                self.mediate_quantity(&symbol_text(mediator), branches, functions)
            }
            // The gate is unchanged, and is the joint between the planes: a
            // comparison here answers 0 or 1, which is what `%` already reads.
            Expr::Conditional {
                condition,
                when_yes,
                when_no,
            } => {
                let decision = self.quantity(condition, functions)?;
                let taken = if decision == Number::ZERO {
                    when_no
                } else {
                    when_yes
                };
                self.quantity(taken, functions)
            }
            // Naming one quantity, and the same invariant as in the text plane:
            // the value is computed once, however often the name appears.
            Expr::Bind { name, value, body } => {
                let bound = self.quantity(value, functions)?;
                let previous = self
                    .ports
                    .insert(name.clone(), Value::text(bound.to_string()));
                let result = self.quantity(body, functions);
                match previous {
                    Some(prior) => self.ports.insert(name.clone(), prior),
                    None => self.ports.remove(name),
                };
                result
            }
            // Recursion lives here, exactly as it does in the text plane: a
            // macro calling itself through a gate, bounded by the same budget.
            Expr::Call { name, args } => {
                let expanded = self
                    .expand_call(name, args, functions)
                    .ok_or_else(|| format!("`{name}` did not expand"))?;
                self.quantity(&expanded, functions)
            }
            // Transparent wrappers, as in the deterministic calculus.
            Expr::Quote(inner) | Expr::Unquote(inner) | Expr::Dream(inner) => {
                self.quantity(inner, functions)
            }
            // `->` is composition: each stage receives the last as `it`.
            Expr::Forward(from, to) | Expr::Backflow(to, from) => {
                let input = self.quantity(from, functions)?;
                let previous = self
                    .ports
                    .insert("it".to_string(), Value::text(input.to_string()));
                let result = self.quantity(to, functions);
                match previous {
                    Some(prior) => self.ports.insert("it".to_string(), prior),
                    None => self.ports.remove("it"),
                };
                result
            }
            // `+` frames. In the text plane a framing reaches every prompt in
            // its scope; here it reaches every quantity written in its scope,
            // which is the same statement with the plane's own values in it.
            //
            // So this is map: `|(+ 10 ([sum] 1 2 3))|` is 36, not 16. Framing
            // has never been an operation applied to a RESULT — it is applied
            // to each thing inside, and the result is whatever that then makes.
            // The alternative reading, shifting the answer once, is `$`, which
            // already exists and needs no second glyph.
            //
            // A name is not a literal, so it is not shifted: it stands for a
            // quantity settled elsewhere, exactly as a port's value in the text
            // plane arrives already worded and is not re-framed. That is what
            // keeps `(+ 10 (= x 5 ($ x x)))` at 30 rather than 50 — the 5 is
            // written here and takes the shift once, and both uses of `x` read
            // what it settled to.
            Expr::Context { context, body } => {
                // The framing is read OUTSIDE the framings already in scope, so
                // an enclosing `+` does not shift it. The text plane says the
                // same: a framing is interpolated rather than fired, and only a
                // firing consults `self.context` — so an inner framing's words
                // arrive as written, not wrapped in the outer one's.
                //
                // Without this, nesting would compound: `(+ 2 (+ 3 …))` would
                // shift each leaf by seven rather than five, because the inner
                // three would have taken the outer two on its way past.
                let held = std::mem::take(&mut self.shifts);
                let shift = self.quantity(context, functions);
                self.shifts = held;
                self.shifts.push(shift?);
                let result = self.quantity(body, functions);
                self.shifts.pop();
                result
            }
            other => Err(format!(
                "{} has no reading as a quantity",
                crate::syntax::format(other)
            )),
        }
    }

    /// A written quantity, plus every framing in scope.
    ///
    /// Nested framings accumulate rather than shadow, which is the text plane's
    /// rule too: an inner `+` adds to the outer one instead of replacing it, so
    /// what a leaf sees is everything written around it.
    fn shifted(&self, value: Number) -> Result<Number, NumberError> {
        self.shifts
            .iter()
            .try_fold(value, |total, shift| total.add(*shift))
    }

    /// A mediator in the numeric plane: a fold, a comparison, or a crossing.
    ///
    /// The crossings are here rather than in a form of their own because the
    /// emblem says so — `o-[]-o` puts a mediation between the poles, and a
    /// reading that turns text into quantity is exactly a convergence of one
    /// plane's value into the other's.
    // Exhaustive over the crossings, for the same reason as the evaluator: a
    // wildcard would silently swallow a mediation added later.
    #[allow(clippy::too_many_lines)]
    fn mediate_quantity(
        &mut self,
        operation: &str,
        branches: &[Expr],
        functions: &Functions,
    ) -> Result<Number, NumberError> {
        // `([sum] ,xs)` folds over the ELEMENTS of a list, so a fold written
        // for branches serves one a program is holding.
        let spread = self.spread_branches(branches);
        let branches: &[Expr] = &spread;
        let text_of = |engine: &mut Self, expr: &Expr| -> String {
            match expr {
                Expr::Source => crate::syntax::format(engine.root),
                other => engine.interpolate(other, functions),
            }
        };
        match operation {
            // ── crossings: the other plane read as quantity ──
            "gematria" => {
                let text = text_of(self, branches.first().unwrap_or(&Expr::Ask));
                Ok(Number::integer(gematria(&text)))
            }
            "length" => {
                let text = text_of(self, branches.first().unwrap_or(&Expr::Ask));
                Ok(Number::integer(text.chars().count() as i128))
            }
            "lines" => {
                let topic = text_of(self, branches.first().unwrap_or(&Expr::Ask));
                let found = self.record.recall(
                    &topic,
                    crate::eval::FLASHBACK_LINES,
                    crate::eval::FLASHBACK_CHARS,
                );
                Ok(Number::integer(found.lines.len() as i128))
            }
            // ── measures of the run itself: the meta pole ──
            "calls" => Ok(Number::integer(self.trace.len() as i128)),
            "record" => Ok(Number::integer(self.record.len() as i128)),
            "atoms" => Ok(Number::integer(
                crate::syntax::format(self.root).chars().count() as i128,
            )),
            // ── folds ──
            "sum" | "add" => branches.iter().try_fold(Number::ZERO, |total, branch| {
                total.add(self.quantity(branch, functions)?)
            }),
            "product" | "times" => branches.iter().try_fold(Number::ONE, |total, branch| {
                total.multiply(self.quantity(branch, functions)?)
            }),
            "max" | "min" => {
                let mut best: Option<Number> = None;
                for branch in branches {
                    let value = self.quantity(branch, functions)?;
                    let take = match best {
                        None => true,
                        // A turned quantity has no order, and `compare` refuses
                        // rather than answering — so an extremum over one is a
                        // diagnostic instead of whichever value happened to
                        // arrive first.
                        Some(current) if operation == "max" => {
                            value.compare(current)? == Ordering::Greater
                        }
                        Some(current) => value.compare(current)? == Ordering::Less,
                    };
                    if take {
                        best = Some(value);
                    }
                }
                best.ok_or_else(|| format!("`{operation}` needs something to compare"))
            }
            // ── comparisons: answer 0 or 1, so `%` reads them unchanged ──
            "less" | "same" | "more" => {
                let [left, right] = branches else {
                    return Err(format!("`{operation}` compares exactly two quantities"));
                };
                let (left, right) = (
                    self.quantity(left, functions)?,
                    self.quantity(right, functions)?,
                );
                // `same` is structural and needs no line to sit on, so it reads
                // a turned quantity as readily as a flat one. `less` and `more`
                // do need one, and refuse when there is none.
                let holds = match operation {
                    "less" => left.compare(right)? == Ordering::Less,
                    "more" => left.compare(right)? == Ordering::Greater,
                    _ => left == right,
                };
                Ok(if holds { Number::ONE } else { Number::ZERO })
            }
            // `[count]` and `[empty]` read a LIST as readily as they count
            // branches — one name, one meaning, the plane deciding which. A
            // list arrives as a single branch holding a sequence; branches
            // arrive as themselves.
            // Everything spread away: an empty list folded.
            "count" if branches.is_empty() => Ok(Number::ZERO),
            "empty" if branches.is_empty() => Ok(Number::ONE),
            "count" | "empty" if branches.len() == 1 => {
                let size = self
                    .list_operand(&branches[0])
                    .map_or(1, |items| items.len());
                Ok(if operation == "count" {
                    Number::integer(size as i128)
                } else if size == 0 {
                    Number::ONE
                } else {
                    Number::ZERO
                })
            }
            // Emptiness over branches: a fold always has some, so this is `0`
            // — the answer that makes `%` read it without a special case.
            "empty" => Ok(Number::ZERO),
            // How many branches there are, without reading any of them. The
            // one measure a fold cannot give you: `[sum]` over a sample tells
            // you the total, and a mean needs the count as well — with no
            // variadic macros, a caller could otherwise only write the count
            // in by hand and be wrong when the sample changed.
            "count" => Ok(Number::integer(branches.len() as i128)),
            // Magnitude. Expressible as a macro through the trichotomy gate,
            // and here anyway because every deviation-from-the-mean wants it
            // and the macro spelling costs three nested forms per use.
            //
            // Turned, it is the square root of the norm, which is usually
            // irrational — `[abs]` gives it when it is exact and names `[norm]`
            // when it is not, rather than rounding at a precision nobody chose.
            "abs" => self
                .quantity(branches.first().unwrap_or(&Expr::Ask), functions)?
                .magnitude(),
            // ── the quarter turn: the parts of a quantity, and its two sizes ──
            //
            // `^` is an involution, so it is a half turn; `i` is the thing whose
            // square is that. A quantity is written `($ 2 ([product] 3 i))` —
            // there is no second glyph, because `$` already assembles and
            // `[product]` already multiplies, and a turn is not a new operation.
            //
            // These four are the readings a turn needs that no fold gives: the
            // parts on their own, the reflection, and the size that is always
            // exact. Each answers a FLAT quantity, so everything downstream —
            // order, a regime, a grid — keeps working on what comes out.
            "flat" => Ok(self
                .quantity(branches.first().unwrap_or(&Expr::Ask), functions)?
                .flat_part()),
            "turned" => Ok(self
                .quantity(branches.first().unwrap_or(&Expr::Ask), functions)?
                .turn_part()),
            "conjugate" => Ok(self
                .quantity(branches.first().unwrap_or(&Expr::Ask), functions)?
                .conjugate()),
            // `a² + b²` — a quantity times its own conjugate. The one measure of
            // size a turned quantity always has exactly, which is why `[abs]`
            // points here when its own root is irrational.
            "norm" => self
                .quantity(branches.first().unwrap_or(&Expr::Ask), functions)?
                .norm(),
            // The nearest quantity on a coarser grid: `([round] value limit)`
            // where `limit` bounds the denominator.
            //
            // The plane is exact, and exactness compounds under iteration —
            // Newton's method on nine converges to a value that is three to
            // eleven figures and prints as a ratio of eleven-digit integers.
            // Without this, every iterative method here eventually produces an
            // answer no one can read, which is the complaint about floats
            // arriving from the other direction. Rounding is a thing a program
            // ASKS for, at a grid it names, rather than something the plane
            // does silently at a precision nobody chose.
            "round" | "nearest" => {
                let [value, limit] = branches else {
                    return Err(
                        "`round` takes a quantity and a bound on its denominator".to_string()
                    );
                };
                let value = self.quantity(value, functions)?;
                let limit = self.quantity(limit, functions)?;
                value.nearest(limit)
            }
            // The inverse, as a fold of one — so `(^ …)` and `([reciprocal] …)`
            // are the two inverses the plane has.
            "reciprocal" => self
                .quantity(branches.first().unwrap_or(&Expr::Ask), functions)?
                .reciprocal(),
            other => Err(format!("`{other}` is not a numeric mediation")),
        }
    }
}
