
This is the per-macro contract sheet for the embedded Rebis standard library.
The implementation remains the authority, but each entry below states what
the arguments mean, what kind of expression each higher-order argument should
be, and where repeated syntax spends model calls.

Module paths stay under `std/...`; public macro symbols always use the
`std-` prefix so importing standard modules cannot silently collide with
collection or user macros.

Structural macros do not contain prompt text. The examples use placeholder
symbols such as inspect or task; define those in a surrounding program before
running an example. A worker, judge, merger, or stop argument is normally a
bare macro symbol. A branch or continuation argument is a complete expression
when the entry says so.

## Kernel

### std/assurance

std-verified(judge, worker, verifier, task) compares an independent worker result
with the same worker result passed through a verifier. The judge receives two
branches. Cost: worker twice, verifier once.

    (std-verified verified-plan design verify migration-task)

std-review(judge, worker, critic, repairer, task) preserves an untouched attempt
beside a sequential worker-to-critic-to-repairer attempt. Cost: worker twice,
critic once, repairer once.

    (std-review safest-plan design attack repair retry-queue-task)

std-repair-until(worker, critic, repairer, stop, value) repeats the three-stage
repair pipeline until stop returns yes. Cost: one stop plus one full pipeline
per non-terminal round; runtime budgets are the hard bound.

    (std-repair-until improve attack repair settled draft)

### std/flow

std-apply(worker, value) calls one higher-order worker on one value. Cost: the
worker's own cost.

    (std-apply inspect task)

std-compose(outer, inner, value) runs inner on value and routes that result into
outer. It is the three-argument form of function composition.

    (std-compose summarize verify task)

std-flip(worker, a, b) calls a binary worker with its two arguments reversed.

    (std-flip compare expected actual)

std-twice(work) sends the result of work back through the same work expression.
Cost: work twice.

    (std-twice inspect-task)

std-fan(judge, left, right) evaluates two complete branch expressions and
mediates them. A symbol judge is deterministic; a prompt or program judge
executes normally.

    (std-fan strongest-plan plan-a plan-b)

std-fan-three(judge, a, b, c) is the three-branch form of std-fan. Cost: one
evaluation of each branch.

    (std-fan-three strongest-plan plan-a plan-b plan-c)

### std/spread

std-best-of-two(judge, work) evaluates work std-twice and selects through judge.

    (std-best-of-two verified-plan (design task))

std-best-of-three(judge, work) evaluates work three times. Use a symbol judge for
three attempts with no additional model call.

    (std-best-of-three verified-plan (design task))

std-best-of-five(judge, work) evaluates work five times. This is intentionally
explicit rather than a numeric variadic form because Rebis has no numerals or
variadic macro parameters.

    (std-best-of-five verified-plan (design task))

### std/map

std-map-two(merge, worker, a, b) runs one worker over two static inputs and
mediates the results.

    (std-map-two std-reconciled inspect left-input right-input)

std-map-three(merge, worker, a, b, c) is the three-input form. Cost: worker three
times.

    (std-map-three std-reconciled inspect first second third)

std-zip(merge, left-worker, right-worker, value) applies two different workers to
one value and mediates their results.

    (std-zip std-reconciled inspect operate task)

### std/gate

std-gate(topic, work) accepts one work result only when its content round-trips
onto the deterministic topic. It yields no output when the result is off-topic.

    (std-gate parser-benchmark (inspect task))

std-or-else(topic, primary, fallback) evaluates both branches and deterministically
keeps the answer that best closes on topic; ties prefer primary. This is eager,
unlike std-try-else.

    (std-or-else rollback-plan (primary task) (fallback task))

std-audit(judge, work, redo) evaluates two independent derivations and gives both
to the judge.

    (std-audit strongest-plan (design task) (design task))

### std/control

These wrappers expose the core lazy gate without changing its semantics. `%`
evaluates one condition, accepts only `0` or `1`, and evaluates one of two
explicit continuations. `std/control` imports `std/canon`, so each condition
is routed through `std-binary`; its `$`-composed instruction asks for one token
before the runtime validates the answer.

std-if(condition, when-one, when-zero) is the direct three-way form.

    (std-if (ready task) (ship task) (hold task))

std-when(condition, body) runs body only for 1; the 0 path is the inert
`nothing` symbol. std-unless(condition, body) mirrors it for 0.

    (std-when (approved patch) (deploy patch))
    (std-unless (healthy service) (open-incident service))

std-guard(condition, success, failure) names the same two-continuation seam
when the gate is part of a larger policy.

    (std-guard (valid input) (accept input) (reject input))

### std/loops

std-loop(value, step, stop) repeats step until stop returns yes. step and stop are
macro symbols; value is the current complete expression. The current value is
reused in the stop check and selected continuation.

    (std-loop task improve settled)

std-stabilize(value, step, same) repeats refinement until same says the current
and next values agree. Cost: the step may run in the comparator, selected
branch, and next round.

    (std-stabilize task improve std-agreed)

## Strategy

### std/evolve

std-evolve(judge, improver, value) places the current value beside one improved
candidate and lets judge select. Cost: improver once.

    (std-evolve strongest-plan improve draft)

std-ascend(value, improver, judge, stop) repeatedly evolves the value until stop
returns yes. It is a bounded hill-climbing topology, not a correctness oracle.

    (std-ascend draft improve strongest-plan settled)

### std/debate

std-debate(judge, advocate, critic, claim) evaluates advocate and critic on one
claim and mediates them.

    (std-debate strongest-case advocate critic claim)

std-panel-three(judge, lens-a, lens-b, lens-c, task) runs three perspective
workers over one task and mediates them.

    (std-panel-three strongest-plan engineer operator customer task)

std-cross-examine(worker, examiner, value) routes a worker result into its
examiner. The examiner receives the worker output as INPUT.

    (std-cross-examine draft attack task)

std-red-team(judge, builder, attacker, repairer, task) compares the original build
with a repairer result produced after the attacker sees the build. Cost:
builder twice, attacker once, repairer once.

    (std-red-team safest-plan build attack repair task)

### std/dialectic

std-diamond(reconcile, premise, consequence) reads one relation forward and in
backflow, then mediates both orientations.

    (std-diamond std-reconciled premise consequence)

std-reversible(claim, inverter) sends the inverted claim back into the original
claim frame. The inverter is a one-argument macro symbol.

    (std-reversible claim std-invert)

std-synthesis(synthesizer, thesis, antithesis) mediates the thesis beside an
antithesis grounded back into the thesis.

    (std-synthesis std-reconciled thesis antithesis)

std-face(name, reconcile, a, b, c) creates a three-edge doubled-direction
relationship under a named invariant. Cost: six directional readings and
four mediations.

    (std-face invariant std-reconciled a b c)

std-anneal(structure, deepen, settled) recursively deepens a whole structure
until settled returns yes. Cost: the structure and its deepener re-fire each
round; bound both expansion and model budgets.

    (std-anneal lattice deepen settled)

### std/canon

std-binary(question) appends the exact 0/1 answer contract and is the standard
condition wrapper.

    (std-binary (-> task classifier-question))

std-agreed(left, right) is the canonical phrasal comparator for two results.

    (std-agreed left right)

std-reconciled(left, right) asks for one account that preserves the useful
distinctions between two results.

    (std-reconciled left right)

std-invert(claim) asks for the strongest opposite claim and its prediction.

    (std-invert claim)

std-steelman(claim) asks for the strongest possible opposite position.

    (std-steelman claim)

### std/shape

std-final-only(work) requests only the deliverable, without a preamble.

    (std-final-only task)

std-one-word(work) constrains the result to one word.

    (std-one-word classification-task)

std-stepwise(work) requests a visible sequence of reasoning steps and a result.

    (std-stepwise task)

std-with-evidence(work) requires every claim to carry its supporting evidence.

    (std-with-evidence report)

The shape macros are phrasal and therefore intentionally cost one additional
prompt stage each.

## Search and control

### std/search

std-try-else(accept, primary, fallback) runs accept on primary and lazily expands
fallback only when accept returns no. The three arguments are macro symbols or
complete expressions as appropriate to their use.

    (std-try-else std-binary primary fallback)

std-route-two(first-kind, specialist-a, specialist-b, task) classifies once and
expands only the selected specialist.

    (std-route-two parser-kind parser-specialist runtime-specialist task)

std-route-three(first-kind, second-kind, a, b, c, task) nests std-route-two for a
three-way lazy dispatch. The second classifier only runs when its branch is
selected.

    (std-route-three parser-kind runtime-kind parser runtime integration task)

std-dnc(task, simple, direct, left, right, merger) solves simple tasks directly;
otherwise it splits into left and right tasks, recursively solves both, and
mediates them. Cost is exponential in depth unless simple returns yes.

    (std-dnc task simple direct split-left split-right std-reconciled)

std-tot(value, expand, judge, stop) makes three expansions, selects one, and
recurses until stop returns yes. Cost: three expansions per non-terminal round
plus the judge and stop work.

    (std-tot draft expand strongest-plan settled)

### std/tournament

std-tournament-four(judge, work) builds four attempts as two semifinals and a
final. Cost: work four times and judge three times when judge is a prompt.

    (std-tournament-four strongest-plan (design task))

std-playoff(judge, semi-a, semi-b) mediates two prepared semifinal expressions.

    (std-playoff strongest-plan semifinal-a semifinal-b)

std-consensus-three(reconciler, work) evaluates work three times and merges all
three results instead of selecting one.

    (std-consensus-three std-reconciled (design task))

This module re-exports std/spread, so std-best-of-two, std-best-of-three, and
std-best-of-five are also available after importing std/tournament.

### std/reflexion

std-reflexion(worker, critic, task) attempts the task, critiques the attempt, and
retries with the critique as INPUT. Cost: worker twice, critic once.

    (std-reflexion solve critic task)

std-exchange(advocate, critic, claim) alternates advocate, critic, advocate in a
sequential arrow.

    (std-exchange advocate critic claim)

std-duel(judge, advocate, critic, claim) runs two exchanges with opposite final
speakers and mediates them.

    (std-duel strongest-case advocate critic claim)

### std/committee

std-chaired-panel(chair, judge, a, b, c, task) routes the chair's criteria into
three independent panel branches before judging them.

    (std-chaired-panel chair strongest-plan engineer operator customer task)

std-quorum(agree, proceed, abort, left, right) runs agree as a lazy condition and
expands exactly one complete continuation expression. proceed and abort are
not implicit zero-argument calls.

    (std-quorum std-agreed (ship task) (hold task) left right)

std-campaign(planner, executor, reviewer, task) routes a plan into execution and
the execution into review. Cost: one call graph for each stage.

    (std-campaign plan execute std-review task)

## Restart, gating, duality, and the host seam

### std/spiral

Fibonacci restart scheduling. Budgets are lengths of text, not numerals, so the
recurrence is concatenation and the whole ladder is assembled during expansion
with no model call. The gate stops the ladder; runtime budgets are the hard
backstop.

std-next(a, b) is the recurrence: the successor of two rungs is the two rungs
written next to each other. Cost: nothing fires.

    (std-next eight thirteen)

std-draw(frame, work, budget, crossing) is one banished working. frame is a
one-argument macro composing the directive from the budget; work is a
one-argument worker. The crossing arrives as INPUT through an arrow, never
through frame — a crossing is a computed value and `$` interpolates only inert
text. Cost: crossing once, worker once.

    (std-draw directive repair eight opening-verdict)

std-solar / std-lunar(frame, distil, work, gate, crossing, budget, grown) are the
two universes. distil is a one-argument macro producing the verdict that
survives banishment; gate is a one-argument 0/1 judge. std-lunar wraps the
working in `^`, so the twin is the same intent drawn backwards rather than the
same prompt retried; the two macros are mutually recursive, which carries the
polarity with no state. Cost: the attempt is spliced twice — once in the gate,
once in the selected continuation.

std-spiral(frame, distil, work, gate, crossing, seed, grown) enters the ladder
solar-first. seed and grown are the first two rungs, so an ablation against a
doubling schedule is a change of arguments.

    (std-spiral directive verdict-of repair accepted opening eight thirteen)

std-restart(...) is the same ladder without polarity, for the ablation and for
workers whose orientation carries no meaning.

### std/sieve

Short-circuit gating over several judges. The language cannot synthesize a bare
0 or 1, so these compose control rather than conditions: each nests `%` so a
later judge expands only when an earlier one left the decision open. A rejected
sieve pays for one judge, not all of them — order the cheapest, most decisive
judge first.

std-when-both(first, second, value, body) runs body only when both judges accept.
std-when-either(first, second, value, body) runs body when either accepts.
std-guard-both / std-guard-either(first, second, value, accepted, rejected) add an
explicit rejection continuation. std-sieve-three(first, second, third, value, body)
chains three gates.

    (std-when-both compiles tested patch (ship patch))

### std/mirror

Orientation duality as a combinator. `^` changes a working's meaning without
firing anything.

std-mirror(work) is the dual reading. std-both-ways(judge, work) runs both
orientations and converges them; std-obverse(judge, worker, value) is the same
for a worker applied to a value. Cost: the working fires twice.
std-alternate(value, step, stop) iterates with each round's result inverted, so
consecutive rounds approach from opposite directions.

    (std-both-ways strongest-reading (-> evidence claim))

### std/seam

Host-in-the-loop, through the `&` input port — the only place a value reaches a
program from outside it, and the only gate in the library that is not a
judgement. A port symbol used where a value flows yields the host's value with
no model call, so mechanical fitness (tests, a compiler, a proof checker, a
supervisor) reaches a program here or nowhere.

A port name is not a value: the evaluator never substitutes it and shadows a
same-named parameter inside the body, so no macro can parameterize one. These
macros fix the canonical port name `seam`; nested uses share it, and a program
needing two distinct inputs writes `&` directly.

std-await(body) receives the port and runs body with it bound. std-received(work)
runs work and takes the host's delivered value as the result.
std-gated-by(work, accepted, rejected) runs work and lets the host decide — the
decision costs nothing and no answer can argue with it.
std-supervised(work, follow) continues under the host's direction.

    (std-gated-by (repair task) (ship task) (banish task))

## Composition rules

Choose a square when independent readings should be preserved for one
mediator. Choose an arrow when a later stage must receive the previous answer.
Choose `%` when exactly one continuation should expand. `[]` is never a
conditional: all branches run before mediation. Choose a symbol mediator when
a record-based topical gate is sufficient; choose a prompt or program
mediator when semantic synthesis is required.

The standard library does not hide resource use. Repeated parameters are
intentional and are called out above and inline in the source. Before running
recursive macros, set expansion, model-call, and concurrency limits in the
host. A deterministic judge can remove a model call, but it cannot replace
tests, compilers, or other mechanical evidence.
