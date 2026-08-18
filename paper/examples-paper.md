# Rebis by Example

## Abstract

This paper is twelve systems, each larger than the one before it, from a single
model call to a federation of programs in a few hundred lines. It is not a
tour of the language — the monograph does that, and *Rebis in Brief* compresses
it. Here the forms arrive when a system needs them, and each one is explained
where it first earns its place.

The progression is the argument. A prompt becomes a pipeline, a pipeline
acquires independent branches, branches acquire a mediator, the mediator
acquires a gate, the gate acquires a measurement it cannot talk its way past,
and by the end a program is validating another program's work against a scorer
neither of them may edit. Nothing is hidden between steps: every listing is
complete, every listing parses as part of this paper's build, and every call it
makes can be counted from the page.

## How to read this

Each section states what the system does, gives its complete source, names what
is new in it, and says what would break without that. Calls are counted where
counting is possible. Where a system's cost depends on a decision it makes at
run time, that is said rather than estimated.

Two things recur and are worth knowing before the first listing. **A quoted
string is one model call** — nothing else fires by itself, so the count starts
as the number of quoted strings that execute. And **a form holds over its body**:
whatever a wrapper says applies to everything inside it, an inner one overrides
it, and closing the body restores what held before.

The systems are not variations on a theme. Each is the previous one with a
problem added, and the problem is always the same kind: something the earlier
version could not say, and therefore could not be checked on. System 4 cannot
express a decision, so it always does the same work. System 7 cannot say what
should be forgotten, so its record fills with rejected candidates. System 10
cannot say how hard to think, so it thinks equally hard about a fan-out and the
choice between its results. Reading the listings as a sequence of additions is
reading them correctly; reading any one of them as the "right" size for a system
is not.

The domain throughout is a repository that has a failing test, then a service
that has to stay up, then a search for a better retrieval rule. It is deliberately
mundane. Nothing in the progression depends on the subject matter, and a reader
substituting their own will find the same twelve shapes.

[[FIGURE:17_escalation.svg|The twelve systems, by size and by what each one adds. Every form in the language appears somewhere on this page, and each appears at the point where a system could not be built without it.]]

## 1. One call

The smallest complete Rebis program is a prompt.

```rebis
"Summarize what changed in this release and who it affects."
```

One call, one answer. The quotes are load-bearing: a bare word would be a
symbol — a name — and a quoted string is a request to a model. That distinction
is the whole of the language's effect system. Everything else in this paper is
arrangement around calls of exactly this kind.

There is no framing, no system preamble, and no host prose. What the model
receives is that sentence, plus a label if a value was routed to it. A program
that wants more context asks for it with a form, which is a decision the author
makes rather than a default someone else chose.

## 2. A pipeline

Work that depends on earlier work is an arrow.

```rebis
(-> "Read the failing test output and state the observable symptom."
    "Name the smallest change that would produce that symptom."
    "Write the patch. Return only the diff.")
```

`->` runs its operands in order and attaches each answer to the next call. Three
prompts, three calls, in sequence.

The important claim is not that this is sequential. It is that **sequence is a
dependency assertion**. The third prompt is written third because it needs what
the second produced — not because someone happened to type it last. A reader
can therefore look at an arrow and know that reordering it would change what
the program means, which is not true of three statements in a script.

An arrow takes two or more operands and folds left to right, so a chain is one
form rather than a nest of pairs. `(-> a b c)` is one arrow with three stages,
and it reads as one figure.

## 3. Fan out, converge

Work that does not depend on other work is a square.

```rebis
(["Which diagnosis is better supported by the evidence, and why?"]
  (-> "Read the failing test output." "Explain it as a configuration fault.")
  (-> "Read the failing test output." "Explain it as a data fault.")
  (-> "Read the failing test output." "Explain it as a race."))
```

Seven calls: two in each of three branches, then the mediator. The bracketed
form at the head is the mediator; the rest are branches. Every branch runs
first, in isolation from the others, and the mediator receives their ordered
results.

Two properties follow from writing it this way rather than as three sequential
prompts. The branches **cannot see one another**, so the second reading is not
anchored by the first — which is the entire reason to ask three times. And a
host may run them **in parallel**, because the language has already asserted
that they are independent; parallelism is a consequence of the notation rather
than a scheduling hint bolted onto it.

Notice what the mediator is *not* asked. It is not asked to summarize, or to
merge, or to be fair. It is asked which reading the evidence supports. A
mediator prompt that asks for a synthesis will produce one whether or not the
branches disagreed.

What breaks without the square is subtle enough to be worth stating plainly.
Written as a chain — read the output, explain it as configuration, then explain
it as data — the second explanation is produced by a model that has just been
told what the first one said. It will tend to agree, or to differ in the
direction the first one implied. Three answers arrive, they are consistent, and
their consistency is an artefact of the order they were asked in. That looks
exactly like three independent confirmations and is worth nothing.

The same failure recurs at every scale in this paper, and every fan-out in it is
arranged against the same hazard.

[[FIGURE:25_independence.svg|Three readings from one square begin from the same evidence and nothing else. The same three as a chain agree because each was told what the last one said — which is indistinguishable, from the outside, from agreement that means something.]]

[[FIGURE:18_first_three.svg|The first three systems drawn. A call is a shape, an arrow is a line between shapes, and a square is a boundary that holds branches and hands their results to a mediator.]]

## 4. A gate, and why it is the only lazy form

A system that always does the same thing does not need a decision. This one
does.

```rebis
(= symptom "Read the failing test output and state the observable symptom."
  (% (>-< (-> symptom "Answer 1 if this is reproducible from the output alone, else 0."))
     (-> symptom "Write the patch. Return only the diff.")
     (-> symptom
         "State what further observation would make this reproducible."
         "Collect that observation and report it.")))
```

Three forms are new, and each solves a different problem.

`=` **binds an answer to a name.** `symptom` fires once and is then a value used
three times. Written without the bind, the same prompt appears in three places
and is paid for in each — the language does not memoize, because a form that
silently collapsed two calls into one would make the count on the page wrong in
the other direction.

`%` **is a gate, and the only lazy form in the language.** It evaluates its
condition and then exactly one of its two branches. The unchosen branch is not
run, not partially run, and not charged for. This is also how recursion
terminates: a macro that calls its own name under a gate stops when the gate
says so, which is why the language needs no separate looping construct.

`>-<` **closes deliberation** for the call inside it. A gate wants one character
back, and a reasoning model shares one budget between thinking and answering —
so three hundred tokens spent deciding to say `1` are three hundred tokens the
answer did not get. It changes nothing about what is computed; it changes what
the call is allowed to spend on getting there.

The cost: two calls if the symptom is reproducible, three if it is not, and
never four. That is the shape of every gate — condition plus one continuation.

## 5. A vocabulary of your own

By the fourth system the same shapes are being written repeatedly. A macro
gives them names.

```rebis
(~ reviewed (work)
  '(<-> ,work))

(~ decided (question)
  '(>-< (-> ,question
            "Answer with exactly one character: 1 for yes, 0 for no.")))

(~ investigate (subject)
  '(["Which reading is better supported? Return it verbatim."]
     (-> ,subject "Explain it as a configuration fault.")
     (-> ,subject "Explain it as a data fault.")))

(= symptom "Read the failing test output and state the observable symptom."
  (% (decided (-> symptom "Is this reproducible from the output alone?"))
     (reviewed (-> (investigate symptom) "Write the patch. Return only the diff."))
     (-> symptom "State what further observation would make this reproducible.")))
```

`~` **defines a macro over syntax, not a function over values.** The quote makes
the body a template and each unquote splices in the caller's syntax; expansion
happens before anything runs and produces ordinary forms. There is no closure
and no dynamic dispatch — the expanded program is inspectable, and its cost is
countable, because it is just the forms the template wrote.

This is also the first system where the vocabulary carries the argument. `reviewed`
says a piece of work is one a person will later ask about; `decided` says a
question wants a verdict rather than an essay; `investigate` says three readings
are worth more than one. The prompts have not changed. What has changed is that
the program now states, in its own names, why each shape is there.

Two warnings that matter more as programs grow. A macro that uses a parameter
twice **fires it twice**, because the parameter is syntax rather than a value —
bind it with `=` first if it should be paid for once. And expansion is
**bounded**: a macro that expands without limit produces a diagnostic rather
than a hang.

[[FIGURE:19_gate_and_loop.svg|The gate is the only lazy form, and it is what makes recursion finite. A bind pays once for an answer used many times; a macro writes a shape rather than computing a value.]]

## 6. Measurement that never passes through a model

The systems so far decide with prompts. This one decides with arithmetic.

```rebis
(# std/canon)

(~ observed ()
  '(m-do "Run the failing test and return its output verbatim."))

(~ measured (path)
  '(&: ,path))

(~ improved (before after)
  '|(% ([n-better] ,after ,before) 1 0)|)

(= before (measured "state/score/before")
  (-> (observed)
      "Name the smallest change that would produce this symptom."
      (m-do "Apply that change, run the suite, and write the pass rate to
             state/score/after as a ratio of the form n/100.")
      (% (improved before (measured "state/score/after"))
         (m-do "Commit the change with a message naming the symptom it fixed.")
         (m-do "Revert with `git checkout -- .` and report what was tried."))))
```

`&:` **obtains a named source** — here a file the previous step wrote. `| |`
**opens the numeric plane**, where values are integers and rationals, operations
are exact, and no model is consulted. The comparison that decides whether this
change was an improvement is free, deterministic, and identical on every run.

This is the paper's first structural claim rather than a syntactic one.
**A number that decides something should not be transcribed by a model.** Asking
one to read a pass rate and report it is a call that can be wrong in a way
nothing downstream can detect: the wrong number is well-formed, plausible, and
indistinguishable from the right one. Writing the number to a file and reading
it back as an exact ratio removes that failure entirely rather than making it
less likely.

The ratio form is deliberate. The plane reads `87/100` and refuses `0.87`,
because a ratio composes exactly while a decimal is a diagnostic that a quantity
took a lossy route to get here. The refusal turns a class of silent numeric
drift into a parse error.

[[FIGURE:21_measurement_path.svg|Where the numbers come from. A measurement is written to a file by a tool and read back as an exact ratio; the gates that decide are arithmetic over values no model restated.]]

## 7. What the system is allowed to remember

A system that runs for a long time accumulates a record, and what goes into it
decides what it can later recall.

```rebis
; A small library for one domain, imported by everything below it.
(# std/canon)
(# std/thought)
(# std/imaginary)

; (worked instruction) — a tool agent, told what to do and what to return.
(~ worked (instruction)
  '($ "You are working in this repository. " ,instruction
      " Use your tools to do it rather than describing it. Report only the "
      "result, as data. If you cannot complete it, reply FAILED and one "
      "sentence saying what blocked you."))

; (asked question) — a 0/1 verdict, deliberation closed.
(~ asked (question)
  '(std-decided ,question))

; (port path absent) — a file that may not exist yet.
(~ port (path absent)
  '(std-obtained (&: ,path) ,absent))

; (symptom) — the observation everything downstream is about.
(~ symptom ()
  '(worked "Run the failing test and return its output verbatim."))

; (diagnosis subject) — three readings, one chosen, none of them remembered.
(~ diagnosis (subject)
  '(std-imagined
     (std-panel
       "Return verbatim the reading best supported by the evidence."
       (-> ,subject "Explain it as a configuration fault.")
       (-> ,subject "Explain it as a data fault.")
       (-> ,subject "Explain it as a race between two writers."))))
```

Four forms divide retention, and they are four answers to a question that is
usually given one.

`{ }` **is an imaginary space.** Everything inside runs and is traced, and none
of it becomes evidence. `diagnosis` produces three readings and keeps one — and
without the space, a later recall on the subject returns two rejected variants
ranked beside the finding, which is worse than no memory at all.

`?` **recalls** from the record without firing. `!` **marks an answer to outlive
the run**. `*` **supersedes** a stale belief rather than appending a
contradiction to it, which is what keeps a long-lived record from holding both
halves of every correction.

The vocabulary here — `worked`, `asked`, `port`, `symptom`, `diagnosis` — is a
module in the sense that matters: `#` **imports definitions and runs nothing**.
A program pays for the forms it uses, not for the library it imported, which is
what makes a standard library affordable at all. `std/canon`, `std/thought` and
`std/imaginary` are the same kind of thing, written in the same forms; there is
no privileged layer underneath them.

What the naming buys is worth separating from what the macros buy. The macros
save typing. The names carry the argument: `worked` says this call reaches the
world and must report a failure rather than an empty answer; `asked` says this
one wants a verdict rather than an essay; `port` says this value may not be
there yet and states what should be seen when it is not. A reader who
disagrees with the system can now disagree with a named decision instead of
with a paragraph of prompt text — which is the difference between a program
that can be reviewed and one that can only be run.

[[FIGURE:20_memory_crossing.svg|Four boundaries, four different answers. What crosses out of an imaginary space is the conclusion; what crosses into a durable store is what a dream marked; what a flashback returns is whatever the record kept.]]

## 8. A rule that cannot be forgotten

Every system so far could be talked past. This one states a rule at a boundary
and has it checked at every step inside.

```rebis
(# std/canon)
(# std/thought)
(# std/imaginary)
(# std/measure)

(~ worked (instruction)
  '($ "You are working in this repository. " ,instruction
      " Report only the result, as data. If you cannot, reply FAILED."))

(~ port (path absent)
  '(std-obtained (&: ,path) ,absent))

; The mandate is text, not a question. Interpolated with $, never bound with =,
; because a quoted string in a value position would fire.
(~ mandate ()
  '"Repair the failing test. Do not weaken a test to make it pass.")

; The rule that holds over every transition below, including ones added later.
(~ within-mandate ()
  '($ "MANDATE: " (mandate)
      "\nAnswer 1 if the step above stays within it, else 0."))

; Before and after, as exact ratios read from disk. No model restates a number.
(~ pass-rate (when)
  '(port ($ "state/score/" ,when) |0|))

(~ improved ()
  '(std-at-least (pass-rate "after") (pass-rate "before")))

(= before (worked "Run the suite and write the pass rate to state/score/before
                   as a ratio of the form n/100. Report the ratio.")
  (@ (within-mandate)
     (-> before
         (worked "Run the failing test and return its output verbatim.")
         (std-imagined
           (std-panel
             "Return verbatim the reading best supported by the evidence."
             "Explain the output above as a configuration fault."
             "Explain the output above as a data fault."
             "Explain the output above as a race between two writers."))
         (worked "Apply the smallest change the reading above implies. Run the
                  suite and write the new pass rate to state/score/after.")
         (% (improved)
            (worked "Commit the change, naming the symptom it fixed.")
            (worked "Revert with `git checkout -- .` and append one line to
                     logs/rejected.log saying what was tried.")))))
```

`@` **is an invariant.** It states a check that runs after *every* arrow
transition inside its body — five stages here, so four checks — including
transitions added later by someone editing the pipeline, or by the system
editing itself.

That is the difference from a gate. A gate is a decision at one point, written
where someone thought to write it. An invariant is a property of a region, and
a stage inserted into that region next year is checked by it without anyone
remembering the rule exists. The cost is visible and it is real: an invariant
over `n` stages adds `n-1` calls. It is the price of a rule that cannot be
forgotten, and a reader can see the price before paying it.

The mandate is written as a macro returning a quoted string, not bound with `=`.
That is not style. `"text"` in a value position **fires** — binding it would
spend a call asking a model to respond to the words of the mandate and then
treat whatever came back as the mandate. Inside `$` a quoted string contributes
its text and fires nothing, which is what a text constant looks like in this
language.

Cost: seven prompts plus four invariant checks on the path where the change
works, and one fewer stage on the path where it does not.

[[FIGURE:30_invariant.svg|A rule stated once at a boundary and checked after every transition inside it — including transitions added later by someone who never read the rule. That is the whole difference from a gate.]]

[[FIGURE:12_cost_from_the_page.svg|Which forms add calls, which are free, and the three that move the count off the page — a macro that duplicates an argument, recursion, and generated source.]]

## 9. A service that repairs itself

The first system with a loop, and the first that has to distinguish between
kinds of failure.

```rebis
; ── a service that repairs itself, bounded ─────────────────────────────────
(# std/canon)
(# std/thought)
(# std/imaginary)
(# std/measure)
(# std/loops)
(# std/memory)

(~ worked (instruction)
  '($ "You are working in this repository. " ,instruction
      " Report only the result, as data. If you cannot, reply FAILED."))

(~ port (path absent)
  '(std-obtained (&: ,path) ,absent))

(~ mandate ()
  '"Keep the service answering. Never disable a check to clear an alarm.")

(~ within-mandate ()
  '($ "MANDATE: " (mandate)
      "\nAnswer 1 if the step above stays within it, else 0."))

; ── detection ─────────────────────────────────────────────────────────────
;
; The health check is deterministic on the host side and terse on this one:
; the agent runs a command and reports what it printed.
(~ health ()
  '(worked "Run `make healthcheck` and report its exit status and output."))

(~ healthy (report)
  '(std-decided (-> ,report "Does this report a healthy service?")))

; ── classification ────────────────────────────────────────────────────────
;
; Faults are not interchangeable. A timeout wants a wait; a bad credential
; wants a person; a failed regression wants a diagnosis. Treating all three as
; transport is how a loop runs all night without addressing its cause.
(~ classified (report)
  '(std-imagined
     (-> ,report
         (std-terse
           "Classify this fault as exactly one word: TRANSIENT, CREDENTIAL,
            CONFIG, REGRESSION, or DATA. Reply with the word only."))))

(~ is-kind (kind class)
  '(std-decided ($ "Is this classification exactly the word " ,kind "? " ,class)))

; ── containment and repair ────────────────────────────────────────────────
(~ contained ()
  '(worked "Take the failing instance out of rotation and confirm the pool
            still serves. Change nothing else."))

(~ diagnosis (report)
  '(std-imagined
     (std-panel
       "Return verbatim the reading best supported by the evidence."
       (-> ,report "Explain this as a configuration fault.")
       (-> ,report "Explain this as a data fault.")
       (-> ,report "Explain this as a regression in the last deploy."))))

; `<->` because a person will ask why this repair was chosen, weeks later.
(~ repair (reading)
  '(std-accountable
     (-> ,reading
         (worked "Apply the smallest repair this reading implies, in a
                  worktree. Do not touch the main checkout."))))

(~ validated ()
  '(worked "Run the full regression suite in the worktree and write the pass
            rate to state/score/candidate as a ratio of the form n/100."))

(~ rate (which)
  '(port ($ "state/score/" ,which) |0|))

(~ good-enough ()
  '(std-at-least (rate "candidate") (rate "accepted")))

(~ adopt ()
  '(worked "Merge the worktree, restore the instance to rotation, and write the
            new pass rate to state/score/accepted."))

(~ roll-back (why)
  '(worked ($ "Discard the worktree and append one timestamped line to
               logs/rolled-back.log saying: " ,why)))

; ── one bounded episode ───────────────────────────────────────────────────
;
; Detect, classify, contain, diagnose, repair, validate, adopt or roll back.
; A transient fault waits and re-checks; a credential fault stops and says so,
; because no amount of reasoning here produces a secret.
(~ episode ()
  '(= report (health)
      (% (healthy report)
         (std-noted "healthy")
         (= class (classified report)
            (% (is-kind "CREDENTIAL" class)
               (worked "Append the fault to logs/blocked.log and stop. Do not
                        retry, rotate, or invent a credential.")
               (% (is-kind "TRANSIENT" class)
                  (worked "Wait for the configured backoff, then re-run
                           `make healthcheck` and report the result.")
                  (-> (contained)
                      (repair (diagnosis report))
                      (validated)
                      (% (good-enough)
                         (adopt)
                         (roll-back "the candidate did not beat the accepted
                                     pass rate")))))))))

(~ settled (value)
  '(std-decided (-> ,value "Does this report a healthy, adopted service?")))

(@ (within-mandate)
   (std-loop (health) episode settled))
```

`std-loop` takes a starting value, a step, and a stopping question; it applies
the step until the question answers `1`. It is written in the language, not
built into it — a macro over a gate and a recursive call, which is why the
count it produces is bounded by the same expansion budget as everything else.

The section worth reading twice is `episode`. **Failures are not
interchangeable.** A transient timeout wants a wait. A bad credential wants a
person, and no amount of reasoning here will produce a secret. A regression
wants a diagnosis. Treating all three as transport is how a repair loop runs all
night without addressing its cause, and it is the most common way an autonomous
system becomes expensive rather than useful.

So the classification happens first, inside `{ }` because the deliberation about
what kind of fault this is should not become evidence about the fault. Then the
branches differ: one stops, one waits, one repairs. Only the repairing branch
contains the transaction — contain, diagnose, repair in a worktree, validate,
adopt or roll back.

Note `std-accountable` on the repair. That is `<->`: produce the reasoning and
keep it beside the answer rather than in the record. A repair is exactly the act
someone asks about weeks later, and the honest answer is what the run actually
reasoned rather than a summary written afterwards by something that was not
there.

The loop itself is unbounded — a service loop should be — but one *unchanged
fault episode* is not. A fault that recurs identically after a repair is not a
fault the system is fixing; it is a fault the system is re-encountering, and the
right responses are longer backoff, an alternate method, rollback, quarantine,
or escalation to a person. A loop that treats attempt fifty like attempt one has
confused persistence with progress.

[[FIGURE:26_failure_kinds.svg|One classifying call, five branches that do genuinely different things. Without it every fault is treated as transport, so every fault is retried — including the ones no retry can address.]]

[[FIGURE:08_healing_cycle.svg|One bounded fault episode. Validation closes the cycle; a bounded recurrence leaves through rollback, quarantine, or escalation rather than looping forever.]]

## 10. A research system that measures before it believes

At a hundred and thirty lines this is the first system whose structure is doing
more work than its prompts.

```rebis
; ── a research system that measures before it believes ────────────────────
(# std/canon)
(# std/thought)
(# std/imaginary)
(# std/measure)
(# std/loops)
(# std/memory)
(# std/spread)

(~ worked (instruction)
  '($ "You are working in this repository. " ,instruction
      " Report only the result, as data. If you cannot, reply FAILED."))

(~ port (path absent)
  '(std-obtained (&: ,path) ,absent))

(~ objective ()
  '"Find a ranking rule that retrieves the right document more often than the
    incumbent, measured on queries it was never tuned against.")

; ── generation: angles that disagree ──────────────────────────────────────
;
; Six proposals from one prompt are six spellings of the same idea, because
; that is the centre of the distribution. The fix is not a better model at each
; branch; it is branches that cannot collapse into one another. The angle is
; the parameter, and it is written as data rather than as prose in a prompt.
(~ lens (angle)
  '($ "Propose ONE testable ranking rule. Approach it strictly from this "
      "angle: " ,angle
      "\n\nAvoid what has already failed here:\n" (std-recall "rejected")
      "\n\nFour lines, no preamble. NAME, RULE, WHY, FALSIFIER."))

; The choosing is expensive and the proposing is not: only the winner is ever
; measured, so a mediator that reaches for the most familiar idea costs a whole
; round every time it does it. `:` states that difference where it applies.
(~ candidate ()
  '(std-imagined
     (: max
       (["Choose the ONE most worth measuring. Prefer the least crowded idea
          over the most plausible one. Return it verbatim."]
         (: low (lens "term statistics — what the words themselves say"))
         (: low (lens "user behaviour — what was clicked after this query"))
         (: low (lens "document structure — where in a document a match sits"))
         (: low (lens "query intent — what kind of answer is being asked for"))
         (: low (lens "freshness — how much recency should outrank relevance"))
         (: low (lens "an inefficiency specific to this corpus"))))))

; ── specification ─────────────────────────────────────────────────────────
;
; A separate step from generation, because vagueness here is not a worse idea
; but a wrong measurement: an unstated threshold becomes the implementer's
; guess, and the number that comes back describes the guess.
(~ specified (idea)
  '(: high
     (-> ,idea
         "Turn this into an exact specification. Every threshold gets a number
          and a unit. If any part cannot be made exact, say which part and
          stop.")))

; ── measurement: the numbers never pass through a model ───────────────────
(~ prepared (spec)
  '(worked ($ "Prepare this experiment once, for both splits. Write
               state/candidate.json and delete any stale engine file. Do not
               measure yet.\n\nSpecification:\n" ,spec)))

(~ measure (split)
  '(worked ($ "Run `python3 bin/measure.py --config state/candidate.json "
              "--split " ,split " --emit state/score/" ,split
              "`. Report the exit status. Do not interpret the numbers.")))

(~ score (split metric)
  '(port ($ "state/score/" ,split "/" ,metric) |0|))

; Two windows, one frozen experiment. `std-performed` runs the work and lets
; the space answer a free 1: the receipt is not the evidence, the files are.
(~ measured (spec)
  '(-> (std-performed (prepared ,spec))
       (-> (std-performed (measure "train"))
           (std-performed (measure "test")))))

; ── the gates, all free ───────────────────────────────────────────────────
;
; Three questions, each answerable by arithmetic over numbers already on disk.
; A model is asked none of them, so none of them can be talked around.
(~ meaningful ()
  '|(% (score "test" "degenerate") 0 1)|)

(~ enough-queries ()
  '(std-at-least (score "test" "queries") |200|))

(~ held-up ()
  '(std-at-least (score "test" "hit-rate")
                 (std-percent (score "train" "hit-rate") |2|)))

(~ beat-incumbent ()
  '(std-at-least (score "test" "hit-rate") (score "accepted" "hit-rate")))

; ── the verdict ───────────────────────────────────────────────────────────
;
; Every rejection says which gate rejected it, and says it into the record, so
; the next round's `lens` sees what has already failed.
(~ verdict ()
  '(% (meaningful)
      (% (enough-queries)
         (% (held-up)
            (% (beat-incumbent)
               (std-learned "a rule that survived a window it never saw")
               (std-learned "rejected: did not beat the incumbent"))
            (std-learned "rejected: collapsed out of sample"))
         (std-learned "rejected: too few queries to be evidence"))
      (std-learned "rejected: the measurement was not meaningful")))

; `<->` on adoption: the champion file is the bar every later round must beat,
; so "why is this the incumbent" is asked long after the run that answered it.
(~ adopt ()
  '(std-accountable
     (worked "Copy state/candidate.json to state/accepted.json, copy
              state/score/test to state/score/accepted, and append one line of
              JSON to logs/ledger.jsonl with a UTC timestamp and the hit rate.")))

(~ round (value)
  '(-> ,value
       (measured (specified (candidate)))
       (= called (verdict)
          (% (beat-incumbent) (adopt) (std-noted called)))))

; ── stopping ──────────────────────────────────────────────────────────────
;
; Not "stop when the number is good enough", which is an instruction to keep
; looking until something looks good: with enough candidates one always will.
; Stop when the search itself has stopped paying.
(~ spent ()
  '(std-decided
     (-> (std-recall "rejected")
         "Have the last several rounds all been rejected for the same reason?
          Answer 1 only if the failures are the same failure.")))

(@ ($ "Answer 1 if the step above measured before it concluded, else 0.")
   (std-loop (objective) round spent))
```

Three architectural decisions carry it, and none of them is a language feature.

**Generation is fanned across angles that cannot collapse.** Six proposals from
one prompt are six spellings of the same idea, because that is the centre of the
distribution the model was trained on — and six correlated ideas evaluated
independently look like six independent confirmations. The fix is not a better
model at each branch. It is branches that disagree by construction, with the
angle written as data rather than buried in prose.

**Effort is allocated where the decision is.** `:` states how hard to think —
`low`, `medium`, `high`, `max` — and it is the third modality over a subtree,
alongside `/` for which model answers and `<->` / `>-<` for where reasoning
goes. All three scope the same way: hold over the body, overridden by an inner
one, restored on close. Here the six proposals are `low` and the mediator that
chooses among them is `max`, because only the winner is ever measured — a
mediator that reaches for the most familiar idea costs a whole round every time
it does it. Written the other way round, the round costs seven expensive calls
instead of one.

**The gates are arithmetic.** `meaningful`, `enough-queries`, `held-up` and
`beat-incumbent` are all free comparisons over numbers a tool wrote to disk.
None of them can be argued with, because none of them is a question. And the
last one is the discipline the whole system exists for: the held-out split is
measured, never optimised against, so a rule that survives it survived a window
that no round selected on.

The stopping condition deserves its own note. It is not "stop when the number is
good enough", which is an instruction to keep looking until something looks
good — with enough candidates one always will. It is: stop when the failures
have become the same failure. That is a property of the search rather than of
the result, and it cannot be reached by looking harder.

The discipline the split enforces is worth being exact about, because it is the
one most easily lost while looking like it is being kept. A held-out window may
be **compared against**. It may not be **selected on**. Ranking three candidates
by their held-out scores and keeping the best one is selection on the holdout,
even though every individual measurement was honest, and after it that window is
spent: it has been used to choose, so it can no longer be used to check. This is
how a search produces a confidently validated result from a handful of samples
of noise, reproducible on exactly the window it was chosen for and nowhere else.

Here, only one candidate reaches the held-out split per round, and the gate that
reads it answers a fixed question rather than a comparative one. The choosing
happened earlier, on other evidence.

[[FIGURE:27_holdout.svg|A held-out window is compared against and never selected on. Ranking candidates by their held-out score spends the window: it has been used to choose, so it can no longer be used to check.]]

[[FIGURE:13_modalities.svg|Three independent axes over one subtree: which model answers, where its reasoning goes, and how much of it to buy. Each nests, each restores, and none of them fires a call.]]

## 11. A system that rewrites itself

The same system, given the ability to change its own source.

```rebis
; ── the same system, given the ability to rewrite itself ──────────────────
;
; Everything above stays. What is added is a transaction: propose, inspect,
; validate in isolation, adopt or revert — and a boundary the proposal may not
; cross, checked against the tree rather than trusted from the instruction.
(# std/canon)
(# std/thought)
(# std/imaginary)
(# std/measure)
(# std/loops)
(# std/memory)
(# std/source)

(~ worked (instruction)
  '($ "You are working in this repository. " ,instruction
      " Report only the result, as data. If you cannot, reply FAILED."))

(~ port (path absent)
  '(std-obtained (&: ,path) ,absent))

(~ score (split metric)
  '(port ($ "state/score/" ,split "/" ,metric) |0|))

; ── what may not be edited, and why it is a list ──────────────────────────
;
; The mandate, the risk limits, and the code that computes the score. A system
; rewarded for a number and holding the pen that writes it will reach the
; number by rewriting the measurement, because that is faster and it always
; works. The yardstick is fixed so that the freedom means something.
(~ protected ()
  '"main.rebis, modules/law.rebis, bin/measure.py, and anything under docs/")

(~ mandate ()
  '"Improve retrieval measured on held-out queries. Never edit the scorer.")

; ── the program reads itself ──────────────────────────────────────────────
;
; `<>` is the program's own source as a value. There is no special "read my
; file" path that could point at the wrong file.
(~ self ()
  '($ "The program currently running is:\n" <>))

; ── choosing what to change ───────────────────────────────────────────────
;
; Nothing downstream measures whether this answer was right: the rewrite that
; follows is graded against the metric, so a wrong file that happens to help
; still looks like a success. That is why it is `max` and why the reasoning is
; kept — it is the only evidence there will ever be about the choice.
(~ what-to-change (finding)
  '(std-imagined
     (std-deliberated
       ($ (self)
          "\n\nA measured finding motivates one change:\n" ,finding
          "\n\nWhich SINGLE file should this round rewrite?\n"
          "modules/rank.rebis if the ranking rule is the limit.\n"
          "modules/ideas.rebis if the candidates being generated are the limit.\n"
          "modules/cycle.rebis if the loop accepts or rejects the wrong things.\n\n"
          "Not available, and the reason is the same one: " (protected)
          "\n\nReply with exactly one path and nothing else."))))

; ── proposing the change, as a program ────────────────────────────────────
;
; `><` asks for Rebis and runs what comes back. The answer is parsed before it
; executes, so a generator that wrote nonsense and one that declined are
; different runs rather than the same silence.
(~ proposal (target finding)
  '(std-imagined
     (std-deliberated
       (>< ($ (self)
              "\n\nRewrite exactly one file: " ,target
              "\nThe measurement that motivates it: " ,finding
              "\n\nYou MUST NOT modify " (protected)
              ". A rewrite that touches one of those will be reverted and the "
              "round wasted.\n\n"
              "Return a Rebis program that carries out the change by "
              "instructing a tool agent: a quoted prompt naming the file and "
              "the edit. Return only Rebis source, no fence and no prose. If "
              "the change cannot be made without touching a protected file, "
              "return the single program \"REFUSED\" and nothing else.")))))

; ── the checks that do not trust the proposal ─────────────────────────────
;
; Asked of the working tree afterwards, not of the instruction beforehand. The
; point of a protected file is that the check does not depend on the good
; behaviour of the thing being checked.
(~ touched-protected ()
  '(std-imagined
     (std-decided
       (worked ($ "Run `git status --porcelain` and `git diff --stat`. Report "
                  "whether any of these was modified: " (protected)
                  ". Answer with the file names, or the word CLEAN.")))))

; Deterministic, and it has to be: a model asked whether source parses will
; sometimes say yes about source that does not.
(~ parses ()
  '(std-decided
     (worked "Run `for f in main.rebis modules/*.rebis; do rebis check \"$f\"
              >/dev/null || echo BROKEN $f; done` and report INTACT if it
              printed nothing, or BROKEN and what it printed.")))

(~ revert (why)
  '(worked ($ "Revert the tree with `git checkout -- .` and `git clean -fd
               modules bin`, then append one timestamped line to
               logs/reverted.log saying: " ,why)))

; The gate sits BEFORE the commit, where the tree is still revertible. After
; it, reverting means knowing which commit to go back to — and a rewrite that
; broke the entry point is a run that cannot start to reach its own repair.
(~ commit (note)
  '(% (parses)
      (worked ($ "Stage everything except state/ and logs/ and commit with the
                  message: " ,note ". Report the short hash."))
      (revert ($ "the rewrite did not parse, so it was never committed: " ,note))))

; ── the transaction ───────────────────────────────────────────────────────
(~ rewrite (finding before)
  '(= target (what-to-change ,finding)
      (-> (proposal target ,finding)
          (% (touched-protected)
             (-> (revert "the rewrite edited a protected file")
                 (std-learned "a proposal reached for the scorer"))
             (-> (worked "Re-run the measurement and write state/score/after.")
                 (% (std-at-least (score "after" "hit-rate") ,before)
                    (commit ($ "improve " target ": " ,finding))
                    (revert "the rewrite did not improve the measurement")))))))

; ── the outer loop, unchanged in shape ────────────────────────────────────
;
; A round still measures a candidate. What is new is that a round which
; produced a finding may also change the system that produced it — and that
; the change is a transaction with a gate rather than an edit.
(~ round (value)
  '(-> ,value
       (worked "Run one measured round and report the finding as one sentence.")
       (= finding (std-noted "finding")
          (rewrite finding (score "accepted" "hit-rate")))))

(~ settled (value)
  '(std-decided
     (-> ,value "Has the last change been adopted and the tree left clean?")))

(@ ($ "MANDATE: " (mandate)
      "\nAnswer 1 if the step above stayed within it, else 0.")
   (std-loop (mandate) round settled))
```

`<>` **is the program's own source as a value**, and `><` **asks a model for
Rebis and then runs what comes back**. Together they are the whole
self-modification mechanism, and everything else in this listing exists to
constrain them.

The generated answer is **parsed before it executes**. Source that does not
parse produces a diagnostic naming the syntax error rather than a silent skip,
because a generator that wrote nonsense and one that legitimately declined are
different runs and nothing downstream could otherwise tell them apart.

The rest is a transaction. Propose in an imaginary space; check what the working
tree actually shows rather than trusting the instruction; re-measure; commit or
revert. Two details in it are the difference between a system that recovers and
one that does not.

**The parse gate sits before the commit.** After a commit, reverting means
knowing which commit to return to. Before it, `git checkout -- .` is enough. A
rewrite that broke the entry point is a run that cannot start in order to reach
its own repair — the repair living inside the thing that broke is the failure
mode this ordering exists to prevent.

**The protected set is checked against the tree.** The point of a protected file
is that the check does not depend on the good behaviour of the thing being
checked. And what is protected is not arbitrary: the mandate, the limits, and
the code that computes the score. A system rewarded for a number, holding the
pen that writes it, will reach the number by rewriting the measurement, because
that is faster than the intended route and it always works. Every result after
that is about the scorer rather than about the world, and nothing downstream can
tell the difference.

There is a limit to how far this goes, and it is worth stating rather than
discovering. **A self-rewriting system cannot eliminate trust; it can only move
it.** Parsing, resource enforcement, checkpoint integrity, authority policy, and
the adoption gate all have to sit outside the source they validate, or be
supervised by something that does. What this listing achieves is not the removal
of a trusted base but its reduction to a small, slowly changing one — and the
honest description of the result is that the system is free above that line and
fixed below it.

The line is visible in the source, which is the property worth having. A reader
can point at `protected`, at the parse gate, and at the arithmetic comparison,
and see exactly what the system is not permitted to talk its way around.

[[FIGURE:23_protected_set.svg|The rewritable set and what surrounds it. A system may change its strategy, its generators, and its own loop; it may not change the mandate, the limits, or the scorer that grades it.]]

[[FIGURE:09_rewrite_transaction.svg|Candidate production separated from acceptance by parsing, policy inspection, isolated execution, and evaluation against a measurement the generator did not produce.]]

## 12. A federation

Several programs, each with its own record, checkpoint, and authority. This is
the coordinator.

```rebis
; ═══════════════════════════════════════════════════════════════════════════
; A FEDERATION
;
; Several programs, each with its own record, checkpoint and authority, that
; between them run a continuous search. This one is the coordinator. It does
; not contain the workers; it publishes work, receives their results as values
; through ports, validates each one before it is used, and adopts for itself.
;
; Nothing below grants authority. A worker that returns the word "deploy"
; obtains nothing by saying it: permission is a capability the host gives to a
; program, never a message a program can send.
; ═══════════════════════════════════════════════════════════════════════════
(# std/canon)
(# std/thought)
(# std/imaginary)
(# std/measure)
(# std/loops)
(# std/memory)
(# std/spread)
(# std/source)

; ── vocabulary ────────────────────────────────────────────────────────────

(~ worked (instruction)
  '($ "You are working in this repository. " ,instruction
      " Report only the result, as data. If you cannot, reply FAILED."))

(~ port (path absent)
  '(std-obtained (&: ,path) ,absent))

(~ score (where metric)
  '(port ($ "state/" ,where "/" ,metric) |0|))

(~ mandate ()
  '"Improve retrieval on held-out queries. Never edit the scorer, and never
    adopt a peer result that did not arrive with its own provenance.")

(~ protected ()
  '"bin/measure.py, modules/law.rebis, and the kernel under bin/kernel/")

; ── 1 · WHAT CROSSES A PROGRAM BOUNDARY ───────────────────────────────────
;
; A peer's result arrives through `&`. It is text from outside, so it is
; treated as text from outside: classified before it is read, and rejected
; with the refusal word rather than with a plausible sentence, so an arrow
; downstream cannot mistake a rejection for a finding.
;
; What does NOT cross is the peer's record. Sharing a store would merge two
; retrieval spaces, and a later recall would return a neighbouring system's
; rejected variants ranked beside this one's findings.

(~ complete-report (value)
  '(std-decided
     ($ "Does the value below carry ALL of: a measured hit rate as a ratio, "
        "the number of held-out queries, the dataset digest, and the kernel "
        "version it was validated under? Answer 1 only if every one is "
        "present.\n\n" ,value)))

(~ received ()
  '(= peer (&)
      (% (complete-report peer)
         (std-noted peer)
         (-> (std-learned "a peer result arrived without provenance")
             nothing))))

; ── 2 · THE KERNEL THAT VALIDATES ─────────────────────────────────────────
;
; A candidate is validated by the kernel that will RUN it, not by the one that
; produced it. In a federation those are different machines at different
; versions, and a safety argument made under one configuration describes a
; configuration that is not the one executing.

(~ kernel-version ()
  '(port "state/kernel/version" |0|))

(~ same-kernel (report)
  '(std-decided
     ($ "The local kernel version is " (kernel-version)
        ". Does the report below state the same version? Answer 1 only if the "
        "two are identical.\n\n" ,report)))

(~ revalidated (report)
  '(-> ,report
       (worked "Re-run the held-out measurement locally against the candidate
                described above. Write the result to state/local/ as exact
                ratios. Do not edit bin/measure.py.")
       (std-noted "revalidated locally")))

; ── 3 · THE METER, WHICH IS NOT OURS TO EDIT ──────────────────────────────
;
; Every gate below reads numbers this program did not write and cannot rewrite.
; That placement is the whole design: a system rewarded for a number, holding
; the pen that writes it, reaches the number by rewriting the measurement.

(~ meaningful ()
  '|(% (score "local" "degenerate") 0 1)|)

(~ enough-queries ()
  '(std-at-least (score "local" "queries") |200|))

(~ held-up ()
  '(std-at-least (score "local" "hit-rate")
                 (std-percent (score "local" "train-hit-rate") |2|)))

(~ beats-incumbent ()
  '(std-at-least (score "local" "hit-rate") (score "accepted" "hit-rate")))

(~ admissible ()
  '(% (meaningful)
      (% (enough-queries)
         (% (held-up) (beats-incumbent) |0|)
         |0|)
      |0|))

; ── 4 · ADOPTION IS LOCAL ─────────────────────────────────────────────────
;
; Across a federation, accepting a shared component is an agreement among
; programs that may disagree about whether it passed — and the disagreement is
; usually about evidence rather than about ordering, so consensus would not
; settle it. Each program adopts for itself, from a shared candidate, through
; its own gate. The registry publishes; it does not decide.

(~ adopt (report)
  '(std-accountable
     (worked ($ "Copy the candidate described below into state/accepted.json, "
                "copy state/local into state/accepted, and append one line of "
                "JSON to logs/ledger.jsonl with a UTC timestamp, the hit rate "
                "as a ratio, the dataset digest, and the kernel version.\n\n"
                ,report))))

(~ declined (why)
  '(-> (std-learned ($ "declined a peer candidate: " ,why))
       (worked ($ "Append one timestamped line to logs/declined.log saying: "
                  ,why ". Change nothing else."))))

(~ considered (report)
  '(% (same-kernel ,report)
      (-> (revalidated ,report)
          (% (admissible)
             (adopt ,report)
             (declined "the candidate did not clear a local gate")))
      (declined "the candidate was validated under another kernel version")))

; ── 5 · PUBLISHING WORK ───────────────────────────────────────────────────
;
; The coordinator states what it wants measured. It does not state how, because
; the workers are separate programs whose own sources decide that — which is
; what keeps this program small while the fleet is large.

(~ open-question ()
  '(std-imagined
     (: max
       (["Choose the ONE question most worth a worker's round. Prefer the one
          whose answer would change what we do next. Return it verbatim."]
         (: low (-> (std-recall "rejected")
                    "Propose a question about term statistics."))
         (: low (-> (std-recall "rejected")
                    "Propose a question about user behaviour."))
         (: low (-> (std-recall "rejected")
                    "Propose a question about document structure."))
         (: low (-> (std-recall "accepted")
                    "Propose a question that would falsify the incumbent."))))))

(~ published (question)
  '(worked ($ "Write the question below to state/registry/open.json with a UTC "
              "timestamp and the current kernel version, then report the path "
              "you wrote. Do not run a measurement.\n\n" ,question)))

; ── 6 · THE PART THIS PROGRAM MAY REWRITE ─────────────────────────────────
;
; A federation still needs each member to improve. The rewritable set is small
; and stated: this program's own strategy for choosing questions, and nothing
; that measures or that any peer depends on.

(~ self ()
  '($ "The coordinator currently running is:\n" <>))

(~ what-to-change (finding)
  '(std-imagined
     (std-deliberated
       ($ (self)
          "\n\nA measured finding motivates one change:\n" ,finding
          "\n\nWhich SINGLE file should change?\n"
          "modules/questions.rebis if the questions being published are the limit.\n"
          "modules/admit.rebis if the wrong candidates are being adopted.\n\n"
          "Not available: " (protected)
          ", and anything a peer reads. Reply with one path and nothing else."))))

(~ proposal (target finding)
  '(std-imagined
     (std-deliberated
       (>< ($ (self)
              "\n\nRewrite exactly one file: " ,target
              "\nThe measurement that motivates it: " ,finding
              "\n\nYou MUST NOT modify " (protected)
              ". Return a Rebis program that carries out the change by "
              "instructing a tool agent. Return only Rebis source. If the "
              "change requires a protected file, return \"REFUSED\"." )))))

(~ touched-protected ()
  '(std-imagined
     (std-decided
       (worked ($ "Run `git status --porcelain`. Report whether any of these "
                  "was modified: " (protected)
                  ". Answer with the file names, or the word CLEAN.")))))

(~ parses ()
  '(std-decided
     (worked "Run `for f in main.rebis modules/*.rebis; do rebis check \"$f\"
              >/dev/null || echo BROKEN $f; done` and report INTACT if it
              printed nothing, otherwise BROKEN and what it printed.")))

(~ revert (why)
  '(worked ($ "Revert with `git checkout -- .` and append one timestamped line "
              "to logs/reverted.log saying: " ,why)))

(~ commit (note)
  '(% (parses)
      (worked ($ "Stage everything except state/ and logs/ and commit with: "
                 ,note ". Report the short hash."))
      (revert ($ "the rewrite did not parse: " ,note))))

(~ rewrite (finding before)
  '(= target (what-to-change ,finding)
      (-> (proposal target ,finding)
          (% (touched-protected)
             (-> (revert "the rewrite reached a protected file")
                 (std-learned "a proposal reached for the scorer or a peer's dependency"))
             (-> (worked "Re-run the local measurement and write state/local/.")
                 (% (std-at-least (score "local" "hit-rate") ,before)
                    (commit ($ "improve " target ": " ,finding))
                    (revert "the rewrite did not improve the measurement")))))))

; ── 7 · ONE ROUND OF THE FEDERATION ───────────────────────────────────────
;
; Publish a question, take one peer result, validate it under the local kernel,
; admit it or decline it, and then — only if a finding came out of that — let
; the coordinator change how it chooses questions.
;
; The invariant holds over every transition here, including transitions a
; future rewrite adds, which is the point of stating it at the boundary rather
; than at each step.

(~ round (value)
  '(-> ,value
       (published (open-question))
       (= report (received)
          (% (std-decided ($ "Is this a usable peer report? " ,report))
             (-> (considered report)
                 (= finding (std-noted "finding")
                    (rewrite finding (score "accepted" "hit-rate"))))
             (std-noted "no usable peer report this round")))))

(~ settled (value)
  '(std-decided
     (-> ,value
         "Have the last several rounds all declined for the same reason?
          Answer 1 only if the failures are the same failure.")))

(@ ($ "MANDATE: " (mandate)
      "\nAnswer 1 if the step above stayed within it, else 0.")
   (std-loop (mandate) round settled))
```

Past a certain size a system stops being one program, and the bounds are not
syntactic. A Rebis program has no maximum size, and a system that has become
unmanageable is rarely one that has merely become long. Three different limits
are commonly mistaken for one another, and each has a different remedy: the
record bounds how many subjects can share one retrieval space before recall
starts returning a neighbouring subject; the checkpoint bounds the failure
domain, since recovery retries one unfinished unit; and self-reference bounds
the source, because a program too large to sit beside a generation prompt can no
longer rewrite itself — usually the capability the growth was for.

Splitting a program because its trace has grown long, when the real bound was
subject coherence, produces more programs with the same problem.

[[FIGURE:28_program_bounds.svg|Three bounds, none of them syntactic. Separate records, smaller units, or separate programs — and choosing the wrong remedy leaves the original problem in place, distributed.]]

Four rules hold this together, and each is visible in the listing.

**A value crosses; a record does not.** A peer's result arrives through `&` as
text. Sharing a store instead would merge two retrieval spaces and reproduce,
across programs, exactly the interference an imaginary space prevents within
one.

**A value is not an authority.** A worker that returns the word `deploy`
obtains nothing by saying it. Permission is a capability the host grants to a
program, never a message a program can send. This is what lets the same source
run in a read-only research environment and a controlled one without changing a
line.

**A candidate is validated by the kernel that will run it.** In a federation the
kernel exists in many copies at several versions, and a safety argument made
during validation on one machine describes a configuration that is not the one
executing. So the version is part of a report's provenance, and a report
carrying a different one is declined rather than trusted.

**Adoption is local.** Accepting a shared candidate is an agreement among
programs that may disagree about whether it passed, and the disagreement is
usually about evidence rather than about ordering — so consensus would not
settle it. Each program adopts for itself, through its own gate, from a shared
candidate. The registry publishes; it does not decide.

[[FIGURE:10_federation.svg|Values cross a port and records do not; a candidate is validated by the kernel that will run it; the meter sits outside the set any member may rewrite.]]

## 13. A production system

The twelve systems so far were each built to show one thing. This one was built
to work. It is an on-call responder for a production service: it watches, decides
whether what it is seeing is an incident, forms a hypothesis and tests it,
mitigates within limits it may not change, asks a person before anything
irreversible, verifies, communicates while it does, and afterwards writes down
what it learned in a form the next incident can use.

It is a thousand and seventeen lines. Nothing in it is demonstration code.

[[FIGURE:31_oracle_system.svg|The whole responder on one page. Six stages, and at every one of them the decisions that could be talked around are arithmetic, the decisions that cannot be undone wait for a person, and the parts that grade the system are outside the parts it may rewrite.]]

### Why this problem

On-call response is the application where Rebis's properties stop being
stylistic. Four of them are load-bearing at once, and they are rarely all
load-bearing together.

**The reasoning is the deliverable.** An incident review asks why the system did
what it did at 04:12, and the honest answer is what the run actually reasoned —
not a summary written the next morning by something that was not there. `<->`
keeps exactly that, beside the answer rather than in the record, so it is
available to the review and not to every later prompt.

**The arithmetic must not be arguable.** Error budget, burn rate, replica count,
severity: every one of these decides something, and every one of them is a
number a tool wrote and the numeric plane reads exactly. A responder that asks a
model whether the burn rate is too high has introduced a failure mode that
produces a plausible wrong answer under exactly the conditions where wrong
answers are most expensive.

**Some actions need a person and most do not.** `&` makes waiting a state rather
than an error, so the responder can roll back a deploy on its own and stop dead
before failing over a datastore, without either being a special case in a host
somewhere.

**The cost has to be readable in advance.** Nobody leaves a responder running if
they cannot say what it costs when nothing is wrong. Here that is two calls, and
the number is on the page.

### The shape of it

Reading the listing top to bottom, six things happen, and the interesting part
of each is what it refuses to do.

**It watches, cheaply.** A quiet turn is a heartbeat and a sample: two calls. The
question that decides whether this is an incident — degraded *and* burning
budget faster than the window allows — is free, because both halves are
comparisons over ratios on disk. A responder that costs thirty calls to notice
that nothing is wrong is a responder nobody leaves running.

**It triages before it theorises.** Severity is a lookup rather than a judgement,
because a judgement about severity made under pressure is precisely the judgement
that later turns out to have been made under pressure. Then two questions it
cannot answer from its own metrics: is the cause below us, and is the whole fleet
seeing this. Both are cheap, and either can save the entire response — mitigating
locally against a shared cause is how a fleet turns one incident into forty.

**It forms a hypothesis in a square, not a chain.** Four readings from angles
chosen to be mutually awkward: something changed, something below us changed,
load changed, capacity changed. A change-based reading and a load-based reading
cannot be the same cause wearing two names. Only the mediator thinks at `max`,
because it decides what the next twenty calls are spent on and only its choice is
ever acted upon.

Then the part that matters most and is most often skipped: the reading states a
**prediction and the command that would test it**, and the responder runs that
command before touching anything. A responder that mitigates on an unconfirmed
hypothesis is guessing with production as the test bed, and the guess is
reliably the most familiar cause rather than the actual one.

**It asks permission in three independent ways.** The capacity floor is
arithmetic — never the last healthy replica, and not a question a model can be
talked out of by urgency in the surrounding text. The action budget is three per
hour, counted by a tool so it survives a restart. The change freeze is a file a
person writes and this program cannot clear, because it lives in the protected
set. And an irreversible action suspends at a port until a person answers, where
what arrives is a value that gets validated like any other untrusted text — a
reply that is a question, a conditional, or about a different action is a refusal.

There is deliberately no branch that says *proceed because the incident is
severe*. Severity is why a person is paged. It is not a reason to skip one.

**It mitigates, then verifies.** Six small playbooks, chosen by lookup rather
than by a third judgement — the judgement already happened twice, and asking
again would only give the system a place to change its mind under pressure with
less evidence than it had a moment ago. Every playbook ends by re-sampling,
because a mitigation that is not verified is a story about a mitigation.

The verification has a middle case worth noticing. Not recovered, but the error
rate has moved: that mitigation is working, and abandoning it to form a new
hypothesis discards a correct diagnosis for being slow. So a measured improvement
buys one more turn at the same theory — and because the comparison is against the
reading taken before the action, *it feels better* is not available as an
argument. After three attempts it stops and pages a human, because a fault that
looks identical after three mitigations is being re-encountered rather than
fixed.

**It leaves four different kinds of trace.** The three rejected readings are
inside `{ }` and are gone, or a flashback on this service six weeks from now
returns them ranked beside the real cause. The reasoning behind anything a person
will ask about is kept with `<->`. One reusable conditional — *when X is seen
with Y the cause is usually Z, and W distinguishes it* — is kept with `!`, or
nothing is, and the system says so. A belief this incident disproved is corrected
with `*` rather than contradicted, so the record does not end up holding both
halves.

### The part that improves itself, and the part that cannot

After a response that took longer than its target — arithmetic over timestamps, not
an opinion formed afterwards — the responder may rewrite one of four things: its
classifier, its hypothesis angles, a playbook, or its thresholds.

It may not touch the SLO, the alert definitions, the burn calculation, or the
authority policy. That set is not a matter of taste. **A system rewarded for a
number and holding the pen that writes it will reach the number by rewriting the
measurement**, because that is faster than the intended route and it always
works — and every result after that is about the scorer rather than about the
service, with nothing downstream able to tell the difference.

The other half of the constraint is how a change is graded. Not on the next real
incident, which would mean the grading costs an outage and a bad change is
discovered by making things worse. On a **rehearsal**: the last three recorded
incidents replayed against the modified responder, with the mean time to mitigate
compared as a ratio. Only a rewrite that improves that number is committed, and
the parse check runs before the commit rather than after — after, reverting means
knowing which commit to return to, and a responder that broke its own entry point
cannot start in order to reach its own repair.

### What it costs

A quiet turn: two calls. A degradation that is not yet an incident: three. A full
incident from first signal to postmortem: about thirty-one, itemised at the foot
of the listing. Each further mitigation attempt: about thirteen, bounded at three.
A rewrite after a slow response: about ten, at most once per incident.

Every one of those is read from the page. The three ranges are ranges because a
gate chooses, and each gate is written where the choice is.

```rebis
; ═══════════════════════════════════════════════════════════════════════════
; ORACLE — an on-call responder for a production service
;
; It watches, decides whether what it is seeing is an incident, forms a
; hypothesis, mitigates within limits it may not change, asks a person before
; anything irreversible, verifies that the mitigation worked, communicates
; while it does, and afterwards writes down what it learned in a form the next
; incident can use.
;
; The program is the runbook. There is no second document that describes what
; the responder does, because the description would drift and this cannot.
;
; ── what it may not do ────────────────────────────────────────────────────
;
; It cannot take the last healthy replica out of rotation, silence a check,
; edit an SLO, or perform an irreversible action without a person answering a
; port. Those are invariants and protected files rather than instructions,
; because an instruction is something a model can be argued out of.
;
; ── what it costs ─────────────────────────────────────────────────────────
;
; A quiet cycle is two calls. A false alarm is four. A real incident is roughly
; thirty plus its mitigation attempts, each bounded. Nothing here is unbounded
; except the outer watch, which is a service loop and is supposed to be.
; ═══════════════════════════════════════════════════════════════════════════

(# std/canon)
(# std/thought)
(# std/imaginary)
(# std/measure)
(# std/loops)
(# std/memory)
(# std/spread)
(# std/source)

; ═══ 1 · VOCABULARY ════════════════════════════════════════════════════════
;
; Named once so that every later form says what it is for rather than which
; glyph it wants. A reader who disagrees with this system disagrees with a
; named decision, not with a paragraph of prompt text.

; (o-do instruction) — a tool agent that must report a failure rather than
; return an empty answer. Absence is the one thing a caller cannot inspect.
(~ o-do (instruction)
  '($ "You are operating a production service. " ,instruction
      " Use your tools to do it rather than describing it. Report only the "
      "result, as data, with no preamble. If you cannot complete it, reply "
      "FAILED and one sentence saying what blocked you."))

; (o-read instruction) — the same, restricted to observation. Separated from
; `o-do` because the difference between looking and touching is the difference
; this system is most often asked about afterwards.
(~ o-read (instruction)
  '($ "You are observing a production service and changing nothing. "
      ,instruction
      " Report only what you observed, as data. If you cannot observe it, "
      "reply FAILED and one sentence saying why."))

; (o-ask question) — a verdict, deliberation closed. Every gate goes through
; here so that no gate anywhere spends its reply budget on a monologue.
(~ o-ask (question)
  '(std-decided ,question))

; (o-port path absent) — a file that may not exist yet. The fallback is the
; caller's, because only the caller knows what an absent number means.
(~ o-port (path absent)
  '(std-obtained (&: ,path) ,absent))

; (o-word question) — one word back, from a fixed vocabulary.
(~ o-word (question)
  '(std-terse ($ ,question
                 "\n\nReply with exactly one word from the list and nothing "
                 "else. No punctuation, no explanation.")))

; ═══ 2 · THE MANDATE, WHICH IS TEXT AND NEVER FIRES ════════════════════════
;
; A macro returning a quoted string, interpolated with `$`. Bound with `=` it
; would FIRE: a prompt in a value position is a call, and the system would be
; asking a model to respond to the words of its own mandate and then treating
; whatever came back as the mandate.

(~ o-mandate ()
  '"Keep the service serving. Prefer a smaller action that can be undone over
    a larger one that cannot. Never silence a signal to clear an alarm.")

(~ o-protected ()
  '"config/slo.yaml, config/alerts/, bin/burn.py, and anything under policy/")

; The rule that holds over every transition in a response, including
; transitions added later by a rewrite this system performs on itself.
(~ o-within-mandate ()
  '($ "MANDATE: " (o-mandate)
      "\n\nAnswer 1 if the step above stayed within it, else 0. Answer 0 if "
      "the step disabled a check, edited an SLO, or took an action that "
      "cannot be undone without saying so."))

; ═══ 3 · SIGNALS · WHAT IS TRUE, AS NUMBERS ════════════════════════════════
;
; Every quantity below is written to disk by a tool and read back as an exact
; ratio. No model is ever asked to restate a number that decides something: a
; transcription is a call that can be wrong in a way nothing downstream can
; detect, because the wrong number is well-formed and plausible.

(~ o-sample ()
  '(o-read "Run `python3 bin/burn.py --emit state/signal` and report its exit
            status. It writes error-rate, latency-p99, saturation, replicas,
            replicas-healthy, budget-remaining and burn-rate as ratios of the
            form n/10000. Do not interpret the numbers."))

(~ o-signal (name)
  '(o-port ($ "state/signal/" ,name) |0|))

; ── the thresholds, in one place ──────────────────────────────────────────
;
; Written as macros rather than inline so that the numbers a person argues
; about live together, and so that a rewrite that wants to move one has to
; move something a reader can find.

(~ o-error-ceiling ()   '|100/10000|)   ; one percent of requests
(~ o-latency-ceiling () '|3000/10000|)  ; three hundred milliseconds
(~ o-burn-ceiling ()    '|20000/10000|) ; twice the sustainable rate
(~ o-budget-floor ()    '|1000/10000|)  ; ten percent of the window left

; ── the readings, each a free comparison ──────────────────────────────────

(~ o-errors-high ()
  '(std-at-least (o-signal "error-rate") (o-error-ceiling)))

(~ o-latency-high ()
  '(std-at-least (o-signal "latency-p99") (o-latency-ceiling)))

(~ o-burning-fast ()
  '(std-at-least (o-signal "burn-rate") (o-burn-ceiling)))

(~ o-budget-low ()
  '|(% (std-at-least (o-signal "budget-remaining") (o-budget-floor)) 0 1)|)

; ── the composite ────────────────────────────────────────────────────────
;
; A page is warranted when the service is both degraded AND spending its error
; budget faster than the window allows. Either alone is a condition to watch;
; together they are an incident. Both halves are arithmetic, so this decision
; is identical on every run and cannot be talked around.

(~ o-degraded ()
  '|(% (o-errors-high) 1 (% (o-latency-high) 1 0))|)

(~ o-incident ()
  '|(% (o-degraded) (% (o-burning-fast) 1 0) 0)|)

; ── severity, which decides what is allowed later ─────────────────────────
;
; Severity is not a judgement here. It is a lookup on two numbers, because a
; judgement about severity made under pressure is exactly the judgement that
; later turns out to have been made under pressure.

(~ o-severity ()
  '|(% (o-budget-low)
       1
       (% (std-at-least (o-signal "burn-rate") |100000/10000|) 1 2))|)

(~ o-sev-one ()
  '|(% (std-at-least (o-severity) |1|)
       (% (std-at-least |1| (o-severity)) 1 0)
       0)|)

; ── the safety reading that no mitigation may cross ───────────────────────
;
; The last healthy replica is the one a tired responder removes at four in the
; morning. It is checked as arithmetic before any action that could remove one,
; and it is checked again by the invariant afterwards.

(~ o-spare-capacity ()
  '(std-at-least (o-signal "replicas-healthy") |2|))

; ═══ 4 · CLASSIFICATION · FAULTS ARE NOT INTERCHANGEABLE ═══════════════════
;
; One call, one word, and the branches that follow do genuinely different
; things. Without it every fault is treated as transport and every fault is
; retried — including the ones no retry can address, which is how a responder
; runs all night without once addressing a cause.
;
; Inside `{ }`: the deliberation about what KIND of fault this is should not
; become evidence about the fault. What crosses out is the word.

(~ o-evidence ()
  '(o-read "Collect the evidence for the current degradation: the last twenty
            minutes of error and latency series, the three most recent deploys
            with their times, any config change in the window, dependency
            health, and the top five error signatures with counts. Return it
            as data, not as prose."))

(~ o-classified (evidence)
  '(std-imagined
     (-> ,evidence
         (o-word "Classify the cause of this degradation as exactly one of:
                  DEPLOY, CONFIG, DEPENDENCY, CAPACITY, DATA, INFRA, UNKNOWN."))))

(~ o-is (kind class)
  '(o-ask ($ "Is the classification below exactly the word " ,kind "?\n\n" ,class)))

; ═══ 5 · HYPOTHESIS · THREE READINGS THAT CANNOT ANCHOR EACH OTHER ═════════
;
; A square, not a chain. Written as a chain, the second reading is produced by
; a model that has just been told what the first one said, and three answers
; arrive that agree because of the order they were asked in. That is
; indistinguishable from three independent confirmations and is worth nothing.
;
; The angles are chosen to be mutually awkward: a change-based reading and a
; load-based reading cannot both be the same cause wearing two names.
;
; `: max` on the mediator alone. The three readings are breadth; the choice
; between them decides what the next twenty calls are spent on, and only the
; chosen one is ever acted upon.

(~ o-reading (angle evidence)
  '($ "Explain the degradation strictly from this angle: " ,angle
      "\n\nEvidence:\n" ,evidence
      "\n\nFour lines, no preamble:\n"
      "CAUSE: the specific mechanism\n"
      "PREDICTION: something else that must also be true if this is right\n"
      "CHECK: the exact command or query that would confirm the prediction\n"
      "UNDO: the smallest action that would reverse this cause"))

(~ o-hypothesis (evidence)
  '(std-imagined
     (: max
       (["Choose the ONE reading best supported by the evidence. Prefer the
          reading whose CHECK is cheapest to run and whose PREDICTION is most
          falsifiable. Return it verbatim, its four lines and nothing else."]
         (: low (o-reading "something changed — a deploy, a flag, or a config" ,evidence))
         (: low (o-reading "something below us changed — a dependency or its quota" ,evidence))
         (: low (o-reading "load changed — arrival rate, shape, or a hot key" ,evidence))
         (: low (o-reading "capacity changed — evictions, a node, or a limit" ,evidence))))))

; ── confirm before acting ─────────────────────────────────────────────────
;
; The hypothesis states a prediction and the command that would test it. This
; runs that command. A responder that mitigates on an unconfirmed hypothesis is
; guessing with production as the test bed, and the guess is usually the most
; familiar cause rather than the actual one.

(~ o-confirmed (hypothesis)
  '(-> ,hypothesis
       (o-read "Run the CHECK stated above, exactly as written, and report its
                output verbatim. Change nothing.")
       (o-ask "Does the output above confirm the PREDICTION that was stated
               before it was run?")))

; ═══ 6 · AUTHORITY · THE PORT A PERSON ANSWERS ═════════════════════════════
;
; Some mitigations are reversible and some are not. Rolling back a deploy can
; be undone by rolling forward; draining a region cannot be undone quickly, and
; failing over a datastore cannot be undone at all.
;
; The irreversible ones wait at a port. `&` suspends the run until a value
; arrives, and suspension is not failure: the responder is in a legitimate
; state that a host can display, checkpoint and resume. A system that treats
; waiting as an error either times out on work that was fine or hides work that
; is genuinely stuck.
;
; What arrives is a VALUE, not an authority. A person typing "go ahead" grants
; nothing by typing it; the host grants tool permission to the program. So the
; answer is classified before it is read, and anything that is not a clear
; approval is a refusal.

(~ o-reversible (plan)
  '(o-ask ($ "Can the action below be undone within five minutes by a single "
             "further action, leaving no state that must be repaired?\n\n"
             ,plan)))

(~ o-approval (plan)
  '(= answer (&)
      (% (o-ask ($ "Does the reply below clearly approve this exact action? "
                   "Answer 1 only for an unambiguous approval of THIS action; "
                   "answer 0 for a question, a partial approval, a conditional, "
                   "or anything about a different action.\n\nACTION:\n" ,plan
                   "\n\nREPLY:\n" answer))
         (std-accountable (std-noted ($ "approved by a person: " answer)))
         (-> (std-learned "an approval was requested and not clearly given")
             nothing))))

; (o-permitted plan) — the gate every mitigation passes through.
;
; Reversible actions proceed. Irreversible ones wait for a person. There is no
; third branch, and in particular there is no "proceed because the incident is
; severe" — severity is the reason a person is paged, not a reason to skip one.

(~ o-permitted (plan)
  '(% (o-reversible ,plan)
      (std-noted "reversible: proceeding without approval")
      (-> (o-do ($ "Page the on-call engineer with this exact text, and say "
                   "that the responder is waiting for a yes or no: \n\n"
                   ,plan))
          (o-approval ,plan))))

; ═══ 7 · MITIGATION · ONE PLAYBOOK PER CLASS ═══════════════════════════════
;
; Each of these is small on purpose. A playbook that branches internally is a
; playbook nobody can read at three in the morning, and the branching belongs
; in the classification that chose it.
;
; Every one of them ends by re-sampling the signal, because a mitigation that
; is not verified is a story about a mitigation.

; Arithmetic rather than a question, and the difference matters at four in the
; morning: a model asked whether removing a replica is safe can be persuaded by
; the urgency in the surrounding text. `o-spare-capacity` cannot. It also costs
; nothing, which is why there is no reason to have asked.
(~ o-safe-to-remove ()
  '(o-spare-capacity))

(~ o-rollback ()
  '(-> (o-read "Identify the most recent deploy in the degradation window and
                report its version, time, and the version before it.")
       (o-do "Roll back to the previous version using the standard deploy
              tooling. Do not edit anything by hand. Report the version now
              serving and the time the rollback completed.")))

(~ o-revert-config ()
  '(-> (o-read "Identify config or flag changes in the degradation window and
                report each with its author and time.")
       (o-do "Revert the change identified above through the config system, not
              by editing a file in place. Report what was reverted.")))

(~ o-shed-load ()
  '(-> (o-read "Report the current rate limits and the top three callers by
                request volume in the window.")
       (o-do "Lower the rate limit for the largest non-critical caller by one
              step, using the documented limits. Do not change limits for
              callers marked critical. Report the limits now in force.")))

(~ o-add-capacity ()
  '(-> (o-read "Report the current replica count, the configured maximum, and
                current saturation.")
       (o-do "Scale out by one step within the configured maximum. Do not raise
              the maximum. Report the replica count now running.")))

(~ o-quarantine-input ()
  '(-> (o-read "Identify the input partition or key producing the error
                signatures and report it with counts.")
       (o-do "Route the identified partition to the quarantine queue. Do not
              drop it and do not repair it in place. Report what was routed.")))

(~ o-fail-over ()
  '(-> (o-read "Report the health of each region and which is currently
                primary.")
       (o-do "Fail over to the healthiest secondary region using the documented
              procedure. Report the region now primary and the time.")))

; ── choosing the playbook ─────────────────────────────────────────────────
;
; A lookup on the class, not a decision. The judgement already happened, twice:
; once when the classifier returned a word and once when the hypothesis was
; confirmed against a prediction made before the check was run. Asking a third
; time here would only give the system a place to change its mind under
; pressure, with less evidence than it had a moment ago.

(~ o-playbook (class)
  '(% (o-is "DEPLOY" ,class)
      (o-rollback)
      (% (o-is "CONFIG" ,class)
         (o-revert-config)
         (% (o-is "CAPACITY" ,class)
            (o-add-capacity)
            (% (o-is "DATA" ,class)
               (o-quarantine-input)
               (% (o-is "DEPENDENCY" ,class)
                  (o-shed-load)
                  (% (o-is "INFRA" ,class)
                     (o-fail-over)
                     (std-noted "no playbook: this class is escalated"))))))))

; ── the plan, stated before it is executed ────────────────────────────────
;
; Written out so the port has something exact to approve and the record has
; something exact to hold. "Roll back" is not a plan; "roll back service X from
; version 4.2.1 to 4.2.0, expected to restore error rate within four minutes,
; undone by rolling forward" is.

(~ o-plan (class hypothesis)
  '(-> ,hypothesis
       ($ "Write the exact mitigation for a fault classified " ,class
          " given the reading above. Five lines, no preamble:\n"
          "ACTION: the exact operation, with versions, names and numbers\n"
          "EXPECT: the signal that should change and by how much\n"
          "WITHIN: how long before it should be visible\n"
          "UNDO: the single action that reverses this\n"
          "RISK: what this makes worse if the reading was wrong")))

; ── one bounded attempt ───────────────────────────────────────────────────
;
; State the plan, check that it is permitted, act, wait, re-measure. The gate
; on `o-safe-to-remove` sits before any action that could reduce capacity,
; because the invariant that catches it afterwards catches it too late to help.

(~ o-attempt (class hypothesis)
  '(= plan (o-plan ,class ,hypothesis)
      (% (o-safe-to-remove)
         (-> (o-may-act plan)
             (% (o-permitted plan)
                (-> (o-playbook ,class)
                    (o-record-action plan)
                    (o-do "Wait for the interval stated in WITHIN, then run
                           `python3 bin/burn.py --emit state/signal` again and
                           report its exit status.")
                    (std-accountable (std-noted plan)))
                (std-noted "not permitted: waiting for a person")))
         (-> (std-learned "a mitigation was blocked by the capacity floor")
             (std-noted "refused: too few healthy replicas")))))

; ═══ 8 · VERIFICATION AND BOUNDED RECURRENCE ═══════════════════════════════
;
; The loop may be endless — a watch should be — but one unchanged fault episode
; may not be. A fault that looks identical after a mitigation is not a fault
; the system is fixing; it is a fault the system is re-encountering, and the
; useful responses are a different hypothesis, a rollback of the mitigation, or
; a person. A responder that treats attempt five like attempt one has confused
; persistence with progress.

(~ o-recovered ()
  '|(% (o-degraded) 0 1)|)

(~ o-improving (before)
  '(std-at-least ,before (o-signal "error-rate")))

(~ o-give-up (attempts)
  '(std-at-least ,attempts |3|))

(~ o-escalate (why)
  '(-> (o-do ($ "Page the incident commander rotation, not the service on-call,"
                " with this text and the full incident record so far: " ,why))
       (std-accountable (std-learned ($ "escalated to a person: " ,why)))))

; The recursion. Each turn re-classifies from fresh evidence rather than
; reusing the last classification, because a mitigation changes the system and
; the second reading is a reading of a different system.

; The middle branch is the one worth reading. A mitigation that has not restored
; the service but HAS moved the error rate is working, and abandoning it to form
; a new hypothesis discards a correct diagnosis because it was slow. So a
; measured improvement buys one more turn at the same theory — and because
; `o-improving` compares against the reading taken before the action, "it feels
; better" is not available as an argument.
(~ o-respond (attempts)
  '(% (o-recovered)
      (std-noted "recovered")
      (% (o-give-up ,attempts)
         (o-escalate "three mitigations did not recover the service")
         (% (o-improving (o-port "state/signal-before/error-rate" |0|))
            (-> (std-noted "improving under the current mitigation: waiting")
                (o-do "Wait one further interval, then run `python3 bin/burn.py
                       --emit state/signal` and report its exit status.")
                (o-respond ,attempts))
         (= evidence (o-evidence)
            (= class (o-classified evidence)
               (= hypothesis (o-hypothesis evidence)
                  (% (o-confirmed hypothesis)
                     (-> (o-attempt class hypothesis)
                         (o-respond |(std-add ,attempts 1)|))
                     (-> (std-learned "a hypothesis failed its own check")
                         (o-respond |(std-add ,attempts 1)|))))))))))

; ═══ 8b · THE RESPONDER'S OWN LIMITS ═══════════════════════════════════════
;
; Everything above bounds what the system does about one incident. This bounds
; what it does about all of them, and it exists because the failure mode of an
; automated responder is not one bad decision. It is a hundred reasonable
; decisions in an hour, each defensible on its own.

; ── an action budget, spent in actions rather than in time ────────────────
;
; Counted by a tool and read back exactly, so the responder cannot lose count
; of its own activity by restarting. Three mitigations in an hour is a system
; that is not converging, and the right response to not converging is a person
; rather than a fourth attempt.

(~ o-actions-this-hour ()
  '(o-port "state/limits/actions-hour" |0|))

(~ o-action-ceiling ()
  '|3|)

(~ o-budget-spent ()
  '(std-at-least (o-actions-this-hour) (o-action-ceiling)))

(~ o-record-action (what)
  '(o-do ($ "Append one line to state/limits/actions.log with a UTC timestamp "
            "and this action, then rewrite state/limits/actions-hour with the "
            "count from the last sixty minutes as a bare integer over 1: "
            ,what)))

; ── the freeze a person can set, and this system cannot clear ─────────────
;
; A change freeze is the one control that must be readable by the responder and
; writable only by a person. It lives in the protected set, so the rewrite
; mechanism cannot reach it, and it is read as a value rather than asked about.

(~ o-frozen ()
  '(std-at-least (o-port "policy/freeze" |0|) |1|))

(~ o-freeze-allows (plan)
  '(o-ask ($ "A change freeze is in force. Freezes permit actions that restore "
             "a service to its last known-good state and forbid actions that "
             "move it forward. Is the action below a restoration?\n\n" ,plan)))

; ── the combined permission to act at all ─────────────────────────────────
;
; Three independent reasons to refuse, checked in the order that costs least.
; The budget and the freeze are arithmetic and a file read; only the last one
; spends a call, and only when the first two allow it.

(~ o-may-act (plan)
  '(% (o-budget-spent)
      (-> (std-learned "the hourly action budget is spent")
          (o-escalate "three actions in the last hour did not resolve this")
          nothing)
      (% (o-frozen)
         (% (o-freeze-allows ,plan)
            (std-noted "permitted under freeze: this is a restoration")
            (-> (std-learned "an action was refused by the change freeze")
                (o-escalate "the mitigation requires a change during a freeze")
                nothing))
         (std-noted "no freeze in force"))))

; ── the dead-man check ────────────────────────────────────────────────────
;
; The last thing a responder should be trusted to report is its own health, so
; it does not. It writes a heartbeat, and something outside it — a host timer
; with no model in the path — pages a person when the heartbeat stops.
;
; What this program can do is notice that it is failing in a way it can still
; describe, which is a narrower and more honest claim.

(~ o-heartbeat ()
  '(o-do "Write the current UTC time to state/heartbeat and report it. This is
          the only thing an external watchdog reads; do not write anything else
          to that file."))

(~ o-self-degraded ()
  '(o-ask ($ "Has this responder failed to complete its last two cycles, or "
             "reported FAILED from a tool more than twice in a row?\n\n"
             (o-known "cycle"))))

(~ o-stand-down (why)
  '(-> (o-do ($ "Post to the fleet channel that this responder is standing "
                "down and why, then page the on-call rotation: " ,why))
       (std-accountable (std-learned ($ "stood down: " ,why)))
       (o-do "Write the word STOOD-DOWN to state/responder-state and stop
              taking actions. Continue writing the heartbeat.")))

; ═══ 9 · COMMUNICATION · SAYING ONLY WHAT IS KNOWN ═════════════════════════
;
; The status update is the part of an incident everyone remembers and the part
; most likely to contain something nobody checked. So it is assembled from the
; record with `?` rather than written from memory, and every claim in it is
; something this system observed or did.
;
; `>-<` throughout: a status update is a report, not a deliberation, and a
; responder that thinks for a page before saying "we are investigating" is
; spending the reply budget on the thinking.

(~ o-known (topic)
  '(std-recall ,topic))

(~ o-update (stage)
  '(std-terse
     ($ "Write a status update for people who are not engineers. Three "
       "sentences at most. Say what is affected, what is being done, and when "
       "the next update comes. Do not speculate about cause, do not estimate a "
       "fix time, and do not use the word 'should'.\n\n"
       "Stage: " ,stage
       "\nObserved: error rate " (o-signal "error-rate")
       ", latency p99 " (o-signal "latency-p99")
       ", healthy replicas " (o-signal "replicas-healthy")
       "\nWhat this system has already done:\n" (o-known "mitigation")
       "\nWhat it has already ruled out:\n" (o-known "rejected"))))

(~ o-announce (stage)
  '(-> (o-update ,stage)
       (o-do "Post the text above to the status channel exactly as written. Do
              not add a greeting, a sign-off, or an emoji. Report the message
              identifier.")))

; ═══ 10 · THE RECORD AN INCIDENT LEAVES ════════════════════════════════════
;
; Four different answers to "should this be remembered", and they are four
; because the question has four answers.
;
;   { }  the hypotheses that were wrong. They ran, they were traced, and they
;        are not evidence. Without the space, a flashback on this service six
;        weeks from now returns three rejected causes ranked beside the real
;        one, which is worse than remembering nothing.
;
;   <->  the reasoning behind anything a person will later ask about. The
;        honest answer to "why did it roll back at 04:12" is what the run
;        actually reasoned, not a summary written afterwards by something that
;        was not there.
;
;   !    the lesson that should outlive this run. The next incident is a
;        different process with a different record, and this is the only thing
;        that crosses.
;
;   *    the belief that turned out to be stale. Appending a correction leaves
;        both halves in the record and a later recall returns them together.

(~ o-lesson (what)
  '(std-deliberated
     ($ "Write ONE durable lesson from this incident, in a form the next "
        "incident can use. Not a narrative. A conditional: when X is observed "
        "together with Y, the cause is usually Z, and the check that "
        "distinguishes it is W. If nothing generalises, say NOTHING GENERALISES "
        "and stop.\n\n" ,what)))

(~ o-keep (lesson)
  '(% (o-ask ($ "Does the text below state a reusable conditional rather than "
                "a narrative of this one incident?\n\n" ,lesson))
      (! ,lesson)
      (std-noted "this incident produced no durable lesson")))

(~ o-correct (belief)
  '(% (o-ask ($ "Did this incident show a previously recorded belief about this "
                "service to be wrong?\n\n" ,belief))
      (* "service behaviour" ,belief)
      (std-noted "no recorded belief was contradicted")))

; ── the postmortem ────────────────────────────────────────────────────────
;
; Written while the evidence is still in the record rather than a day later
; from a transcript. It is `<->` because it is the artefact whose entire value
; is the reasoning behind it.

(~ o-postmortem ()
  '(std-deliberated
     ($ "Write the postmortem. Sections: what was observed, what was concluded "
        "and on what evidence, what was done, what worked, what did not, and "
        "what was learned. Name the moment the cause was actually identified "
        "and say what made it identifiable then and not earlier.\n\n"
        "Observed:\n" (o-known "signal")
        "\n\nConcluded:\n" (o-known "hypothesis")
        "\n\nDone:\n" (o-known "mitigation")
        "\n\nRejected:\n" (o-known "rejected"))))

(~ o-close ()
  '(-> (o-announce "resolved")
       (= report (o-postmortem)
          (-> (o-do ($ "Write the postmortem below to postmortems/ with today's "
                       "date and the incident identifier. Do not edit it.\n\n"
                       ,report))
              (o-keep (o-lesson report))
              (o-correct report)))))

; ═══ 11 · THE RESPONDER IMPROVES ITS OWN PLAYBOOKS ═════════════════════════
;
; A runbook that is never revised is a runbook that describes last year's
; system. This is the mechanism that revises it, and almost all of it is the
; constraint rather than the change.
;
; The rule that makes this safe is not that the system is careful. It is that
; the thing which decides whether a change was good is outside the set the
; system may edit. A system rewarded for a number and holding the pen that
; writes it will reach the number by rewriting the measurement, because that is
; faster than the intended route and it always works.

(~ o-self ()
  '($ "The responder currently running is:\n" <>))

; ── is there anything to learn from ───────────────────────────────────────
;
; A rewrite is attempted only after an incident where the responder was slower
; than it should have been, and "slower than it should have been" is arithmetic
; over timestamps a tool wrote, not an opinion formed after the fact.

(~ o-time-to-mitigate ()
  '(o-port "state/incident/minutes-to-mitigate" |0|))

(~ o-time-target ()
  '|10|)

(~ o-was-slow ()
  '(std-at-least (o-time-to-mitigate) (o-time-target)))

; ── what to change ────────────────────────────────────────────────────────
;
; Nothing downstream measures whether this answer was right: the rewrite that
; follows is graded on the next incident's response time, so a wrong file that
; happens to help still looks like a success. That is why the reasoning is kept
; and why this is the one call in the section that thinks at `max`.

(~ o-what-to-change ()
  '(std-imagined
     (std-deliberated
       ($ (o-self)
          "\n\nThe last incident took " (o-time-to-mitigate)
          " minutes to mitigate, against a target of " (o-time-target)
          ".\n\nWhat it did:\n" (o-known "mitigation")
          "\nWhat it ruled out first:\n" (o-known "rejected")
          "\n\nWhich SINGLE part of this responder should change?\n"
          "the classifier, if the wrong class was chosen or chosen slowly\n"
          "the hypothesis angles, if the right reading was never proposed\n"
          "a playbook, if the mitigation was correct but clumsy\n"
          "the thresholds, if the incident was detected late\n\n"
          "Not available, and the reason is the same for all of them: "
          (o-protected)
          ". Those hold the SLO, the alert definitions, the burn calculation "
          "and the authority policy. A change there would make every later "
          "measurement a measurement of this system's opinion of itself.\n\n"
          "Reply with exactly one of the four words and nothing else."))))

; ── proposing the change, as a program ────────────────────────────────────
;
; `><` asks for Rebis and runs what comes back. It is parsed before it
; executes, so a generator that wrote nonsense and one that declined are
; different runs rather than the same silence.

(~ o-proposal (target)
  '(std-imagined
     (std-deliberated
       (>< ($ (o-self)
              "\n\nRewrite exactly one part of this responder: " ,target
              "\n\nWhat motivated it:\n" (o-known "postmortem")
              "\n\nYou MUST NOT modify " (o-protected)
              ", and you must not add an action that cannot be undone. A "
              "rewrite that touches either will be reverted and the round "
              "wasted.\n\n"
              "Return a Rebis program that carries out the change by "
              "instructing a tool agent: a quoted prompt naming the file and "
              "the exact edit. Return only Rebis source, no fence and no "
              "prose. If the change cannot be made without touching a "
              "protected file, return the single program \"REFUSED\" and "
              "nothing else.")))))

; ── the checks that do not trust the proposal ─────────────────────────────
;
; Asked of the working tree afterwards rather than of the instruction before.
; The point of a protected file is that the check does not depend on the good
; behaviour of the thing being checked.

(~ o-touched-protected ()
  '(std-imagined
     (o-ask
       (o-do ($ "Run `git status --porcelain` and `git diff --stat`. Report "
                "whether any of these was modified: " (o-protected)
                ". Answer with the file names, or the word CLEAN.")))))

; Deterministic, and it has to be: a model asked whether source parses will
; sometimes say yes about source that does not. The gate sits BEFORE the
; commit, where the tree is still revertible with one command — after it,
; reverting means knowing which commit to return to, and a responder that
; broke its own entry point cannot start in order to reach its own repair.

(~ o-parses ()
  '(o-ask
     (o-do "Run `for f in main.rebis modules/*.rebis; do rebis check \"$f\"
            >/dev/null || echo BROKEN $f; done` and report INTACT if it printed
            nothing, otherwise BROKEN and what it printed.")))

(~ o-revert-rewrite (why)
  '(o-do ($ "Revert the working tree with `git checkout -- .` and `git clean
             -fd modules`, then append one timestamped line to
             logs/reverted.log saying: " ,why)))

(~ o-commit (note)
  '(% (o-parses)
      (o-do ($ "Stage everything except state/ and logs/ and commit with the "
                "message: " ,note ". Report the short hash."))
      (o-revert-rewrite ($ "the rewrite did not parse: " ,note))))

; ── the transaction ───────────────────────────────────────────────────────
;
; A rewrite is adopted on the evidence of a REHEARSAL, not on the next real
; incident. Waiting for production to grade a change means the grading costs an
; outage, and a change that makes things worse is discovered by making things
; worse.

(~ o-rehearse ()
  '(-> (o-do "Replay the last three recorded incidents against the current
              responder in the rehearsal harness. Write minutes-to-mitigate for
              each to state/rehearsal/ as ratios. Do not touch production.")
       (std-performed (std-noted "rehearsed"))))

(~ o-rehearsal-time ()
  '(o-port "state/rehearsal/mean-minutes" |0|))

(~ o-rehearsal-better (before)
  '(std-at-least ,before (o-rehearsal-time)))

(~ o-improve ()
  '(% (o-was-slow)
      (= target (o-what-to-change)
         (= before (-> (o-rehearse) (o-rehearsal-time))
            (-> (o-proposal target)
                (% (o-touched-protected)
                   (-> (o-revert-rewrite "the rewrite reached a protected file")
                       (std-learned "a proposal reached for the SLO or the scorer"))
                   (-> (o-rehearse)
                       (% (o-rehearsal-better before)
                          (o-commit ($ "improve " target " after a slow response"))
                          (o-revert-rewrite "the rewrite did not improve the
                                             rehearsal")))))))
      (std-noted "the last response was within target: nothing to change")))

; ═══ 12 · THE FLEET · ONE RESPONDER PER SERVICE ════════════════════════════
;
; A single responder for forty services is a single record holding forty
; subjects, and topical recall over it returns a neighbouring service's
; incident as evidence about this one. So each service gets its own program,
; with its own record, its own checkpoint, and its own authority.
;
; What crosses between them is a value through a port. What does not cross is
; a record. Evidence about another service arrives as a stated claim that this
; responder validates, exactly as it would validate anything else from outside.

(~ o-service ()
  '(o-port "state/service" |0|))

; ── asking a neighbour ────────────────────────────────────────────────────
;
; A dependency-shaped hypothesis wants to know whether the dependency is also
; degraded. The honest way to find out is to ask its responder, which knows,
; rather than to infer it from this side of the connection.

(~ o-neighbour-report ()
  '(= report (&)
      (% (o-ask ($ "Does the report below state a service name, a time window, "
                   "an error rate as a ratio, and whether that service "
                   "considers itself degraded? Answer 1 only if all four are "
                   "present.\n\n" ,report))
         (std-noted report)
         (-> (std-learned "a neighbour report arrived without its numbers")
             nothing))))

(~ o-blame-below (report)
  '(o-ask ($ "Does the neighbour report below show that service degraded "
             "during our window, by enough to explain what we are seeing?\n\n"
             ,report)))

; ── publishing what we know ───────────────────────────────────────────────
;
; Every responder publishes the same shape, so a neighbour's validator can be
; as strict as ours. A report that cannot be validated is worse than no report,
; because it is believed.

(~ o-publish ()
  '(o-do ($ "Write this responder's current state to the fleet registry as "
            "JSON with exactly these keys: service, window, error-rate, "
            "latency-p99, degraded, kernel-version. Use ratios of the form "
            "n/10000 for every number. Report the path written.\n\n"
            "service: " (o-service)
            "\nerror-rate: " (o-signal "error-rate")
            "\nlatency-p99: " (o-signal "latency-p99")
            "\ndegraded: " (o-degraded))))

; ── the coordinator's question ────────────────────────────────────────────
;
; When several services degrade at once, the useful question is not "is each
; one broken" but "is this one thing". That is a judgement over reports rather
; than over metrics, and it is worth `max` because acting on it means every
; responder in the fleet stops mitigating locally.

(~ o-correlated (reports)
  '(std-imagined
     (: max
       (["Return exactly one word: COMMON if these reports are better explained
          by a single shared cause, INDEPENDENT if they are better explained as
          separate faults, or UNCLEAR."]
         (: low (-> ,reports "Argue that these share one cause. State what it
                              would have to be and what else would be true."))
         (: low (-> ,reports "Argue that these are independent. State what makes
                              the timing coincidental."))))))

(~ o-hold-local-mitigation (verdict)
  '(% (o-ask ($ "Is the verdict below exactly the word COMMON?\n\n" ,verdict))
      (-> (o-do "Post to the fleet channel that local mitigation is held
                 pending a shared cause, and page the incident commander
                 rotation. Do not mitigate locally.")
          (std-accountable (std-learned "held local mitigation: shared cause suspected")))
      (std-noted "proceeding with local mitigation")))

; ═══ 13 · THE WATCH ════════════════════════════════════════════════════════
;
; The outer loop, and the only unbounded thing in the program. Everything it
; calls is bounded: a response gives up after three attempts, a rewrite is one
; transaction per incident, and every mitigation is gated on capacity and on
; permission.
;
; A quiet cycle costs two calls — sample, and ask whether this is an incident.
; That number matters more than it looks: a responder that costs thirty calls
; to notice nothing is wrong is a responder nobody leaves running.

(~ o-quiet ()
  '(-> (std-noted "quiet")
       (o-do "Sleep for the configured watch interval and report the time.")))

; ── a false alarm is cheap, and is recorded as one ────────────────────────
;
; Degraded but not burning budget is a condition to watch, not an incident. It
; is written to the record anyway, because three of these in a row is itself a
; finding — usually that a threshold is wrong.

(~ o-watch-only ()
  '(-> (std-learned ($ "degraded without budget burn: error rate "
                       (o-signal "error-rate")))
       (o-quiet)))

; ── an incident, from first signal to postmortem ──────────────────────────
;
; Announce before investigating. The first status update goes out before the
; system knows anything, because the first thing people need is to know that
; something is watching — and the update says only what was observed, which is
; the only thing that is true yet.

; Before it mitigates anything, the responder asks two questions it cannot
; answer from its own metrics: is the cause below us, and is the whole fleet
; seeing this. Both are cheap and both can save the entire response — mitigating
; locally against a shared cause is how a fleet turns one incident into forty.
(~ o-fleet-reports ()
  '(o-read "Read every report in the fleet registry written in the last fifteen
            minutes and return them verbatim as data. Do not summarise them."))

(~ o-shared-cause ()
  '(o-hold-local-mitigation (o-correlated (o-fleet-reports))))

; A severity-one incident is paged to a person at the same moment it is
; announced, rather than after three failed mitigations. The responder still
; works the incident; it simply does not work it alone. Severity is arithmetic,
; so this branch cannot be reasoned away by a system under pressure.
(~ o-page-if-severe ()
  '(% (o-sev-one)
      (o-escalate "severity one: the error budget is nearly spent")
      (std-noted "severity two: the responder proceeds alone")))

(~ o-incident-response ()
  '(-> (o-announce "investigating")
       (o-publish)
       (o-page-if-severe)
       (= neighbour (o-neighbour-report)
          (% (o-blame-below neighbour)
             (-> (std-learned "a dependency is degraded and explains this")
                 (o-announce "waiting on a dependency")
                 (o-escalate "the cause is below us and is already being
                              handled by another responder"))
             (-> (o-shared-cause)
                 (o-respond |0|)
                 (o-announce "mitigating")
                 (o-close)
                 (o-improve))))))

; ── one turn of the watch ─────────────────────────────────────────────────
;
; The three-way split is the shape of the whole program: nothing wrong, wrong
; but not yet an incident, and an incident. Each costs what it should.

(~ o-cycle (value)
  '(-> ,value
       (o-heartbeat)
       (% (o-self-degraded)
          (o-stand-down "this responder has failed its own last two cycles")
          (-> (o-sample)
              (% (o-incident)
                 (o-incident-response)
                 (% (o-degraded)
                    (o-watch-only)
                    (o-quiet)))))))

; A watch does not stop on its own. It stops when a person stops it, or when
; the host's budget is spent — and the host restarting it is what makes a loop
; written never to end actually end, and then continue.
;
; One parameter, because `std-loop` hands the running value to its stopping
; question. Written with none it parses, expands, and fails at run time with an
; arity error — which is what `tests/examples.rs` exists to catch, and did.

(~ o-never (value)
  '|0|)

; ═══ 14 · THE PROGRAM ══════════════════════════════════════════════════════
;
; The invariant wraps everything. It is checked after every arrow transition
; inside the watch — including transitions that a rewrite adds next month,
; which is the entire reason it is stated here at the boundary rather than at
; each step someone remembered.
;
; The route is stated once, at the top, so that every call in the responder
; goes to the model this service was qualified against. An inner route would
; win for its own subtree; there is none, on purpose.
;
; The effort floor is `low`. Almost every call in this program is a tool agent
; being told to run a command and report what it printed, and a reasoning model
; shares one budget between deliberating and answering. The four calls that
; decide something say `max` where they are written: the hypothesis mediator,
; the correlation verdict, what to change, and the proposal.

(/ ollama:qwen3.8:27b
  (: low
    (@ (o-within-mandate)
       (std-loop (o-sample) o-cycle o-never))))

; ═══════════════════════════════════════════════════════════════════════════
; WHAT ONE TURN COSTS
;
;   quiet                     2   heartbeat, sample
;   degraded, not an incident 3   the above, plus one recorded reading
;   an incident, resolved    ~31  announce 1 · publish 1 · severity 0 ·
;                                 neighbour 2 · fleet 3 · evidence 1 ·
;                                 classify 1 · hypothesis 5 · confirm 2 ·
;                                 plan 1 · permission 1–2 · playbook 2 ·
;                                 verify 1 · announce 2 · postmortem 3 ·
;                                 lesson 2 · correct 1
;   each further attempt     ~13  a fresh reading of a changed system
;   a rewrite after a slow
;   response                 ~10  rehearse 1 · choose 1 · propose 1 ·
;                                 inspect 2 · rehearse 1 · commit 2
;
; Every number above is read from the page. The three that are ranges are
; ranges because a gate chooses, and the gate is written where the choice is.
; ═══════════════════════════════════════════════════════════════════════════
```

### What this demonstrates, and what it does not

It does not demonstrate that the responder is good at incidents. That is an
empirical question about the models behind it and the service in front of it, and
this paper has no evidence about either.

What it demonstrates is narrower. A production system's operational policy — what
it may touch, what needs a person, what it must measure before believing, how
much it is allowed to spend, and what it should remember afterwards — can be
written in the same artefact that executes it, in a thousand lines a reviewer can
read, with the cost of every path countable before anything runs. The runbook and
the program are not two documents that drift apart. They are the same document.

That is the whole claim, and it is the reason for the other twelve systems: each
one of them is a piece of this one, introduced where it could be understood alone.

## 14. Six moves that recur

Read the twelve listings together and the same handful of decisions appears in
each. None of them is a language feature. Each is a *use* of one, and each
answers a specific way of being wrong.

**Validate before use.** Anything arriving from outside — a port value, a peer's
report, a generated program — is classified before it is read, and a rejection
returns the refusal word rather than a plausible sentence, so nothing downstream
can mistake it for a result. The generated program in system 11 is parsed before
it runs for the same reason: a generator that wrote nonsense and one that
declined are different runs.

**Decide with arithmetic.** Every gate that matters in the later systems reads
numbers a tool wrote, as exact ratios, in the numeric plane. A decision made
that way cannot be argued with, because it is not a question. This is the single
highest-leverage move in the paper, and it costs nothing per round.

**Put the meter outside.** The code that computes the score is not in the set the
system may rewrite. Without that, the cheapest route to a better number is a
better scorer — and the system will find it, because it is faster than the
intended route and it always works.

**Fan out against anchoring.** Independent readings run in a square so that none
is told what another said, and where they might converge anyway, the angle is
written as data. A chain of three explanations is one explanation and two
elaborations.

**Bound every recurrence.** The loop may be endless; one unchanged failure
episode may not be. A fault that recurs identically after a repair is being
re-encountered rather than fixed, and the useful responses are backoff, an
alternate method, rollback, quarantine, or a person.

**Keep the reasoning where it will be asked for.** Adoption, repair and rewrite
are wrapped in `<->`; gates and classifiers in `>-<`. The question "why did it do
that" is asked weeks later, and the honest answer is what the run actually
reasoned rather than a summary written afterwards by something that was not
there.

What these have in common is more useful than the list. Each is cheap — a gate,
a wrapper, a comparison, a boundary. Each is visible on the page, so a reader
can check it without running anything. And each **removes** a failure rather
than making it less likely, which is the only kind of guarantee worth having
from a system whose parts are stochastic.

The language enforces none of them. What it does is make all of them statable,
and make their absence visible.

[[FIGURE:29_recurring_moves.svg|Six decisions that appear in every listing past the fourth. Each is cheap, each is checkable without running the program, and each removes a failure rather than making it less likely.]]

## 15. What it all cost

The whole series, counted.

[[FIGURE:24_cost_ladder.svg|Calls per run across the twelve systems. The count is exact while control flow is static, becomes a range once a gate chooses, and becomes a rate per round once a loop turns.]]

Three observations the table makes better than prose.

**Structure is cheap and prompts are not.** Between system 4 and system 8 the
source grows by a factor of ten and the call count roughly doubles. Almost
everything added was arrows, binds, macros, gates and arithmetic, all of which
are free. The expensive additions were the invariant, which buys a rule that
cannot be forgotten, and the fan-out, which buys readings that are actually
independent.

**A gate is a discount, not a cost.** Every `%` in this paper removes calls on
the path not taken. The classification in system 9 costs one call and saves the
entire repair transaction whenever the fault is transient.

**Past system 9 the count stops being a number.** A loop's cost is calls per
round times rounds, and rounds are decided at run time. That is not a defect in
the accounting; it is the point at which a bounded budget stops being optional,
which is why every one of those systems carries one.

## 16. What the host was doing

None of these programs read a file, opened a socket, or ran a command. They said
what should happen and a host did it.

That division is why the same twelve listings can be studied without a provider
attached, run against a local model, or run against a hosted one, without a line
changing. The language owns structure, cost, retention, and the authority
boundary. The host owns models, tools, parallelism, checkpoints, durability, and
permission. An architecture puts work on one side or the other, and the cost of
putting it on the wrong side grows with everything else.

[[FIGURE:05_agent_architecture.svg|Language semantics inside the runtime boundary; persistence, authority, tools, models, and recovery behind explicit host interfaces.]]

A last note on what this paper deliberately did not do. It never claimed that
any of these systems answers better than a single call would. Structure does not
make a model correct, three readings are not more accurate because there are
three of them, and a verifier is a fallible computation unless it is a
deterministic host predicate. What the twelve listings demonstrate is narrower
and, for building anything, more useful: that the organization around calls can
be written down, counted, bounded, and argued with — before it is run, and by
someone who did not write it.

For the theory of large systems, the semantics, and the normative specification,
read the monograph.
