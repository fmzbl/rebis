# Rebis in Brief

## Abstract

Rebis is a small S-expression language whose only primitive effect is a
language-model call. It does not try to make one call better. It makes the
organization around calls explicit and readable: which work is sequential,
which is independent, what converges, what is remembered, what a call is
allowed to spend, and who answers it.

This paper is the compressed account — the alphabet, the guarantees, the cost
model, and the boundaries — for a reader who wants the whole language rather
than a tour. Every claim here is a property of the language or its
implementation and is testable without assuming anything about model quality.
The longer monograph develops large-system architecture and carries the
normative appendices; this one is meant to be read in an hour and to leave you
able to read any Rebis program.

## 1. The thesis

A program that calls a language model is usually two things at once: a plan
written in prose inside prompts, and a structure written in whatever host
language surrounds them. The plan is legible and the structure is not, so the
parts that decide what a system costs and what it may reach are the parts nobody
can see. Rebis inverts that. The structure is the program, in a notation small
enough to draw on a whiteboard, and the prose stays inside quoted prompts. Four
marks carry it: a prompt, which is one model call; a boundary, which is one
level of abstraction; an arrow, which moves an answer; and a square, which
mediates between independent results.

[[FIGURE:14_four_marks.svg|The whole notation is four marks. Every other form in the language is one of them wearing a sigil, which is why a program can be drawn as fast as it can be typed.]]

Everything else in the language is one of those four wearing a sigil. `$` is a
boundary that composes text instead of firing four times. `?` is a boundary
that recalls instead of asking. `%` is a boundary that runs one of its
operands. Learning Rebis is learning four shapes and then learning which sigils
change what a shape does.

## 2. Reading a program

Three questions answer almost everything about a Rebis program, and all three
are answered by looking rather than by reasoning.
**What is one call?** A quoted string. `"Summarize the findings"` fires once.
Nothing else fires by itself: arrows, groups, bindings, numbers, and recall are
free. A program's call count starts as the number of quoted strings on the page.

**What runs in order?** An arrow. `(-> a b)` runs `a`, then runs `b` with `a`'s
answer attached. Sequence in Rebis is a dependency claim: `b` is written after
`a` because it needs what `a` produced, not because someone wrote it second.

**What runs independently?** A square. `(["judge"] a b)` runs `a` and `b`
without either seeing the other, then hands both results to the mediator. A
square is the notation for genuine independence, and a host may run its
branches in parallel precisely because the language has already said they do
not depend on one another.

```rebis
(["Which explanation better fits the evidence?"]
  (-> "Collect the failing cases" "Explain them as a configuration fault")
  (-> "Collect the failing cases" "Explain them as a data fault"))
```

Two independent investigations, one judgement, five calls: two per branch plus
the mediator. The count is read off the page rather than measured, which is the
property most of this paper is about.

## 3. The alphabet

The complete written language fits on one page, grouped by what a form does
rather than alphabetically, because the groups are the part worth memorizing.

**Values.** A quoted string is a prompt and one call. A bare word is a symbol —
a name, a parameter, or a macro. `nothing` is the refusal word: absence, not
the string `"nothing"`. `<>` is the program's own source as a value.

**Flow.** `->` moves an answer forward; `<-` refines backward. Both take two or
more operands and fold left to right, so a chain is one form rather than a
nest.

**Boundaries.** `( )` groups and is one level of abstraction. `[m]` heads a
mediator square. `{ }` is an imaginary space: work that runs and is traced but
leaves no evidence. `| |` is the numeric plane, where quantities are exact and
no model is consulted.

**Choice.** `(% condition when-one when-zero)` evaluates its condition and then
exactly one branch. It is the only lazy form, and it is what makes recursion
terminate.

**Memory.** `?` recalls from the record without firing. `!` marks an answer to
outlive the run. `*` supersedes a stale belief rather than contradicting it.
Together with `{ }` these are four different answers to the question of what a
system should still know tomorrow.

**Composition.** `$` interpolates its operands into one prompt and fires once —
the difference between one call that reads four things and four calls. `=`
binds one answer to a name so it is paid for once and used many times.

**Abstraction.** `~` defines a macro over syntax; `'` quotes a template; `,`
splices into it; `#` imports a module. Expansion is structural and bounded, and
no macro is a runtime function.

**Modality.** `/` routes a subtree to a model; `<->` keeps a call's reasoning
apart from its answer; `>-<` closes deliberation; `:` states how hard to think.
Each holds over its body, is overridden by an inner one, and is restored when
the body closes.

**Seams.** `&` receives a value from outside the program and may suspend until
one arrives. `&:` obtains a named source. `@` states an invariant checked after
every arrow inside it. `><` asks a model for Rebis source and then runs it.

[[FIGURE:11_alphabet.svg|The complete written alphabet, grouped by what each form does. Twenty-odd marks, four shapes, and one rule that governs all of them: a form says how, and its body says what.]]

That is the language. The standard library is written in these forms and adds
vocabulary rather than capability.

## 4. Cost you can read

A Rebis program states part of its own price. For a program without recursion,
generated source, or data-dependent branching, the number of model calls is the
number of quoted prompts that execute, plus model-backed mediators and
invariant checks. Everything structural — arrows, groups, bindings, imports,
recall, arithmetic — adds nothing.

Four things move the count, and each is visible:

- a **square** costs all of its branches plus its mediator;
- a **gate** costs its condition plus exactly one continuation;
- a **macro** may duplicate an argument, so a parameter used twice fires twice
  unless it was bound first with `=`;
- **generation** and **recursion** put the count outside the source, which is
  why both are bounded by explicit budgets rather than by good intentions.

The bind is the one worth internalizing. `(= x "expensive question" (-> x x))`
fires once; writing the prompt twice fires twice. The language does not memoize,
because a form that silently collapsed two calls into one would make the count
on the page a lie in the other direction.

[[FIGURE:12_cost_from_the_page.svg|Call count is read from the source, not measured. The forms that add calls are visible, the forms that do not are visible, and the three that move the count off the page are exactly the three the language bounds.]]

Count is not price. On a reasoning model the same call can cost very different
amounts depending on how much deliberation it was allowed, which is what the
`:` rung states. A program therefore carries two readable numbers: how many
calls it makes, and at what effort each was written.

## 5. The purity contract

The runtime authors no prompt text. Whatever a model receives is the program's
own words plus a small, fixed transport frame — a label for a value an arrow
delivered, a label for each result a square collected. Nothing else. There is no
system preamble, no injected instruction, and no host prose explaining the
program to the model.

This is not stylistic. Three properties depend on it:

- **The cost on the page is the cost on the wire.** If a runtime prepended a
  reference manual to every call, reading a program would tell you nothing
  about what it spends.
- **A prompt is reproducible.** The same source and the same inputs produce the
  same request bytes, which is what makes a checkpoint replayable and a
  regression attributable.
- **The language is host-independent.** A core that authored prose would encode
  one host's opinions in every program written against it.

Where a program does want context — its own source, prior evidence, a framing —
it says so with a form. `<>` puts the source in a prompt. `?` recalls. `+`
frames a subtree. Each is the author's decision, written where the author made
it, rather than a default someone else chose.

[[FIGURE:15_purity_contract.svg|What a model receives is the program's own words and a label for anything an arrow or a square delivered. Nothing else — which is what makes the count on the page the count on the wire.]]

## 6. The numeric plane

Everything so far is text: a prompt goes out and prose comes back. But systems
that decide things need quantities, and asking a model to compare two numbers is
both a call and a risk. `| |` opens a plane where arithmetic is exact and no
model is consulted.

```rebis
|(% ([n-better] 17823/10000 12400/10000) 1 0)|
```

Inside the bars, values are integers and rationals, operations are exact, and
nothing fires. A comparison that decides whether a candidate beat its incumbent
is free, deterministic, and identical on every run — which matters because that
comparison is usually the one a whole system turns on.

Two rules make the plane useful rather than decorative.

**Quantities cross as files or as ports, not as sentences.** A measurement
produced outside the program enters through `&:` or `&` as an exact ratio. No
model is asked to restate a number that decides something, because a
transcription is a call that can be wrong in a way nothing downstream can
detect.

**Decimals are refused.** The plane reads `-3714/10000` and rejects `-0.3714`.
The ratio form is comparable exactly and composes without accumulating
representation error; a decimal is a diagnostic that a quantity took a lossy
route to get here. The refusal is a design choice with teeth: it turns a class
of silent numeric drift into a parse error.

The two planes meet at crossings you can see, so it is always obvious where a
number stopped being exact and started being an answer.

## 7. Gates and invariants

Two forms carry every rule a Rebis program enforces on itself, and they differ
in where they apply.

A **gate** is local. `(% condition when-one when-zero)` runs its condition and
then exactly one branch. Because only one branch runs, a gate is also how
recursion terminates: a macro that calls its own name under a gate stops when
the gate says so, and no separate looping form is needed.

Getting a model to answer with one character rather than a paragraph is a
protocol rather than a hope: state the question, close deliberation with `>-<`,
ask for exactly one token. The standard library names the shape so a program
does not re-derive it at every gate.

An **invariant** is not local. `(@ check body)` states a rule that is checked
after *every* arrow transition inside `body`, including transitions added later
by a system rewriting itself.

```rebis
(@ "Answer 1 if this step stays within the stated mandate, else 0"
   (-> "Inspect" "Implement" "Validate" "Deploy"))
```

Three transitions, three checks. The difference from a gate is that nobody had
to remember to write them. A rule that must hold across a pipeline is stated
once, at the boundary it governs, and a stage inserted into that pipeline
next year is checked by it without anyone editing the rule.

This costs calls, and the cost is visible: an invariant over a chain of `n`
stages adds `n-1` checks. That is the price of a rule that cannot be forgotten,
and it is a price a reader can see before paying it.

## 8. Memory has boundaries

Most systems that call models have one memory: everything that happened, in one
pile, retrieved by similarity. Rebis has five distinctions, and they exist
because "should this be remembered" has more than one answer.

The **record** is the evidence a run accumulates, and a flashback `(? topic)`
retrieves from it deterministically without firing, so recall is free and
repeatable.

An **imaginary space** `{ }` runs and traces its contents but contributes no
evidence — for work whose value is its conclusion rather than its deliberation.
Six candidate ideas of which one survives should leave one thing in the record,
or a later recall returns five rejected variants ranked beside the finding.

A **dream** `(! A)` marks an answer to outlive the run. The language decides
what is worth keeping; the host decides what keeping means, and a host with no
durable memory runs the program unchanged.

A **supersession** `(* topic body)` corrects what the record believes rather
than appending a contradiction to it. Without it a long-lived system
accumulates both halves of every correction and recalls them together.

And **thought placement** decides whether a call's reasoning is kept beside its
answer or not produced at all — a different axis from all of the above, since it
is about the deliberation rather than the conclusion.

Memory is not truth. Recall is retrieval over stored text, and a dream
preserves what a previous run accepted, including its mistakes. The language
gives a system the vocabulary to be precise about retention; it does not make
what was retained correct.

## 9. Evaluation and execution

Rebis has two readings, and keeping them apart is what lets the language be
studied without a provider attached.

The **calculus** evaluates an expression against a record and produces a
concept: terms, supporting evidence, and a score. It fires nothing. It is a
deterministic reading of what a program claims and what the record supports,
and it is the level at which the language's algebraic properties — inversion,
composition, the behaviour of quotes and dreams — can be checked.

The **execution** runs the same expression against an oracle, firing prompts in
a defined order, collecting answers, and emitting an event for every transition.
Its result is a value plus a trace.

Both readings see the same syntax. A form that changes where thinking is kept
does not change what the calculus computes; a form that changes what is computed
changes both. That correspondence is a design rule and the test suite enforces
it.

[[FIGURE:16_two_readings.svg|The calculus and the execution read the same expression. One needs no provider and answers what a program claims; the other needs a host and answers what it did.]]

## 10. Three modalities over a subtree

A modality says something about *how* a region of the program runs without
changing *what* it computes. Rebis has three, and they are independent.

```rebis
(/ ollama:qwen3:4b
  (: max
    (<-> (-> "Investigate the regression" "Write the finding"))))
```

`/` says **who answers**: every call in the body goes to this model unless an
inner route overrides it. `<->` says **where the reasoning goes**: produce it
and keep it beside the answer rather than in the record. `>-<` is its opposite
and closes deliberation entirely. `:` says **how hard to think** — `low`,
`medium`, `high`, `max` — the rungs between the model's own default and none at
all.

All three scope identically. Each holds over its whole body, an inner one
overrides an outer one for its own subtree, and closing the subtree restores
what held before it. None of them adds a call.

They compose rather than compete, which is why they are three forms and not one
parameter. `(: max (<-> A))` buys a great deal of deliberation and keeps it;
`(>-< A)` inside that still closes, because a gate that needs one token back
must not spend three hundred deciding to say it, whatever an enclosing form
asked for. The narrower statement wins.

[[FIGURE:13_modalities.svg|Three independent axes over one subtree: which model answers, where its reasoning goes, and how much of it to buy. Each nests, each restores, and none of them fires a call.]]

This is also where spending becomes legible. Effort named in the source can be
costed from the source; effort named in a launch flag cannot, and cannot spend
differently on the one node that decides something than on the twenty that
surround it.

## 11. Abstraction without a new evaluator

`~` defines a macro over syntax, not a function over values.

```rebis
(~ verified (work check)
  '(-> ,work (>-< ,check)))

(verified "Draft the migration" "Answer 1 if it is reversible, else 0")
```

The quote makes the body a template; each unquote splices in a caller's syntax;
expansion happens before execution and produces ordinary forms. There is no
closure, no dynamic dispatch, and no second evaluation model to reason about —
a macro is a way of writing a shape once, and the shape it writes is inspectable
in the expanded program.

Two properties keep this safe. Expansion is **bounded**: a macro that expands
without limit produces a diagnostic rather than a hang. And it is **hygienic**:
names a macro introduces cannot capture a caller's names, so a template can bind
freely without knowing what its callers called things.

Modules (`#`) are definition-only. Importing one adds macros to scope and runs
nothing, which is what makes a standard library affordable: a program pays for
the forms it uses, not for the library it imported.

## 12. Syntax inversion

`(^ E)` is the orientation dual of a Rebis expression, computed without calling
a model. It recursively exchanges `->` and `<-`, preserves the order operands
were written in, and leaves atoms, prompts, and the contents of `$` untouched.

```rebis
(^ (-> "Collect the evidence" "State the conclusion"))
```

becomes a backflow over the same two prompts. What was a pipeline forward
becomes a refinement backward: instead of evidence flowing into a conclusion,
the conclusion is refined by the evidence.

The form is pure, involutive, and free: inverting twice returns the original
expression and neither inversion fires anything. That makes it a check on a
program's shape as much as a way to write one — a graph that reads coherently in
both orientations is making a different claim from one that only reads forward,
and the language lets you look at both for nothing.

Modalities are fixed points of inversion. A route, a thought wrapper, and an
effort rung have no direction to exchange, so inversion rewrites their bodies
and leaves the wrapper as it stands.

## 13. Ports and correspondence

`&` is the seam through which a value arrives from outside the program.

```rebis
(= approval (&)
  (% (>-< ($ "Answer 1 if this approves the change, else 0: " approval))
     "Apply the approved change and report what was done."
     nothing))
```

The port suspends the run until a value arrives. Suspension is not failure: a
program awaiting a person, another process, or another agent is in a legitimate
state that a host can display, checkpoint, and resume. That distinction is worth
having, because a system that treats waiting as an error either times out on
work that was fine or hides work that is genuinely stuck.

Two rules govern what a port means.

**A port carries a value, not an authority.** Receiving the word `deploy` grants
nothing. The host owns tool and environment permission, and it grants that to a
program rather than accepting it as a message. This is what lets the same source
run in a read-only research environment and a controlled production one without
changing a line.

**A received value is untrusted text.** It reaches a model like any other text,
so it is validated before it is used — which the listing above does, with a
terse gate, before the branch that acts on it.

Correspondence between running programs is this seam used twice: one program's
result becomes another's port value, and the evidence behind it stays where it
was produced.

## 14. Programs that write programs

Two forms make a Rebis system able to work on itself.

`<>` is the program's own source as a value. Interpolating it puts the current
program into a prompt, which is how a system reads itself without a special
path that could point at the wrong file.

`><` asks a model for Rebis source and then executes what comes back. The answer
is parsed first: source that does not parse produces a diagnostic naming the
syntax error rather than a silent skip, because a generator that wrote nonsense
and one that legitimately declined are different runs and nothing downstream
could otherwise tell them apart.

Generation is the one place where the cost of a subtree is not in the source
that produced it, so it is bounded by an expansion budget, and a generated
program is data until something accepts it. Practical systems parse it,
inspect its routes and effects, run it in isolation, and gate adoption on a
deterministic check — the language supplies the mechanism and the visibility;
the architecture supplies the gate.

[[FIGURE:07_subsystem_mandala.svg|Generated subsystems stay inside an authority ring. Each carries a contract, a generation depth, a trace, and lineage back to a parent that was itself accepted.]]

## 15. What the host owns

The core is dependency-free. It reads no files, opens no sockets, and launches
no processes. Everything environmental arrives through three seams: an oracle
that answers prompts, a resolver that supplies modules, and an inlet that
supplies input values.

A host therefore owns model availability and routing policy, tool and filesystem
authority, parallel execution of independent branches, durable records and
prompt checkpoints, process survival, and every user interface. Kaos supplies
all of these; another host may supply fewer and still run the same programs.

The division has a practical consequence worth stating plainly: **a value is not
an authority**. A program that receives the word `deploy` through a port holds no
permission it did not already have. Permission is a capability the host grants
to a program, never a message a program can send itself.

[[FIGURE:05_agent_architecture.svg|Language semantics inside the runtime boundary; persistence, authority, tools, models, and recovery behind explicit host interfaces.]]

## 16. The program is a drawing

A Rebis program has a second faithful rendering. The same syntax that executes
can be drawn, and the drawing is not an illustration — it is the program, in a
projection that keeps every form, every operand order, and every boundary.

The notation was designed for it. Nesting is a boundary you can see, an arrow is
a line, a mediator is a box, and a sigil is a mark on the shape it modifies.
Nothing in the language is a keyword whose meaning has no shape, which is why
the drawing round-trips: read a program, draw it, rearrange it by hand, and
write it back to source that parses to the same expression.

That has uses beyond looking. A route is a region whose extent you can see, so
which part of a system runs on which model is an area on a page rather than a
line in a configuration file — and the same holds for an effort rung and a
thought wrapper.

[[FIGURE:06_mandala_editor.svg|Source and drawing are two projections of one graph. Editing either produces the other, and neither is a summary of the program — both are the program.]]

A notation that can be drawn is also a notation that can be discussed. The
figures in this paper are not diagrams of an idea; several of them are shapes
the language actually produces, which is the point of designing a syntax around
four marks in the first place.

## 17. A worked system

```rebis
(@ "Answer 1 if this transition preserves the stated objective, else 0"
   (= evidence
      "Reproduce the failure and return the concrete evidence."
      (% (>-< (-> evidence "Answer 1 if this shows a healthy system, else 0"))
         evidence
         (-> evidence
             "Classify the fault and state which component is responsible."
             "Propose the smallest repair that preserves the last accepted state."
             (! "Apply the repair in isolation, run the regression checks, and
                 return the validated result or nothing.")))))
```

Six forms and one readable account of what it does. The invariant checks every
arrow transition inside it. The bind pays for reproduction once. The gate's
condition is terse by construction, so a one-token verdict is not preceded by a
page of deliberation. The healthy path costs two calls; the repair path costs
five plus the invariant checks. The dream marks the validated repair — and only
the validated repair — as something the next run should still know. A failed
validation returns the refusal word, so a parent cannot mistake it for a result.

Everything deciding what this costs and how far it may reach is visible in six
lines. That is the claim the language makes.

## 18. Claims and limits

What is testable without assuming anything about model quality: quoted prompts
are the only primitive effects; arrows deliver values in a defined order;
squares evaluate branches before their mediator; gates evaluate one
continuation; expansion is structural and bounded; the numeric plane is exact
and fires nothing; recall, dreams, imaginary spaces and supersession have
distinct retention boundaries; routes, thought and effort are lexical;
generated source parses before it runs; budgets produce diagnostics rather than
silent success.

What is not claimed. Structure does not make a model correct. A panel of three
is not more accurate because it is a panel. A verifier is a fallible
computation unless it is a deterministic host predicate, and the language makes
the verifier visible without proving it right. Prompt injection remains
possible wherever untrusted text reaches a model; structure does not teach a
model to distinguish data from instruction. And a system that scores itself
will find the cheapest route to a better score, which is usually rewriting the
scorer — so a meter belongs outside the set of things a system may rewrite.

## 19. Where this goes

Everything above is one program. Systems eventually outgrow that, and the
bounds are not syntactic: a record bounds how many subjects can share one
retrieval space, a checkpoint bounds the failure domain, and self-reference
bounds the source, because a program too large to sit beside a generation
prompt can no longer rewrite itself.

[[FIGURE:10_federation.svg|Past one program: values cross a port and records do not, a candidate is validated by the kernel that will run it, and the meter sits outside the set a system may rewrite.]]

The monograph — *Rebis: Semantics, Expansion, and Large Agent Systems* —
develops that scale and carries the normative specification, the host contract,
and the standard-library reference as appendices. This paper is the language
itself, which is the part worth knowing first.
