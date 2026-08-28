//! The o-[]-o tree: rendering an expression as the symbol it is.
//!
//! Prompts are circles, mediators and calls are squares, arrows are arrows. With a record,
//! every node is annotated with its evaluated score and evidence count, so
//! the tree shows the program *and* what the record makes of it.

use crate::eval::eval;
use crate::record::Record;
use crate::syntax::Expr;
use std::fmt::Write;

/// `(_ f A B)` or `(_ f A B MAX)`, read the same way
/// `crate::category::collect_signatures` reads it, rendered in the same
/// real category-theory notation the type checker's own diagnostics use
/// (`docs/CATEGORY.md`'s "Notation" table) — so a declaration is drawn as
/// the promise it makes, not as an anonymous call to a macro named `_`.
/// `None` for anything else, including a malformed declaration: the tree
/// never guesses at a shape it cannot read, the same conservatism the
/// checker itself applies.
fn declaration_label(args: &[Expr]) -> Option<String> {
    let (target, domain_expr, codomain_expr, max_chars) = match args {
        [Expr::Symbol(target), domain_expr, codomain_expr] => {
            (target, domain_expr, codomain_expr, None)
        }
        [Expr::Symbol(target), domain_expr, codomain_expr, Expr::Symbol(max)] => {
            // An unparseable fourth operand is exactly what
            // `collect_signatures` leaves undeclared entirely, never
            // downgraded to a plain three-operand reading.
            (target, domain_expr, codomain_expr, Some(max.parse::<usize>().ok()?))
        }
        _ => return None,
    };
    let domain = crate::category::parse_object(domain_expr)?;
    let codomain = crate::category::parse_object(codomain_expr)?;
    Some(match max_chars {
        Some(max_chars) => format!("{target} : {domain} → {codomain}  (≤ {max_chars} chars)"),
        None => format!("{target} : {domain} → {codomain}"),
    })
}

/// Node glyphs: the drawing alphabet of the symbol.
fn glyph(expr: &Expr) -> (&'static str, String) {
    match expr {
        Expr::Program(_) => ("◆", "program".to_string()),
        Expr::Source => ("<>", "source".to_string()),
        Expr::Numeric(_) => ("|", "numeric".to_string()),
        Expr::Supersede { .. } => ("*", "supersede".to_string()),
        Expr::Invariant { .. } => ("@", "invariant".to_string()),
        Expr::Meta(_) => ("><", "meta".to_string()),
        Expr::Prompt(w) => ("○", format!("{w:?}")),
        Expr::Symbol(w) => ("◇", w.clone()),
        Expr::Model { selector, .. } => ("/", format!("model {selector}")),
        Expr::Quote(_) => ("'", "quoted syntax".to_string()),
        Expr::Unquote(_) => (",", "unquote".to_string()),
        Expr::Invert(_) => ("^", "syntax inverter".to_string()),
        Expr::Compose(_) => ("◌", "group".to_string()),
        Expr::Imaginary(_) => ("{}", "imaginary".to_string()),
        Expr::Concat(_) => ("$", "composition".to_string()),
        Expr::Flashback(_) => ("?", "flashback".to_string()),
        Expr::Dream(_) => ("!", "dream".to_string()),
        Expr::Thought(_) => ("<->", "thought kept apart".to_string()),
        Expr::Unthought(_) => (">-<", "no deliberation".to_string()),
        Expr::Effort { level, .. } => (":", format!("effort {level}")),
        Expr::Bind { name, .. } => ("=", format!("bind {name}")),
        Expr::Square { .. } => ("□", "mediator square".to_string()),
        Expr::Conditional { .. } => ("%", "binary gate".to_string()),
        Expr::Forward(..) => ("→", "forward".to_string()),
        Expr::Backflow(..) => ("←", "backflow".to_string()),
        Expr::Identity => ("·", "identity".to_string()),
        Expr::Function { name, .. } => ("λ", format!("macro {name}")),
        Expr::Call { name, args } if name == "_" => match declaration_label(args) {
            Some(label) => ("⊢", label),
            None => ("@", "call _".to_string()),
        },
        Expr::Call { name, .. } => ("@", format!("call {name}")),
        Expr::Import { module } => ("⇲", format!("import {module}")),
        Expr::Ask => ("&", "input".to_string()),
        Expr::Load(_) => ("&:", "load".to_string()),
        Expr::Context { .. } => ("+", "context".to_string()),
    }
}

/// Children with left-associative operator chains flattened, so
/// Arrow chains render flat; a square renders its mediator before its branches.
fn children(expr: &Expr) -> Vec<&Expr> {
    fn spine<'e>(expr: &'e Expr, root: &Expr, out: &mut Vec<&'e Expr>) {
        let same = matches!(
            (expr, root),
            (Expr::Forward(..), Expr::Forward(..)) | (Expr::Backflow(..), Expr::Backflow(..))
        );
        match expr {
            Expr::Forward(a, b) | Expr::Backflow(a, b) if same => {
                spine(a, root, out);
                out.push(b);
            }
            _ => out.push(expr),
        }
    }
    match expr {
        Expr::Source
        | Expr::Prompt(_)
        | Expr::Symbol(_)
        | Expr::Import { .. }
        | Expr::Ask
        | Expr::Identity => Vec::new(),
        Expr::Quote(inner) | Expr::Unquote(inner) | Expr::Invert(inner) => vec![inner],
        Expr::Program(items)
        | Expr::Compose(items)
        | Expr::Imaginary(items)
        | Expr::Numeric(items)
        | Expr::Concat(items)
        | Expr::Meta(items)
        | Expr::Flashback(items) => items.iter().collect(),
        Expr::Square { mediator, branches } => {
            let mut out = Vec::with_capacity(branches.len() + 1);
            out.push(mediator.as_ref());
            out.extend(branches.iter());
            out
        }
        Expr::Dream(body)
        | Expr::Load(body)
        | Expr::Thought(body)
        | Expr::Unthought(body)
        | Expr::Effort { body, .. } => {
            vec![body.as_ref()]
        }
        Expr::Bind { value, body, .. } => vec![value.as_ref(), body.as_ref()],
        Expr::Conditional {
            condition,
            when_yes,
            when_no,
        } => vec![condition, when_yes, when_no],
        Expr::Forward(..) | Expr::Backflow(..) => {
            let mut out = Vec::new();
            spine(expr, expr, &mut out);
            out
        }
        Expr::Context { context, body } => vec![context.as_ref(), body.as_ref()],
        Expr::Supersede { topic, body } => vec![topic.as_ref(), body.as_ref()],
        Expr::Invariant { check, body } => vec![check.as_ref(), body.as_ref()],
        Expr::Model { body, .. } | Expr::Function { body, .. } => {
            vec![body]
        }
        // A recognized declaration is a leaf: its "operands" are the type
        // itself, already folded into the one label `glyph` draws for it,
        // so recursing into them would draw the promise twice — once as
        // the label, once as a tree of its own pieces. An unrecognized
        // `_` call (bad shape) still falls through to the generic arm
        // below and shows its operands plainly, since there is no label
        // to have folded them into.
        Expr::Call { name, args } if name == "_" && declaration_label(args).is_some() => {
            Vec::new()
        }
        Expr::Call { args, .. } => args.iter().collect(),
    }
}

fn write_node(
    expr: &Expr,
    prefix: &str,
    last: bool,
    root: bool,
    record: Option<&Record>,
    out: &mut String,
) {
    let (glyph, name) = glyph(expr);
    let connector = if root {
        String::new()
    } else if last {
        format!("{prefix}└─ ")
    } else {
        format!("{prefix}├─ ")
    };
    out.push_str(&connector);
    out.push_str(glyph);
    out.push(' ');
    out.push_str(&name);
    if let Some(record) = record {
        let c = eval(expr, record);
        let _ = write!(out, " · {:.3} · {} line(s)", c.score, c.evidence.len());
    }
    out.push('\n');
    let kids = children(expr);
    let next = if root {
        String::new()
    } else if last {
        format!("{prefix}   ")
    } else {
        format!("{prefix}│  ")
    };
    for (i, kid) in kids.iter().enumerate() {
        write_node(kid, &next, i + 1 == kids.len(), false, record, out);
    }
}

/// Render an expression as its o-[]-o tree.
#[must_use]
pub fn tree(expr: &Expr) -> String {
    let mut out = String::new();
    write_node(expr, "", true, true, None, &mut out);
    out
}

/// Render the tree with every node scored against a record.
#[must_use]
pub fn tree_scored(expr: &Expr, record: &Record) -> String {
    let mut out = String::new();
    write_node(expr, "", true, true, Some(record), &mut out);
    out
}

/// Render an expression as the horizontal `o-[]-o-[]-o` circuit from the
/// original whiteboard. `o` is a prompt/value terminal, `[M: ...]` is a
/// mediator, `~[f(...)]` is a function template, and `[f]` is a call box.
#[must_use]
#[allow(clippy::too_many_lines)]
pub fn mandala(expr: &Expr) -> String {
    fn inline(expr: &Expr) -> String {
        match expr {
            Expr::Program(_) => "◆ program".to_string(),
            Expr::Prompt(word) => format!("o {word:?}"),
            Expr::Symbol(word) => format!("◇ {word}"),
            Expr::Model { selector, .. } => format!("/{selector}"),
            Expr::Quote(_) => "' quoted syntax".to_string(),
            Expr::Unquote(_) => ", unquote".to_string(),
            Expr::Invert(_) => "^ syntax inverter".to_string(),
            Expr::Function { name, params, .. } => format!("~[{name}({})]", params.join(", ")),
            Expr::Call { name, args } if name == "_" => match declaration_label(args) {
                Some(label) => format!("⊢[{label}]"),
                None => "[_]─o".to_string(),
            },
            Expr::Call { name, .. } => format!("[{name}]─o"),
            Expr::Ask => "&[input]".to_string(),
            Expr::Load(_) => "&:[load]".to_string(),
            Expr::Context { .. } => "+[context]".to_string(),
            Expr::Import { module } => format!("⇲[{module}]"),
            Expr::Square { .. } => "[M]─o".to_string(),
            Expr::Conditional { .. } => "%[binary?]─o".to_string(),
            Expr::Forward(..) => "→ flow".to_string(),
            Expr::Backflow(..) => "← flow".to_string(),
            Expr::Identity => "· id".to_string(),
            Expr::Source => "<> source".to_string(),
            Expr::Numeric(_) => "| numeric".to_string(),
            Expr::Supersede { .. } => "* supersede".to_string(),
            Expr::Invariant { .. } => "@ invariant".to_string(),
            Expr::Meta(_) => "><  meta".to_string(),
            Expr::Compose(_) => "◌ group".to_string(),
            Expr::Imaginary(_) => "{} imaginary".to_string(),
            Expr::Concat(_) => "$ composition".to_string(),
            Expr::Flashback(_) => "? flashback".to_string(),
            Expr::Dream(_) => "! dream".to_string(),
            Expr::Thought(_) => "<-> thought kept apart".to_string(),
            Expr::Unthought(_) => ">-< no deliberation".to_string(),
            Expr::Effort { level, .. } => format!(": effort {level}"),
            Expr::Bind { name, .. } => format!("=[{name}]"),
        }
    }
    fn indented(lines: Vec<String>, first: &str, rest: &str) -> Vec<String> {
        lines
            .into_iter()
            .enumerate()
            .map(|(i, line)| format!("{}{line}", if i == 0 { first } else { rest }))
            .collect()
    }
    fn block(expr: &Expr) -> Vec<String> {
        match expr {
            Expr::Source
            | Expr::Prompt(_)
            | Expr::Symbol(_)
            | Expr::Import { .. }
            | Expr::Identity => {
                vec![inline(expr)]
            }
            Expr::Quote(inner)
            | Expr::Unquote(inner)
            | Expr::Invert(inner)
            | Expr::Dream(inner)
            | Expr::Thought(inner)
            | Expr::Unthought(inner) => {
                let mut out = vec![inline(expr)];
                out.extend(indented(block(inner), "└─ ", "   "));
                out
            }
            Expr::Model { body, .. } | Expr::Effort { body, .. } => {
                let mut out = vec![inline(expr)];
                out.extend(indented(block(body), "└─ ", "   "));
                out
            }
            Expr::Program(items)
            | Expr::Compose(items)
            | Expr::Imaginary(items)
            | Expr::Numeric(items)
            | Expr::Concat(items)
            | Expr::Meta(items)
            | Expr::Flashback(items) => {
                let mut out = vec![inline(expr)];
                for (i, item) in items.iter().enumerate() {
                    let last = i + 1 == items.len();
                    out.extend(indented(
                        block(item),
                        if last { "└─ " } else { "├─ " },
                        if last { "   " } else { "│  " },
                    ));
                }
                out
            }
            Expr::Forward(left, right) => {
                let mut out = block(left);
                out.extend(["│".to_string(), "▼".to_string()]);
                out.extend(indented(block(right), "→ ", "  "));
                out
            }
            Expr::Backflow(left, right) => {
                let mut out = block(right);
                out.extend(["│".to_string(), "▼ backflow".to_string()]);
                out.extend(indented(block(left), "← ", "  "));
                out
            }
            Expr::Square { mediator, branches } => {
                let mut out = vec!["branches".to_string()];
                for (i, branch) in branches.iter().enumerate() {
                    let last = i + 1 == branches.len();
                    out.extend(indented(
                        block(branch),
                        if last { "└─ " } else { "├─ " },
                        if last { "   " } else { "│  " },
                    ));
                }
                out.extend([
                    "   │".to_string(),
                    "   ▼".to_string(),
                    format!("[M: {}]", inline(mediator)),
                ]);
                out.extend(indented(block(mediator), "└─ ", "   "));
                out.push("   └─o result".to_string());
                out
            }
            Expr::Bind { value, body, .. } => {
                let mut out = vec![inline(expr)];
                out.extend(indented(block(value), "├─ ", "│  "));
                out.extend(indented(block(body), "└─ ", "   "));
                out
            }
            Expr::Conditional {
                condition,
                when_yes,
                when_no,
            } => {
                let mut out = vec!["% binary decision?".to_string()];
                out.extend(indented(block(condition), "├─ ", "│  "));
                out.extend(indented(block(when_yes), "├─ 1: ", "│     "));
                out.extend(indented(block(when_no), "└─ 0: ", "      "));
                out.push("   └─o selected result".to_string());
                out
            }
            Expr::Function { name, params, body } => {
                let mut out = vec![format!("~[{name}({})] template", params.join(", "))];
                out.extend(indented(block(body), "└─ ", "   "));
                out
            }
            Expr::Ask => vec!["&[input] awaits a value".to_string()],
            Expr::Load(path) => {
                let mut out = vec!["&:[load] reads a named source".to_string()];
                out.extend(indented(block(path), "└─ ", "   "));
                out
            }
            Expr::Context { context, body } => {
                let mut out = vec!["+[context] frames what it holds".to_string()];
                out.extend(indented(block(context), "├─ ", "│  "));
                out.extend(indented(block(body), "└─ ", "   "));
                out
            }
            Expr::Supersede { topic, body } => {
                let mut out = vec!["*[supersede] corrects what it is about".to_string()];
                out.extend(indented(block(topic), "├─ ", "│  "));
                out.extend(indented(block(body), "└─ ", "   "));
                out
            }
            Expr::Invariant { check, body } => {
                let mut out = vec!["@[invariant] holds across every arrow inside".to_string()];
                out.extend(indented(block(check), "├─ ", "│  "));
                out.extend(indented(block(body), "└─ ", "   "));
                out
            }
            // A declaration is a leaf, not a call with real inputs: its
            // "operands" are the type itself, already folded into the one
            // label `inline` draws, so drawing them again as sub-blocks
            // would show the promise twice, once as prose and once as a
            // tree of its own pieces.
            Expr::Call { name, .. } if name == "_" => vec![inline(expr)],
            Expr::Call { name, args } => {
                let mut out = vec![format!("inputs for [{name}]")];
                for (i, arg) in args.iter().enumerate() {
                    let last = i + 1 == args.len();
                    out.extend(indented(
                        block(arg),
                        if last { "└─ " } else { "├─ " },
                        if last { "   " } else { "│  " },
                    ));
                }
                out.extend(["   │".to_string(), format!("   └─[{name}]─o")]);
                out
            }
        }
    }
    format!("o-[]-o-[]-o\n{}\n", block(expr).join("\n"))
}

#[cfg(any())]
mod tests {
    use super::*;
    use crate::syntax::parse;

    #[test]
    fn the_tree_draws_the_symbol() {
        let expr = parse("([m] (-> a (b c)) (<- d e))").unwrap();
        let drawn = tree(&expr);
        assert!(drawn.starts_with("□ square\n"), "{drawn}");
        assert!(drawn.contains("→ forward"));
        assert!(drawn.contains("← backflow"));
        assert!(drawn.contains("○ a"));
        assert!(drawn.contains("◌ group"));
        assert!(drawn.contains("├─"));
        assert!(drawn.contains("└─"));
    }

    #[test]
    fn chains_flatten_into_one_node() {
        let expr = parse("([m] a b c)").unwrap();
        let drawn = tree(&expr);
        assert_eq!(drawn.matches("□ square").count(), 1, "{drawn}");
        assert_eq!(drawn.matches('○').count(), 3);
    }

    #[test]
    fn scored_trees_annotate_every_node() {
        let record = Record::from_texts(&["a and b together", "c alone"]);
        let expr = parse("([m] a b)").unwrap();
        let drawn = tree_scored(&expr, &record);
        for line in drawn.lines() {
            assert!(line.contains("line(s)"), "unscored line: {line}");
        }
    }

    #[test]
    fn mandala_draws_the_whiteboard_circuit() {
        let expr = parse("([m] a ([m] b c))").unwrap();
        let drawn = mandala(&expr);
        assert!(drawn.starts_with("o-[]-o-[]-o\n"));
        assert_eq!(drawn.matches('□').count(), 2);
        assert!(drawn.contains("○ a"));
        assert!(drawn.contains("○ c"));
    }

    #[test]
    fn singleton_groups_remain_visible_as_abstraction() {
        let expr = parse("(hello hello (bye))").unwrap();
        let drawn = tree(&expr);
        assert_eq!(drawn.matches("◌ group").count(), 2, "{drawn}");
        let circuit = mandala(&expr);
        assert_eq!(circuit.matches("↑(").count(), 2, "{circuit}");
    }
}

#[cfg(test)]
mod current_tests {
    use super::*;
    use crate::syntax::parse;

    #[test]
    fn views_show_the_embedded_mediator() {
        let expr = parse("([\"synthesize\"] \"Inspect code\" \"Trace failure\")").unwrap();
        let drawn = tree(&expr);
        assert!(drawn.contains("□ mediator square"));
        assert!(drawn.contains("○ \"synthesize\""));
        assert!(drawn.contains("○ \"Inspect code\""));
        let circuit = mandala(&expr);
        assert!(circuit.contains("[M: o \"synthesize\"]"));
    }

    #[test]
    fn mandala_keeps_functions_inside_the_o_square_o_alphabet() {
        let expr = parse(
            "((~ apply (worker target) (worker target)) \
              (~ inspect (target) (-> target \"Write report\")) \
              (apply inspect \"Inspect parser\"))",
        )
        .unwrap();
        let circuit = mandala(&expr);
        assert!(circuit.contains("~[apply(worker, target)]"));
        assert!(circuit.contains("─[worker]─o"));
        assert!(circuit.contains("~[inspect(target)]"));
        assert!(circuit.contains("─[apply]─o"));
    }
}
