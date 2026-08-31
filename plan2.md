# Rebis type-system improvement plan

Status: proposed  
Scope: `src/category.rs`, its runtime integration, public API, CLI, tests, and type-system documentation  
Baseline: the current full test suite passes, but the audit found soundness, phase, scoping, and cost-contract gaps that existing tests do not exercise.

## Goal

Build a type system that can be trusted as an enforcement boundary. A successful check must mean that declarations were actually understood, universal types were checked universally, lexical and staging rules match the evaluator, composition rules model the runtime, and resource promises are either proven statically or enforced dynamically.

The work should preserve Rebis's small syntax and opt-in compatibility:

- A program with no `_` declarations must keep running as it does today.
- Once a program contains a type declaration, malformed or contradictory declarations must fail closed with actionable diagnostics.
- No checker pass may execute a model call or mutate the program/record.
- Unknown information may reduce precision, but it must never manufacture a proof.
- Type checking, rendering, CLI output, and runtime enforcement must agree on the same solved program.

## Audit summary

The highest-impact defects are:

| Area | Current failure | Required outcome |
|---|---|---|
| Declarations | Malformed `_` forms and overflowing budgets are silently ignored | Every declaration is recorded or diagnosed |
| Generics | A declared `forall A. A -> A` can silently specialize to `Number -> Number` | Check declared variables rigidly; instantiate only at use sites |
| Unification | A failed structural unification leaves partial substitutions behind | Unification is transactional and has an occurs check |
| Recursion | Mutually recursive definitions are solved/generalized one at a time | Infer an SCC monomorphically, then generalize it as a group |
| Definitions | Only a body's codomain is checked | Check routed input, structural arguments, result, and effects |
| Calls | Known wrong arities and several multi-argument mismatches pass | Statically reject every provable runtime arity/type failure |
| Bindings | `=` does not bind a type for its body | Maintain a lexical value-type environment with shadowing |
| Staging | Quoted or interpolated data is sometimes checked as executable code | Traverse each child according to its execution phase |
| Scopes | Definitions and declarations are flattened globally | Mirror the evaluator's lexical scopes and source-order shadowing |
| Squares | The mediator's internal product is reported as the square's external input | Unify branch inputs; return `common_input -> mediator_result` |
| Conditionals/sums | `%` mixes boolean choice with an unproven coproduct eliminator | Give `%` an honest rule; require real tagged cases before claiming exhaustiveness |
| Inversion | `^` discards the inferred type | Apply the dagger rule by reversing domain/codomain |
| Cost | The alleged lower bound can over-count lazy macro arguments, numeric blocks, loads, and interpolation | Use a sound effect expression with explicit uncertainty |
| Budgets | A minimum is compared with a maximum and described as enforcement | Prove an upper bound or enforce the limit at runtime |
| Dynamic code | Generated code and nested imports can bypass the type gate | Check code at every dynamic loading/execution boundary |
| Diagnostics | Diagnostics are unstructured strings without spans | Expose stable codes, spans, expected/found data, labels, and notes |

## Target architecture

### 1. Separate surface types from inference types

Introduce a parsed, spanned type AST and a distinct internal inference type.

```rust
enum TypeExpr {
    Named(Name),
    Arrow(Box<TypeExpr>, Box<TypeExpr>),
    Product { tag: Name, factors: Vec<TypeExpr> },
    Tagged { tag: Name, payload: Box<TypeExpr> },
    Sum(Vec<VariantExpr>),
    Variable(Name),
}

enum Ty {
    Named(TypeName),
    Arrow(Box<Ty>, Box<Ty>),
    Product(ProductTag, Vec<Ty>),
    Tagged(VariantTag, Box<Ty>),
    Sum(Vec<Variant>),
    BoundVar(BoundVarId),
    MetaVar(MetaVarId),
    Error,
}
```

`BoundVar` represents a declared universal variable. It is rigid while a definition is checked. `MetaVar` represents an inference hole and is the only kind the unifier may solve. This removes the current ambiguity in `Object::Var`.

Keep `Object` as a stable public/rendered form during migration, but do not use it to represent both binders and mutable inference state internally.

### 2. Model the two input channels explicitly

The current `domain` field is overloaded: sometimes it describes routed input and sometimes a product describing macro parameters. Replace that internal ambiguity with one function type:

```rust
struct FnType {
    routed_input: Ty,
    parameters: Vec<ParameterType>,
    result: Ty,
    effects: EffectScheme,
}
```

The existing declaration syntax must first be normalized into this representation through a compatibility layer. Before adding new surface syntax, write an ADR that defines:

- how `(_ f A B)` maps to routed input and parameters;
- how a product domain matching function arity maps to positional parameter types;
- how gathering parameters are represented;
- whether a macro parameter is a value of type `T`, staged syntax `Syntax<T>`, or one of those chosen explicitly;
- how mediators describe their gathered branch results without conflating that product with the square's external input.

Do not add more inference exceptions around the overloaded domain. Resolve the model first.

### 3. Use lexical, phase-aware environments

Use separate environments for:

- type aliases;
- term/function schemes;
- value bindings introduced by `=`;
- macro parameters;
- declarations and resource contracts;
- module exports.

Every traversal edge must state its phase:

```rust
enum Phase {
    Execute,
    Template,
    Quote,
    Interpolate,
    TypePosition,
}
```

This replaces the single `children()` traversal. For example:

- a macro's outer template is checked as executable after expansion normalization;
- a nested quote is inert syntax and is not recursively executed by the checker;
- `$` operands, flashback topics, supersede topics, context labels, and load paths are interpolated, not executed;
- an imaginary block executes its body and therefore uses the normal sequence rule;
- a type declaration's operands are read only by the type parser.

Scopes must be pushed and popped exactly where the evaluator does so nested definitions do not leak and source-order shadowing is deterministic.

### 4. Make schemes and diagnostics first-class public data

Expose quantified schemes rather than erasing quantification in `Signature`:

```rust
pub struct TypeScheme {
    pub quantified: Vec<TypeVariable>,
    pub function: FunctionType,
}
```

Replace string-only diagnostics with structured data:

```rust
pub struct TypeDiagnostic {
    pub code: DiagnosticCode,
    pub severity: Severity,
    pub primary: SourceSpan,
    pub message: String,
    pub expected: Option<RenderedType>,
    pub found: Option<RenderedType>,
    pub labels: Vec<Label>,
    pub notes: Vec<String>,
}
```

Rendering remains a presentation layer. Type variables must be alpha-normalized per signature so output does not depend on traversal order or unrelated declarations.

## Delivery plan

Each phase should land independently with regression tests. Do not combine the type-core rewrite, syntax changes, and runtime enforcement in one commit.

### Phase 0 - Characterize and freeze current behavior

1. Add `tests/type_system_regressions.rs` with every confirmed audit reproducer.
2. Mark each test as one of:
   - must keep passing;
   - currently false-positive;
   - currently false-negative;
   - compatibility behavior to deprecate.
3. Add black-box tests for `rebis typecheck` exit status, stdout, and stderr.
4. Record the standard-library baseline: parsed declarations, inferred macros, diagnostics, and solve time.
5. Add a test that every `_` form in the standard library becomes a valid alias/signature rather than merely counting source lines.

Exit criteria:

- Every bug in the audit has a named failing or characterization test.
- The baseline is deterministic on repeated runs.
- The existing untyped-program compatibility property remains green.

### Phase 1 - Fail-closed declaration parsing

1. Parse `_` into a dedicated `Declaration` result instead of several silent `Option` paths.
2. Diagnose:
   - wrong operand count;
   - non-symbol declaration targets;
   - malformed `(var ...)`;
   - empty or malformed sums;
   - non-tagged sum variants;
   - duplicate sum tags;
   - invalid character/call budgets;
   - integer overflow;
   - recursive aliases;
   - incompatible duplicate declarations in the same scope.
3. Validate unused aliases and their kinds, not only aliases reached by a morphism signature.
4. Preserve legal lexical shadowing while rejecting accidental duplicate declarations in one scope.
5. Make `signatures`, `solve`, the CLI, mandala rendering, and orchestration consume the same declaration table.

Exit criteria:

- Every syntactically present `_` is either represented or diagnosed.
- No invalid budget silently becomes unbounded.
- A malformed annotation prevents execution before any model call.

### Phase 2 - Replace the unifier and fix polymorphism

1. Split bound variables from metavariables.
2. Implement transactional unification using a rollback trail or checkpointed substitution map.
3. Keep the occurs check for every structural constructor.
4. Skolemize declared universals while checking their definition.
5. Instantiate a scheme with fresh metavariables at each use site.
6. Preserve declared schemes after implementation checking; never rewrite a universal declaration into a specialization.
7. Generalize only metavariables not free in the surrounding environment.
8. Compute strongly connected components of the call graph.
9. Infer all members of a recursive component against monomorphic placeholders, then generalize the component together.
10. Make type and effect results independent of definition order.

Required regressions:

- `forall A. A -> A` implemented with a `Number`-only helper is rejected.
- Failed product/arrow unification leaves the substitution unchanged.
- Mutually recursive definitions have identical alpha-equivalent types under every source permutation.
- Infinite recursive types fail by the occurs check without panicking.

Exit criteria:

- No quantified variable appears in the mutable substitution.
- SCC permutation properties pass for types, diagnostics, and costs.

### Phase 3 - Introduce lexical and staging correctness

1. Replace global collectors with a scope-building pass that mirrors evaluator scope boundaries.
2. Stop descending into inert quotes.
3. Check only the outer macro template as executable; preserve nested quotes as syntax values.
4. Distinguish interpolation operands from executable operands.
5. Preserve source-order definition and import shadowing.
6. Type `=` by:
   - inferring the bound value;
   - binding its result in a lexical value environment;
   - checking the body under that binding;
   - restoring the prior binding after the body.
7. Keep value bindings distinct from staged macro parameters.

Required regressions:

- An ill-typed arrow inside quoted data does not refuse a run.
- A quoted function is not hoisted into the executable namespace.
- An ill-typed executable macro template is still rejected.
- Type declarations and functions in sibling/nested scopes do not leak.
- A value produced as `A` and consumed from a binding as `B` is rejected.

Exit criteria:

- Static name resolution and runtime name resolution agree on a scope corpus.
- Every `Expr` child position has an explicit phase classification.

### Phase 4 - Define calls and parameters precisely

1. Adopt the explicit `FnType` model for routed input, structural parameters, result, and effects.
2. Check fixed macro arity whenever it is statically known.
3. Model gathering/spreading as an arity interval rather than skipping it.
4. Reject a declaration whose positional product does not match the function parameter list.
5. Infer higher-order applications by constraining an unknown local head to `Arrow(fresh_input, fresh_output)`.
6. Check higher-order application arity.
7. Remove unconditional suppression of failed bare-parameter unification.
8. If staged parameters are retained, represent them explicitly as `Syntax<T>` and check each expansion site; do not treat a failed ordinary unification as success.
9. Check a definition's routed input and result, not only its result.
10. Diagnose declarations without a matching definition only when the language contract requires a local implementation; preserve declared host/builtin interfaces explicitly.

Exit criteria:

- Every statically provable runtime `ArityMismatch` is rejected before execution.
- Multi-argument calls are checked positionally.
- A macro cannot claim `A -> C` while passing its input to a `B -> C` helper unless an explicit conversion exists.

### Phase 5 - Give every executable form an explicit typing rule

Implement a table-driven judgment for every `Expr` variant. At minimum:

- Identity: `forall A. A -> A`.
- Forward/backflow: producer result unifies with consumer routed input.
- Program/Compose: every executed child receives the shared input; unify their input requirements and return the last executable result.
- Imaginary: same type rule as its executed sequence; only evidence retention differs.
- Bind: value and body share routed input, with the value result added to the lexical environment.
- Effort/model/thought/dream/context/supersede/invariant: preserve the executable body's object type; separately check executable checks where applicable.
- Quote: return a syntax value and do not execute its contents.
- Unquote: legal only in a template context and typed through the staged parameter it expands.
- Invert: `A -> B` becomes `B -> A`.
- Numeric: return the chosen numeric/extent type and never inherit prompt effects from numeric syntax.
- Ask/load/source/flashback/meta: use explicit external, memory, or dynamic types/effects instead of unrelated fresh pairs.

#### Squares

For `([m] b1 ... bn)`:

1. Infer all branch types `X_i -> A_i`.
2. Unify every `X_i` into one external input `X`.
3. Require the mediator to consume the internal product `Tag<A_1, ..., A_n>`.
4. Check arguments of a call-headed mediator.
5. Reject a declared mediator whose domain is not a product of the right arity.
6. Return `X -> mediator_result`, never `mediator_product -> mediator_result`.

#### Conditionals and sums

Separate two concepts:

- `%` is a runtime boolean/gate choice. Its branches must agree on result; its input rule must match the shared runtime input.
- A tagged sum eliminator requires syntax that identifies variants. Leaf count alone is not exhaustiveness.

Until tag-correlated cases exist, rename the current leaf-count check to a structural case-count check and do not claim exhaustive pattern matching. When tagged cases are introduced, verify each tag exactly once and check each handler against that variant's payload.

Exit criteria:

- A valid producer into a square's common branch input passes.
- Branches requiring incompatible square inputs fail once with a focused diagnostic.
- A non-product or wrongly called mediator fails.
- Wrapping executable code in an effort/model/context does not erase its type.
- Inert/interpolated syntax does not create false type errors.

### Phase 6 - Replace scalar cost caching with a sound effect system

Represent costs as symbolic effects or intervals, not one cached scalar:

```rust
struct CostInterval {
    min_fires: u64,
    max_fires: UpperBound<u64>,
    min_weight: u64,
    max_weight: UpperBound<u64>,
}
```

The effect representation must also account for:

- lazy macro arguments and parameter-use multiplicity;
- ignored and duplicated parameters;
- branch choice (`min` for lower bounds, `max` for upper bounds);
- products/parallel branches that all execute;
- ambient effort flowing through macro calls;
- inner effort overriding outer effort;
- recursion and dynamic generation, whose upper bound may be unknown;
- numeric blocks, loads, recall, quote, and interpolation, which do not call a model;
- undefined calls, whose arguments do not run after expansion fails.

Rules:

1. Display the lower bound as a lower bound.
2. Accept a declared maximum statically only when the inferred upper bound is known and within it.
3. If the upper bound is unknown, retain the declaration for runtime enforcement; do not call it proven.
4. Compare `max_fires` with fires, not weighted cost. Add a separately named weight budget if needed.
5. Solve recursive effect equations per SCC and report `unbounded/unknown` honestly.

Required differential tests:

- For terminating deterministic programs, `min_fires <= actual_fires`.
- Whenever `max_fires` is known, `actual_fires <= max_fires`.
- Ignored arguments do not increase the minimum.
- Duplicated arguments affect the upper bound/multiplicity.
- Ambient `(: max ...)` remains visible through macro calls.
- Numeric and load forms have zero model-call effect.

Exit criteria:

- No program can be rejected because a claimed lower bound exceeds what it may actually fire.
- No accepted static ceiling is described as proven unless an upper bound proves it.

### Phase 7 - Enforce contracts at runtime boundaries

1. Enforce per-call fire ceilings when a static upper bound is unknown.
2. Measure character limits on the rendered output of every `Value`, including syntax values.
3. Recheck generated `><` syntax before it becomes the next executable node.
4. Typecheck dynamically imported modules before exposing their definitions.
5. Carry module declarations and schemes with exports instead of dropping them.
6. Preserve lexical import order so a module declaration cannot incorrectly override a later local declaration.
7. Extend the live type environment safely when generated/imported code introduces declarations.
8. Ensure every public execution entry point either enforces types or is explicitly documented/named as unchecked evaluation.

Exit criteria:

- Generated and nested-imported mismatches are refused before their first model call.
- Dynamic code cannot bypass `max_chars` or `max_fires`.
- CLI execution and library orchestration apply the same contract.

### Phase 8 - Professional diagnostics and tooling

1. Preserve source spans through parsing and macro/module provenance.
2. Assign stable diagnostic codes, for example:
   - `T0001` malformed declaration;
   - `T0002` unknown type constructor;
   - `T0101` unification mismatch;
   - `T0102` infinite type;
   - `T0201` call arity mismatch;
   - `T0301` non-product mediator;
   - `E0101` unproven resource ceiling.
3. Render one primary error with secondary labels instead of cascading strings.
4. Show expected/found types in both mathematical and `to_rebis` form where useful.
5. Include macro definition/call/import provenance in diagnostics.
6. Add `--json` output with a versioned schema.
7. Make `rebis check` optionally run the type/effect checker, or clearly retain `check` as syntax-only and document the distinction.
8. Keep human output stable with snapshot/golden tests.

Exit criteria:

- Every error points at source, names the violated rule, and provides structured expected/found data when applicable.
- IDE/host consumers do not need to parse prose.

### Phase 9 - Property, fuzz, conformance, and performance hardening

Expand generators to cover all expression variants and type constructs, including declarations, aliases, calls, bindings, quotes, imports, recursion, products, sums, and malformed forms.

Required properties:

- checker totality: no panic on any parsable program;
- declaration totality: every `_` produces a declaration or diagnostic;
- unifier rollback: failure does not change substitutions;
- substitution idempotence and occurs-check safety;
- alpha-renaming invariance for quantified types;
- alias transparency and recursive-alias rejection;
- definition-order invariance, including recursive SCC permutations;
- phase invariance: inert data cannot affect executable typing;
- lexical-scope agreement with the runtime;
- cost differential bounds against an instrumented oracle;
- diagnostics remain deterministic across runs;
- format/parse/typecheck round trips preserve schemes.

Add fuzz targets for:

- type-expression parsing;
- unification of deep recursive shapes;
- module/import resolution;
- generated-code checking;
- diagnostic rendering and JSON serialization.

Set performance budgets for the whole standard library and a synthetic large call graph. The intended target is near-linear collection plus union/find-like inference behavior, with no exponential alias expansion or repeated whole-program solve at ordinary call sites.

Exit criteria:

- Full test, property, fuzz-smoke, formatting, lint, and documentation checks pass.
- The standard library typechecks with zero ignored declarations.
- Solve time and peak memory stay within recorded budgets.

## Recommended implementation sequence

Use small, reviewable commits in this order:

1. Regression corpus and CLI tests.
2. Structured declaration parser; fail closed.
3. Transactional unifier and rigid generic checking.
4. SCC inference/generalization.
5. Phase-aware traversal and lexical environments.
6. Explicit function/channel model and arity checking.
7. `=`/`^`/wrapper/sequence rules.
8. Correct square rule.
9. Honest conditional/sum rule.
10. Symbolic cost intervals and differential tests.
11. Runtime resource enforcement.
12. Dynamic import/generation checking.
13. Structured/spanned diagnostics and JSON output.
14. Documentation cleanup, migration guide, fuzzing, and performance gates.

Run after every commit:

```text
cargo fmt --check
cargo check --all-targets
cargo test --all-targets
cargo clippy --all-targets -- -D warnings
```

## Compatibility and migration policy

- Keep untyped programs behaviorally unchanged.
- Warn for one release before removing an ambiguous legacy declaration interpretation, unless it is a fail-open safety bug.
- Treat malformed declarations as errors immediately; silently disabling a contract is not a compatibility feature.
- Provide a formatter/fix suggestion for any new declaration syntax.
- Keep old public entry points as adapters where practical, but introduce a versioned `TypecheckResult` rather than extending string diagnostics indefinitely.
- Document checked versus unchecked execution explicitly.
- Regenerate `docs/CATEGORY.md`, `docs/REFERENCE.md`, `README.md`, the paper, and CLI help from one normative rule table where possible.

## Definition of done

The type-system upgrade is complete when all of the following hold:

1. Every declaration is parsed or diagnosed; none fail open.
2. Explicit universals are rigid during definition checking and polymorphic at use sites.
3. Recursive groups infer deterministically and monomorphically before generalization.
4. Static scopes and phases match runtime scopes and phases.
5. Every `Expr` variant has an explicit object/effect rule.
6. Calls, bindings, squares, inversions, and wrappers preserve and enforce types correctly.
7. `%` is described no more strongly than its syntax can prove; real exhaustiveness requires tag-correlated cases.
8. Cost lower bounds never over-count, proven upper bounds never under-count, and unknown ceilings are enforced at runtime.
9. Generated code and dynamic imports pass through the same gate as source code.
10. Diagnostics are structured, spanned, stable, and usable by both humans and tools.
11. The standard library and examples contain zero ignored declarations and pass the full conformance suite.
12. The documentation contains no contradictory inference claims and is kept in sync by tests.

This order deliberately fixes fail-open behavior and inference soundness before expanding expressiveness. New syntax should be added only after the internal model can state clearly what routed input, structural parameters, results, and effects mean.
