# Category Theory and the Rebis Type System

## Abstract

Rebis is an S-expression language whose primitive effect is a language-model
call. `->` is an associative composition operator with a two-sided identity;
`<-` reads the same composition from the opposite side; `[]` and `%`
approximate a categorical product and coproduct; `^` is an involutive dagger.
Together these give Rebis the structure of a category, and `src/category.rs`
builds a type system directly on that structure: a declaration `(_ f A B)`
states that a macro `f` is a morphism from object `A` to object `B`, where
`A` and `B` are themselves ordinary Rebis expressions rather than a separate
type grammar. This paper has two purposes. The first is to give category
theory its own proper treatment — the definition of a category, functors,
universal properties, products and coproducts — grounded in standard
mathematical examples, before applying any of it to Rebis. The second is to
show the type system scaling on its own terms: from a single declared pair,
through product-shaped and coproduct-shaped systems, through higher-order
signatures whose domain is itself a function type, to systems combining
two structures at once, at the seam where one's output becomes another's
input, to a binary construct nested to reach a third case — seven
complete, isolated worked systems, building in complexity.
Every category-theoretic claim is stated as mathematics; every Rebis claim
is stated as the language's current behavior, checked against the real
interpreter.

## Table of contents

**Part I — Category Theory**
1. Categories
2. Functors
3. Natural transformations
4. Universal properties: products and coproducts
5. Duality and the opposite category

**Part II — Rebis as a Category**
6. Objects and morphisms in Rebis
7. `->` and `<-`: composition and its opposite
8. `(.)`: the identity morphism
9. `^`: a dagger functor
10. `[]` as a product
11. `%` as a coproduct

**Part III — The Object Model and the Checker**
12. Objects are Rebis expressions
13. Declaring a signature
14. What the checker guarantees
15. Enforcement
16. Scope: what is not built

**Part IV — Scaling Up: Seven Worked Systems**
17. System A — a sequential pipeline (incident triage)
18. System B — a product (an editorial review board)
19. System C — a coproduct (a moderation pipeline)
20. System D — higher-order morphisms (a retry router)
21. System E — combining structures (a deployment pipeline)
22. System F — combining structures (a coproduct of strategies)
23. System G — scaling the coproduct (three cases from two)

**Part V — Context and Reproducibility**
24. Notation
25. Relation to other type disciplines
26. Reproducing the claims in this paper


# Part I — Category Theory

## 1. Categories

A category is one of the most economical structures in mathematics: it
needs only four ingredients, and two laws relating them.

**Definition.** A category `C` consists of:

- a collection of **objects**, written `A`, `B`, `C`, ...;
- for every pair of objects `A`, `B`, a collection of **morphisms** (also
  called arrows) from `A` to `B`, written `f : A → B`;
- for every object `A`, an **identity morphism** `id_A : A → A`;
- a **composition** operation: for morphisms `f : A → B` and `g : B → C`,
  a morphism `g ∘ f : A → C`.

These are required to satisfy two laws:

- **Associativity.** For `f : A → B`, `g : B → C`, `h : C → D`,
  `h ∘ (g ∘ f) = (h ∘ g) ∘ f`. Composing three morphisms gives the same
  result regardless of which adjacent pair is composed first.
- **Identity.** For `f : A → B`, `id_B ∘ f = f` and `f ∘ id_A = f`. Composing
  with an identity morphism, on either side, changes nothing.

That is the entire definition. Nothing here refers to what an object *is* —
a category does not require objects to be sets, or morphisms to be
functions between them. This is deliberate and is the source of category
theory's reach: the same four ingredients and two laws describe wildly
different mathematical worlds.

**Example 1 — Set.** The category `Set` has all sets as objects and all
functions between sets as morphisms. Composition is ordinary function
composition, `(g ∘ f)(x) = g(f(x))`, and the identity morphism on a set `A`
is the identity function, `id_A(x) = x`. Associativity and the identity
laws hold because they hold for ordinary functions.

**Example 2 — Grp.** The category `Grp` has groups as objects and group
homomorphisms — functions that respect the group operation, `φ(xy) =
φ(x)φ(y)` — as morphisms. A group homomorphism's composition with another is
again a homomorphism, and the identity function on a group is always a
homomorphism, so `Grp` is a category for the same structural reason `Set`
is: composition and identity are inherited from the underlying functions,
and the extra condition (respecting the group operation) is preserved by
composition.

**Example 3 — a preorder as a category.** Given a set `X` with a reflexive,
transitive relation `≤`, define a category whose objects are the elements of
`X`, with exactly one morphism `x → y` when `x ≤ y`, and none otherwise.
Reflexivity gives every object its identity morphism (`x ≤ x`); transitivity
gives composition (`x ≤ y` and `y ≤ z` imply `x ≤ z`, which supplies the
composite morphism `x → z`). Associativity and the identity laws hold
automatically, because between any two objects there is *at most one*
morphism, so any two ways of building a morphism `x → z` are forced to be
equal. This example matters because it shows a category can be almost
entirely unlike `Set`: objects need not have any internal structure at all,
and "function" is nowhere in the definition.

**Example 4 — a monoid as a one-object category.** A monoid is a set `M`
with an associative binary operation and an identity element. Define a
category with exactly *one* object, `*`, and one morphism `* → *` for every
element of `M`. Composition of morphisms is the monoid's own operation, and
the identity morphism is the monoid's identity element. Associativity of
composition is exactly the monoid's own associativity law. This example is
the one closest to Rebis's own shape (§7): a category with one object and a
collection of morphisms closed under an associative operation with an
identity is precisely a monoid, dressed in categorical language.

[[FIGURE:43_category_ingredients.svg|The four ingredients — objects, morphisms, identity, composition — and the two laws they must satisfy: associativity, and identity on either side.]]

**Example 5 — Vect.** The category `Vect` has vector spaces (over a fixed
field) as objects and linear maps as morphisms. Composition of two linear
maps is again linear, and the identity function on a vector space is
linear, so `Vect` is a category for the same reason `Grp` is: the extra
condition ("respects the vector-space structure") survives composition and
holds for the identity.

**Example 6 — Top.** The category `Top` has topological spaces as objects
and continuous functions as morphisms. The composite of two continuous
functions is continuous, and the identity function on any space is
continuous — the same pattern a third time, over a third notion of
structure-preservation.

**Example 7 — Rel.** The category `Rel` has sets as objects, but its
morphisms are *relations* rather than functions: a morphism `A → B` in
`Rel` is a subset `R ⊆ A × B`. Composition of relations `R : A → B` and
`S : B → C` is defined by `S ∘ R = {(a, c) | ∃b. (a,b) ∈ R ∧ (b,c) ∈ S}`,
and the identity relation on `A` is `{(a, a) | a ∈ A}`. `Rel` matters here
because it shows that morphisms need not be functions at all for the
category axioms to hold — associativity of relational composition and the
identity laws are both elementary facts about existential quantifiers, not
facts about functions.

Examples 1, 2, 5, and 6 share a pattern worth naming: each is built from
some set-like objects and some structure-preserving functions between them,
and category theorists call this shape a **concrete category**. Examples 3,
4, and 7 are deliberately not of this shape — a preorder's objects carry no
internal structure at all, a monoid's category has only one object, and
`Rel`'s morphisms are not functions — precisely to make the point that
concreteness is not part of the definition in §1, only a common special
case of it.

**Example 8 — a preview.** Part II builds one more category from scratch,
and it is worth flagging here so the examples above are read with it in
mind: take Rebis programs as objects, `->` as the morphism between them,
`(.)` as the identity, and ordinary sequential running as composition.
Nothing about this category is a set-and-function category in Example 1's
sense, and nothing about it is a bare preorder in Example 3's sense either
— a Rebis program carries real internal structure (it is a whole
expression tree), but two different programs can still be related by many
different morphisms, not at most one the way a preorder's objects are.
It sits closest to Example 4's monoid-as-category shape, generalized to
more than one object: `->`'s associativity is exactly Example 4's
associativity law, checked directly against Rebis's own evaluator rather
than assumed, and §7 states precisely how.

**Monomorphisms and epimorphisms.** In `Set`, an injective function and a
surjective function are each characterized by a cancellation property that
makes sense in *any* category, without reference to elements at all. A
morphism `f : A → B` is a **monomorphism** if, for every object `X` and
every pair of morphisms `g, h : X → A`, `f ∘ g = f ∘ h` implies `g = h` —
`f` can be cancelled from the left. Dually, `f` is an **epimorphism** if,
for every `X` and every pair `g, h : B → X`, `g ∘ f = h ∘ f` implies
`g = h` — `f` can be cancelled from the right. In `Set`, the monomorphisms
are exactly the injective functions and the epimorphisms are exactly the
surjective functions, but the definitions themselves mention nothing about
elements, which is what lets them transfer to a category like `Grp` or a
preorder, where "injective" and "surjective" are not otherwise available
vocabulary. An isomorphism (§4) is always both a monomorphism and an
epimorphism, though the converse can fail in categories other than `Set` —
a fact this paper states for completeness and does not need again, since
neither the checker in Part III nor any of Part IV's systems reasons about
cancellation.

## 2. Functors

A category on its own describes one mathematical world. A **functor** is a
structure-preserving map from one category to another — it is to categories
what a homomorphism is to groups, or a continuous map is to topological
spaces.

**Definition.** A functor `F : C → D` assigns:

- to every object `A` of `C`, an object `F(A)` of `D`;
- to every morphism `f : A → B` of `C`, a morphism `F(f) : F(A) → F(B)`
  of `D`;

such that:

- `F(id_A) = id_{F(A)}` for every object `A`;
- `F(g ∘ f) = F(g) ∘ F(f)` for every composable pair `f`, `g`.

A functor satisfying these two conditions is called **covariant** — it
preserves the direction of every arrow. A **contravariant** functor reverses
direction instead: it sends `f : A → B` to a morphism `F(f) : F(B) → F(A)`
in `D`, and the composition law becomes `F(g ∘ f) = F(f) ∘ F(g)` — composing
in the opposite order, to match the reversed arrows.

**Example — the power-set functor.** `P : Set → Set` sends a set `A` to its
power set `P(A)` (the set of all subsets of `A`), and sends a function
`f : A → B` to the function `P(f) : P(A) → P(B)` that takes a subset `S ⊆ A`
to its image `f(S) ⊆ B`. Checking the two functor laws: `P(id_A)` sends
every subset to its own image under the identity, which is itself, so
`P(id_A) = id_{P(A)}`; and taking the image of the image under two
functions in sequence is the same as taking the image under their
composite, so `P(g ∘ f) = P(g) ∘ P(f)`. `P` is covariant.

**Example — a contravariant functor.** Fix a set `Y`, and define
`F : Set → Set` by `F(A) = Set(A, Y)`, the set of all functions from `A` to
`Y`. Given `f : A → B`, define `F(f) : F(B) → F(A)` by
`F(f)(g) = g ∘ f` for `g : B → Y` — "precompose with `f`." Notice the
direction reversal: `f` goes from `A` to `B`, but `F(f)` goes from `F(B)` to
`F(A)`. This functor is contravariant, and it is the mathematical shape
Rebis's own `^` operator has (§9): an operation that reverses every arrow's
direction while acting the identity on objects it does not need to touch is
exactly a contravariant, involutive endofunctor.

[[FIGURE:44_functor.svg|A covariant functor preserves every arrow's direction; a contravariant functor reverses it. Both preserve identity and composition — the two laws that make either one a functor at all.]]

Functors matter here for one reason beyond vocabulary: `^`'s own
characterization in §9 as "a dagger" is a precise categorical claim, not a
figure of speech, and understanding what a contravariant functor is is what
makes that claim checkable rather than merely evocative.

## 3. Natural transformations

Where a functor compares two categories, a **natural transformation**
compares two functors between the *same* pair of categories — it says two
different structure-preserving maps agree, coherently, everywhere.

**Definition.** Given functors `F, G : C → D`, a natural transformation
`η : F ⇒ G` assigns to every object `A` of `C` a morphism
`η_A : F(A) → G(A)` in `D` (called the **component** of `η` at `A`), such
that for every morphism `f : A → B` in `C`, the square commutes:
`G(f) ∘ η_A = η_B ∘ F(f)`.

[[FIGURE:53_natural_transformation.svg|A natural transformation as a commuting square: one component per object, related to every morphism's action by both functors, with no room for an arbitrary per-object choice.]]

Naturality is exactly this
commuting-square condition — it says the component at `A`, followed by
`G`'s action on `f`, is the same morphism as `F`'s action on `f`, followed
by the component at `B`. Without naturality, `η` would be nothing more than
an arbitrary, unrelated family of morphisms, one per object; naturality is
what makes it a single coherent transformation rather than a coincidence
repeated once per object.

**Example.** Fix a set `Y` and consider the double-power-set-style functor
`F(A) = A × Y` (products in `Set`, defined properly in §4) and
`G(A) = Y × A`. The "swap" map `η_A : A × Y → Y × A`, `η_A(a, y) = (y, a)`,
is a natural transformation `F ⇒ G`: for any `f : A → B`, swapping then
mapping `f` on the second coordinate gives the same result as mapping `f`
on the first coordinate then swapping, because the swap does not touch
either coordinate's value, only its position.

Natural transformations are stated here for completeness and because
`std/category.rebis`'s `std-bimap` (§10) is, informally, the componentwise
action a natural transformation between product functors would need — but
Rebis's checker (Part III) does not check naturality as a law; it checks
the narrower, more concrete properties in Parts II and III.

## 4. Universal properties: products and coproducts

The definitions in this section are the ones §10 and §11 hold `[]` and `%`
against, and the honesty of that comparison depends on stating them
precisely.

**Definition — product.** Given objects `A` and `B` in a category `C`, a
**product** of `A` and `B` is an object `A × B` together with two morphisms
`π_1 : A × B → A` and `π_2 : A × B → B` (the **projections**), such that for
every object `X` and every pair of morphisms `f : X → A`, `g : X → B`, there
exists a **unique** morphism `⟨f, g⟩ : X → A × B` making both triangles
commute:

```
        X
       /|\
      / | \
    f/  |  \g
    /  ⟨f,g⟩ \
   v    |    v
   A <--+--> B
      π1   π2
```

`π_1 ∘ ⟨f, g⟩ = f` and `π_2 ∘ ⟨f, g⟩ = g`.

The word **unique** is not decoration; it is the entire content of the
definition. Existence alone would be satisfied by almost anything — the
uniqueness clause is what forces `A × B` to be, up to a canonical
isomorphism, *the* product rather than *a* candidate pairing. Two objects
both satisfying this universal property are always isomorphic, by a short
diagram-chase argument: given two candidates `P` and `P'`, each with its own
projections, the universal property of each supplies a unique morphism to
the other, and composing them must be the identity by the uniqueness clause
applied a second time.

**Example — products in Set.** In `Set`, `A × B` is the ordinary Cartesian
product — ordered pairs `(a, b)` — with `π_1(a, b) = a`, `π_2(a, b) = b`.
Given `f : X → A` and `g : X → B`, the unique mediating morphism is
`⟨f, g⟩(x) = (f(x), g(x))`: it is the only function `X → A × B` whose first
coordinate is `f` and whose second is `g`, because a pair is determined
entirely by its two coordinates.

**Definition — coproduct.** A coproduct is the product's dual: reverse
every arrow in the product diagram. Given `A` and `B`, a coproduct
`A + B` comes with two morphisms `ι_1 : A → A + B` and `ι_2 : B → A + B`
(the **injections**), such that for every object `X` and every pair of
morphisms `f : A → X`, `g : B → X`, there exists a **unique** morphism
`[f, g] : A + B → X` with `[f, g] ∘ ι_1 = f` and `[f, g] ∘ ι_2 = g`:

```
   A --ι1--> A+B <--ι2-- B
    \         |         /
     \       [f,g]     /
     f\       |       /g
       \      v      /
        `---> X <---'
```

**Example — coproducts in Set.** In `Set`, `A + B` is the disjoint union —
every element of `A` and every element of `B`, tagged by which set it came
from, so an element shared by both `A` and `B` still contributes two
distinct elements to `A + B`. `ι_1` and `ι_2` are the two tagging inclusions.
Given `f : A → X` and `g : B → X`, the mediating morphism `[f, g]` applies
`f` to an `A`-tagged element and `g` to a `B`-tagged one — the **case
analysis** that a disjoint union's universal property demands, and exactly
the shape `%`'s own case analysis has (§11).

**Why the dual matters here specifically.** A product's mediating morphism
goes *into* the product, built from morphisms going *out* of it
(projections); a coproduct's mediating morphism goes *out of* the
coproduct, built from morphisms going *into* it (injections). This is what
"exact dual" means in §11's characterization of `%`: not merely "the
opposite feature," but the same universal-property diagram with the arrows
reversed and the words "unique morphism into" replaced by "unique morphism
out of."

[[FIGURE:42_universal_property.svg|The universal property, both directions: the unique mediating morphism ⟨f,g⟩ into a product, beside the unique mediating morphism [f,g] out of a coproduct. Existence is easy; uniqueness is the entire content of the definition.]]

**Initial and terminal objects: the empty cases.** A product asks for a
unique mediating morphism given two other morphisms; asking the same
question with *zero* other morphisms is a meaningful special case, and its
answer has a name. An object `1` is **terminal** if, for every object `X`,
there is a unique morphism `X → 1`. Dually, an object `0` is **initial** if,
for every object `X`, there is a unique morphism `0 → X`.

A terminal object is the product of the empty family of objects — the
universal property in §4 with zero factors reduces exactly to "for every
`X`, a unique morphism `X → 1`," since there are no projections left to
name and nothing left to commute with. An initial object is the dual: the
coproduct of the empty family, "for every `X`, a unique morphism `0 → X`,"
with no injections to name. Products and coproducts, initial and terminal
objects, are all instances of one more general notion — a **limit** (a
product is a limit, a terminal object is the limit of the empty diagram)
and its dual, a **colimit** (a coproduct and an initial object are
colimits) — which this paper does not develop further, because nothing in
Part IV or the checker needs the general theory; products and coproducts
are the only shape of limit and colimit Rebis's own `[]` and `%` approach.

**Example.** In `Set`, any one-element set `{*}` is terminal: given any set
`X`, there is exactly one function `X → {*}`, the one sending every element
of `X` to `*`. The empty set `∅` is initial: there is exactly one function
`∅ → X` for any `X` — the empty function, vacuously unique, since a
function out of the empty set has nothing to specify.

[[FIGURE:45_initial_terminal.svg|The empty cases of the universal property: a terminal object receives a unique morphism from every object; an initial object sends a unique morphism to every object.]]

**Isomorphisms, and why uniqueness is the whole point.** A morphism
`f : A → B` is an **isomorphism** if there exists `g : B → A` with
`g ∘ f = id_A` and `f ∘ g = id_B`. Two objects related by an isomorphism
are considered "the same" for every purpose category theory cares about —
which is precisely what the universal property in §4 buys: any two objects
both satisfying a product's universal property for the same `A` and `B`
are isomorphic, and the isomorphism between them is itself forced to be
unique. The proof is a short diagram chase worth walking through once,
because it is the template for every universal-property uniqueness
argument that follows the same shape:

Suppose `P` (with projections `π_1, π_2`) and `P'` (with projections
`π_1', π_2'`) both satisfy §4's product universal property for `A` and `B`.
Apply `P`'s own universal property to the pair `π_1' : P' → A`,
`π_2' : P' → B` (reading `P'` in the role §4 calls `X`): this supplies a
unique `h : P' → P` with `π_1 ∘ h = π_1'` and `π_2 ∘ h = π_2'`. Symmetrically,
apply `P'`'s universal property to `π_1, π_2` to get a unique
`h' : P → P'` with `π_1' ∘ h' = π_1` and `π_2' ∘ h' = π_2`. Now consider
`h ∘ h' : P → P`: composing the two commuting triangles shows
`π_1 ∘ (h ∘ h') = π_1` and `π_2 ∘ (h ∘ h') = π_2` — but `id_P` also satisfies
exactly those two equations, and `P`'s own universal property says the
morphism satisfying them is *unique*, so `h ∘ h' = id_P`. The same argument
with the roles of `P` and `P'` exchanged gives `h' ∘ h = id_{P'}`. So `h`
is an isomorphism, and it is the unique one making both sets of
projections agree — "the product of `A` and `B`," used throughout this
paper as if it named one specific object, is licensed to do so by exactly
this argument.

[[FIGURE:52_isomorphism_proof.svg|Why any two candidates satisfying a product's universal property are isomorphic: each one's own uniqueness clause, applied to the other's projections, forces the two mediating morphisms to compose to an identity in both directions.]]

## 5. Duality and the opposite category

Every category `C` has an **opposite category** `C^op`: the same objects,
but every morphism reversed — a morphism `f : A → B` in `C` corresponds to
a morphism `f^op : B → A` in `C^op`, and composition is reversed to match:
`f^op ∘ g^op = (g ∘ f)^op`. Every categorical statement has a dual,
obtained by reversing every arrow and swapping the words "into" and "out
of" wherever they refer to a morphism's direction — which is exactly the
mechanical operation that turned §4's product diagram into its coproduct
diagram.

This is not a curiosity. It is the reason a single mathematical framework
proves two facts for the price of one: a product is, by definition, a
coproduct in the opposite category, and any general theorem about products
holds for coproducts automatically, read through `C^op`. Rebis has a
directly analogous operator, `<-` (§7), whose entire specification is "the
same computation, read in the opposite category" — `<-`'s relationship to
`->` is a live instance of the `C`/`C^op` relationship, not a metaphor for
it.


# Part II — Rebis as a Category

## 6. Objects and morphisms in Rebis

Rebis's objects are programs — any expression, or sub-expression, that a
composition operator can route a value into or out of. Its morphisms are
`->`, read as "from whatever a producer answers to whatever its consumer
receives." This section states, one at a time, why this satisfies §1's
definition, then builds the further structure of Parts II and III on top of
it.

## 7. `->` and `<-`: composition and its opposite

`(-> a b)` runs `a`, then runs `b` with `a`'s own top-level answer supplied
as `b`'s input — nothing fired *before* `a`, and nothing `a` fired
internally that did not surface as its final answer. This routing rule is
what makes `->` associative: a three-stage chain `(-> a b c)`, however it is
grouped, hands the final stage exactly the immediately preceding stage's
own answer, and neither grouping can see further back than that — so
`(-> (-> a b) c)` and `(-> a (-> b c))` compute the identical thing.
Associativity here is not an aspiration; it is a direct consequence of what
information crosses each stage boundary.

**A concrete trace.** Consider `(-> (classify report) (triage) (dispatch))`
— §17's own incident-triage chain, three stages, one report flowing
through. Grouped left-first, `(-> (-> (classify report) (triage)) (dispatch))`:
`classify` runs on `report` and answers a severity; `triage` runs with that
severity as its own input and answers a plan; the *inner* composite's own
answer is `triage`'s plan, and nothing about `classify`'s having run
earlier is visible to `dispatch`, because `triage`'s own top-level answer
is the only thing that crossed the boundary into it. `dispatch` then runs
with that plan. Grouped right-first,
`(-> (classify report) (-> (triage) (dispatch)))`: `classify` runs
first, exactly as before, and answers the same severity; the *inner*
composite `(-> (triage) (dispatch))` then receives that severity as its own
input, runs `triage` on it, and feeds `triage`'s answer to `dispatch` —
which is the identical sequence of three stages, each one receiving
exactly the immediately preceding stage's answer and nothing else,
regardless of which pair of parentheses is evaluated first. The two
groupings cannot produce different results because neither one ever had
access to information the other one lacked; the parenthesization is a
choice about *when* to evaluate, never about *what information* is
available at each stage, which is exactly what §1's associativity law
requires and no more.

`<-` is the same composition, argument order swapped: `(<- b a) ≡ (-> a b)`
exactly — the identical computation, with `b` (the consumer) written first
and `a` (the producer) written second. This is `Rebis^op` in the sense of
§5: `<-` is not a second, independent category sitting beside `->`'s; it is
`->`'s own arrows, read from the consumer's side. Every property proven of
`->` transfers to `<-` automatically, through the swap, the same way a
theorem about products transfers to coproducts through `C^op`.

## 8. `(.)`: the identity morphism

`(.)` fires nothing and answers with exactly its own input — `None`
included, never coerced into an empty answer. `(-> a .) ≡ a` and
`(-> . a) ≡ a` hold for every `a`, which is precisely §1's identity law,
verified directly rather than assumed: an identity morphism composed on
either side of any morphism changes nothing about the result.

## 9. `^`: a dagger functor

`^` is an involution over Rebis's own syntax: applying it twice to any
expression returns that expression unchanged, `^(^(E)) = E`, and it
exchanges every `->` for a `<-` (and vice versa) recursively throughout `E`,
while leaving every expression that carries no direction of its own fixed.
Read against §2's definitions, `^` is a contravariant, involutive
endofunctor on Rebis-as-a-category: contravariant because it is exactly the
arrow-reversal §5 describes; involutive because applying it twice is the
identity functor; an endofunctor because its source and target category are
the same one. A category equipped with such a functor is called a **dagger
category** in the literature, and `†` is the standard notation for the
functor's action on a morphism — the notation §21 uses consistently for `^`.

`^` is not part of the *type* grammar Part III builds — it operates on
programs, transforming their structure, not on declared objects — but it is
part of the same categorical picture, and stating it precisely here is what
justifies calling it a dagger rather than merely an operator that happens
to look symmetric.

[[FIGURE:38_composition_and_duals.svg|Associativity, <- as -> read in the opposite category, ^ as an involutive dagger, and (.) as a genuine two-sided identity — the whole structural picture in one figure.]]

## 10. `[]` as a product

`([m] a b)` runs branches `a` and `b`, each against its own snapshot of
whatever the program has produced so far — proven mutually isolated:
neither branch can observe what the other fired, which is the independence
§4's product definition requires of its factors — and then hands both
answers to a mediator `m`.

Compare this against §4's universal property directly. Given a mediator `m`
declared with domain `(A × B)` and codomain `C` — read `m : (A × B) → C` —
the square as a whole behaves as a morphism `(A × B) → C`: it takes
something that could produce an `A` and something that could produce a `B`,
and settles on one `C`. What the checker in Part III actually verifies is
narrower than the full universal property: it checks that each branch's own
answer agrees with the corresponding factor `m`'s domain declares, in
source order — which is the projection half of the picture (`π_1`, `π_2`
implicitly present as "branch one answers `A`, branch two answers `B`") —
but it does not check, and cannot check from the syntax alone, the
uniqueness clause: that `m` is the *only* morphism with this property, or
that every other candidate factors through it uniquely. This paper states
that gap plainly rather than eliding it: `[]` **resembles** a product
closely enough to type-check as one, which is the claim the checker relies
on, and is not the same claim as "`[]` has been proven a categorical
product in the strict sense of §4."

**A concrete trace.** Consider System B's own
`([(editorial-board)] (legal-review draft) (style-review draft)
(fact-review draft))`. Each of the three branches runs against its own
snapshot of the record — `legal-review` cannot see what `style-review`
fired, and neither can see `fact-review`'s — which is precisely the
independence §4's diagram requires between morphisms `f : X → A` and
`g : X → B` before a mediating morphism can even be asked for: the diagram
never supposes `f` and `g` interact. Each branch answers its own declared
object — `Clearance`, `Notes`, `Corrections` — and `editorial-board`
receives all three, in source order, as one call: the product's own
introduction, `⟨f, g⟩`, is not a separate operation Rebis performs, it is
simply what handing three already-independent answers to one mediator
*is*. The check that each factor is correct in position is what stands in
for the universal property's uniqueness clause here: `editorial-board`
does not have to be shown to be the *only* possible morphism out of the
product for the type system to usefully confirm that this particular call
is well-formed.

## 11. `%` as a coproduct

`(% condition when-yes when-no)` is the exact dual of §10, in precisely
§4's and §5's technical sense: reverse the direction, and "into" becomes
"out of." A product's two branches are independent and both run; a
coproduct's two cases are mutually exclusive and only one runs — which is
precisely `%`'s own semantics, with no adjustment needed to make the
analogy hold. Read `when-yes : A → C` and `when-no : B → C` as the two
injections' targets: the universal property a coproduct's mediating
morphism must satisfy is that both cases agree on what they hand to
whatever consumes the result, `[when-yes, when-no] : A + B → C` — and this
is exactly what Part III's checker verifies for `%`: both branches, when
both are declared, must answer the same object (the shared codomain `C`
every case's injection targets) and must consume the same object (the
shared domain each case's own injection is defined over), because which
case actually runs is chosen only at evaluation time, and a caller
downstream is written against the *one* promise `[when-yes, when-no]`
makes, not two different ones depending on which branch happened to fire.

The same honest bound as §10 applies, dualized: this is not a proof that
`%` is a coproduct in the strict sense (no uniqueness check over candidate
morphisms out of `A + B`), only that it type-checks as one closely enough
to catch a real disagreement between its two cases — which is the property
a caller actually needs from it.

**A concrete trace.** Consider System C's own
`(% risk (escalate-to-human risk) (auto-resolve risk))`. Only one of the
two branches ever actually runs, decided by `risk`'s own value — the
mutual exclusivity a coproduct's two injections are dual to, since a
product's two branches instead *both* always run. Whichever branch fires,
its answer must be an `Outcome`: not because the *other* branch also ran
and produced one to compare against (it did not run at all), but because
both branches were independently declared to end there, which is exactly
what lets `moderate`'s own caller treat "the outcome of moderation" as one
settled promise without needing to inspect which path was actually taken.
This is the sense in which `[f, g]`'s uniqueness clause in §4 is
approximated rather than proven here too: nothing checks that
`[escalate-to-human, auto-resolve]` is the *only* morphism honoring both
cases, only that the one written down honors both.

[[FIGURE:39_product_and_coproduct.svg|[] and %, exact duals in Rebis's own syntax: independent branches converging through a mediator's projections, beside two mutually exclusive cases injecting into one shared object.]]


# Part III — The Object Model and the Checker

## 12. Objects are Rebis expressions

A declared type is not a new grammar bolted onto the language; it is an
ordinary Rebis expression, read in a position the interpreter would
otherwise evaluate. Four shapes are recognized, and every declarable type
reduces to one of them, nested arbitrarily:

| Written | Category-theoretic reading | Notation |
|---|---|---|
| A | a plain object — the leaf case | A |
| (-> A B) | the type of a morphism itself, from A to B — a macro passed by name, unapplied, not a value it has produced | A → B |
| (<- B A) | the same object, read through §7's swap | A → B |
| ([Tag] A B) | a Tag-labeled product of factors — §10's structure, reused as a type | Tag<A, B> |
| (* Tag A) | A, marked by Tag — a qualified object | Tag A |

[[FIGURE:37_object_constructors.svg|The four constructors, each shown as the Rebis syntax it is read from beside the shape it produces, with a fully nested declaration underneath.]]

These compose freely, because each is defined recursively in terms of the
others. A declaration is not limited to naming two leaves:

```rebis
(_ route
   (-> Incident ([Escalation] Severity Owner))
   Plan)
```

`route` does not take an `Incident` directly — its domain is itself a
function type (a morphism as an object, §6): `route` takes a *worker*, one
that turns an `Incident` into an `Escalation`-tagged pair of `Severity` and
`Owner`. Two objects are equal only when their entire nested shape agrees:
`([Escalation] Severity Owner)` and `([Bundle] Severity Owner)` are
different objects even though their factors agree, exactly as two
differently spelled leaves would be — a tag is part of the type, not
decoration on it.

**A fully nested worked example.** Every constructor inside every other
one, twice over, in one declaration:

```rebis
(_ arbitrate
   ([Panel]
     (-> Evidence (* PeerReviewed ([Finding] Claim Confidence)))
     (-> Evidence (* PeerReviewed ([Finding] Claim Confidence)))
     (* Certified ([Verdict] Ruling Rationale)))
   (* Notarized ([Receipt] Signature Timestamp)))
```

In notation: `arbitrate : Panel⟨(Evidence → PeerReviewed
Finding⟨Claim, Confidence⟩), (Evidence → PeerReviewed
Finding⟨Claim, Confidence⟩), Certified Verdict⟨Ruling, Rationale⟩⟩ →
Notarized Receipt⟨Signature, Timestamp⟩`.

`arbitrate`'s domain is a `Panel`-tagged product of three factors: two
identical *morphisms* — reviewer workers, passed bare, by name, unapplied —
from `Evidence` to a `PeerReviewed`-tagged `Finding` pair, and one
already-produced `Certified`-tagged `Verdict` pair. Calling it correctly
means passing the two reviewer macros by name and calling the third:

```rebis
([(arbitrate)] review review (pre-certify evidence))
```

`[(arbitrate)]`, not `[arbitrate]`: a bare symbol mediator is always a free,
deterministic judge and never dispatches to a macro at all, so a mediator
that actually synthesizes an answer — rather than choosing unchanged
between its branches — is written as a call.

Changing the *second* reviewer's own declared answer three levels down —
`Confidence` to `Certainty` — is caught at exactly the one factor that
disagrees, buried inside a morphism-type inside a tagged object inside the
declared domain's own product. The check is structural equality over the
whole nested value, not a heuristic over its surface, which is what makes a
signature this deep worth writing at all: nothing about a declaration being
large hides the one leaf that does not match.

**Reading a signature aloud, mechanically.** Because an object is read
recursively from the same four shapes in §12's table, decoding one is a
mechanical procedure with no ambiguity at any step: look at the outermost
form; if it is a bare name, stop, that is a leaf; if it is `(-> D C)`,
recurse into `D` and `C` and read the result as "a morphism from ⟨D⟩ to
⟨C⟩"; if it is `([Tag] F1 F2 ...)`, recurse into each factor and read the
result as "a `Tag`-labeled product of ⟨F1⟩, ⟨F2⟩, ..."; if it is
`(* Tag A)`, recurse into `A` and read the result as "⟨A⟩, marked `Tag`."
Applying this to `arbitrate`'s own domain, one factor at a time: the first
factor, `(-> Evidence (* PeerReviewed ([Finding] Claim Confidence)))`, is a
morphism form, so it reads as "a morphism from `Evidence` to ⟨the rest⟩";
the rest is a tagged form, so it reads as "⟨the inner part⟩, marked
`PeerReviewed`"; the inner part is a product form, so it reads as "a
`Finding`-labeled product of `Claim` and `Confidence`." Concatenating the
three: "a morphism from `Evidence` to a `PeerReviewed`-marked
`Finding`-labeled product of `Claim` and `Confidence`" — exactly the
notation-column reading given above, produced by four mechanical steps
with no step that requires guessing which of the four shapes applies,
because the four shapes are syntactically disjoint: a bare name, an
arrow, a tagged product, and a qualified object are written with four
different leading marks, and none of the four can be mistaken for another.

[[FIGURE:47_reading_procedure.svg|The reading procedure as a flowchart: look at the outermost shape, and recurse into exactly one of four disjoint cases. Applied recursively, this is the entire procedure for reading a declared object.]]

**A second worked example: a tag inside a tag.** `arbitrate`'s domain
nested a product inside a tag inside a morphism; a signature can equally
nest a tag inside a tag, when a value carries two independent
qualifications at once rather than one:

```rebis
(_ certify-translation
   (* Reviewed (* MachineDrafted Document))
   (* Certified (* HumanVerified Document)))
```

`certify-translation`'s domain is `Document`, marked `MachineDrafted`, and
that whole marked object is *itself* marked `Reviewed` — two qualifications
stacked, read from the inside out: "a `Document`, machine-drafted,
reviewed." Its codomain stacks two different qualifications the same way:
"a `Document`, human-verified, certified." The object
`(* Reviewed (* MachineDrafted Document))` and the object
`(* Reviewed Document)` are different objects even though both are tagged
`Reviewed` at the outermost level, because equality is checked over the
*entire* nested value — dropping the inner `MachineDrafted` tag is exactly
as real a change to the type as changing the outer one, and the checker
draws no distinction between "the outermost qualification changed" and
"a qualification three layers down changed": both are simply two objects
that no longer match.

## 13. Declaring a signature

`(_ f A B)` declares `f : A → B`. `_` is reserved the same way any other
structural head is — a program may not define or bind a macro named `_` —
and a declaration left inside a program that passes its own check is inert
at run time: it fires nothing, costs nothing, and reports nothing beyond
the check itself. Deleting every `_` declaration from a program that
already type-checks changes nothing about what that program does; the
declarations are a promise checked once, ahead of time, not a runtime
mechanism the program depends on.

A fourth operand is permitted: `(_ f A B MAX)`, where `MAX` is a bare
unsigned integer, declares a character ceiling on `f`'s own answer,
orthogonal to its categorical shape — a resource constraint on the
implementation, not a fact about `f`'s type. Unlike the shape check, a
length ceiling cannot be verified ahead of time (an answer's length is not
knowable before the answer exists), so it is checked once an answer has
actually been produced: within budget, nothing changes; over budget, the
answer is treated as declined rather than truncated, because inventing a
shortened form of a model's own words at an arbitrary character boundary is
exactly the kind of manufactured answer this system otherwise refuses to
produce.

## 14. What the checker guarantees

[[FIGURE:40_checker_architecture.svg|Two passes over a program — first building a table of every declared signature, then checking every composition against it — followed by the one gate: a program refuses to run on any diagnostic, and costs an untyped program nothing.]]

Four shapes are checked against the table of declared signatures:

1. **Sequential composition**, `(-> a b)` (and `(<- b a)`, read through
   §7's swap): the object `a` answers with must equal the object `b`
   consumes.
2. **Product composition**, `[]` (§10): each branch's own answer is checked
   against the corresponding factor of the mediator's declared domain, in
   source order. A mediator declared over a different arity than it was
   actually given branches is reported before any branch's own type is
   examined. The square as a whole also carries a type of its own for
   whatever composes it further: a declared mediator's codomain is exactly
   what leaves the square, so a `->` placed immediately after a `[]` is
   checked against what the mediator actually promised, the same as any
   other two composed stages.
3. **Coproduct case analysis**, `%` (§11): the two branches are checked
   against *each other* — both codomains must agree (what every case
   answers, since only one of them ever runs) and both domains must agree
   (what every case consumes) — rather than against a declaration attached
   to `%` itself, because there is no mediator here to declare a domain
   against, only two cases that must make the same promise.
4. **A definition against its own promise.** Given `(_ f A B)` and its
   definition, if the definition's own body has a knowable type, that
   type's codomain must actually be `B`: a macro declared to answer
   `Verdict` whose body composes through to something structurally
   `Report`-shaped is caught at its own definition, the same way a bad call
   site is — a definition that cannot deliver what it declared is exactly
   as real a mismatch as a call that violates someone else's declaration.

One further rule governs all four: a composition's domain is its first
stage's, and its codomain is its last stage's, so when the *last* stage of
a chain is undeclared, the whole chain's type is genuinely unknown — never
silently taken to be whatever an earlier, declared stage happened to
answer. A macro that routes its real answer through one undeclared wrapper
— an effort rung, a logging step, any macro nobody has written a signature
for — has a codomain this checker cannot see, and it is reported that way:
as unknown, not as a violation of a promise the undeclared wrapper never
had the chance to keep or break. The identity, `(.)`, composes with
anything on either side without itself needing a declaration, exactly as
§8's law states; and a bare reference to a declared macro's own name — not
calling it — types as that macro's own signature, read as a morphism-typed
object, because a bare reference has not run and has not yet answered with
anything.

## 15. Enforcement

The check is not merely offered; it runs automatically before any program
that opts into it is allowed to execute at all, and a violation refuses the
run outright — zero firings, no partial answer — rather than reporting the
mismatch alongside whatever the program managed to produce before the
checker was consulted.

```rebis
(
  (_ classify Incident Severity)
  (_ triage    Severity Plan)
  (~ classify (report) (-> report "What severity is this?"))
  (~ triage (severity) (-> severity "What is the response plan?"))
  (-> (classify "disk full on db-3") (triage "...")))
```

If `triage`'s declared domain disagreed with `classify`'s declared
codomain, running this program refuses outright, before the first prompt
ever reaches a model: zero firings, no output, one diagnostic naming both
sides of the disagreement.

A program with no `_` declarations at all is checked just as automatically
— finds nothing, costs nothing beyond a pure structural read with no model
call of its own — and runs exactly as an untyped program does. The
enforcement is real, but it is not a tax on the language's ordinary,
untyped use.

## 16. Scope: what is not built

- **No unification, no type variables, no generics.** Composition is
  checked by structural equality over a fully concrete object. A
  polymorphic macro — one usable at more than one type — is declared once
  per concrete instantiation it is actually used at, or left undeclared and
  unchecked; there is no notation for "for every object `A`" inside a
  declaration.
- **No inference.** An expression's type is read structurally from a
  declaration or not at all; nothing here guesses a type for an undeclared
  name from how it happens to be used.
- **`[]`'s mediator, not `Square` generally, is what is extended.** A
  symbol mediator with no declaration stays a free, deterministic judge,
  entirely untouched by any of this.
- **No attempt to type `$`, `?`, or `!`.** `%` has its own object-level
  treatment (§11); `$`'s own algebraic structure and `?`/`!`'s memory
  semantics stay outside this checker's scope — a caller can still declare
  a signature for a macro built from either, and the reasoning is over the
  macro's boundary, not over what happens inside it.

Each of these is a decision about what a concrete case actually needs, not
an oversight: a richer type theory could in principle support unification
or generics, but nothing in Part IV's seven systems has needed either yet,
and building the machinery ahead of a genuine need is exactly the kind of
premature generality this language's own design otherwise declines.

[[FIGURE:48_correspondence_summary.svg|The complete correspondence: every concept developed in Parts I through III, matched to the Rebis operator or syntax that realizes it, with the section where each is developed.]]

Parts I through III have been theory and machinery; Part IV puts both to
work, in seven complete systems of increasing structural complexity.


# Part IV — Scaling Up: Seven Worked Systems

The seven systems in this Part are ordered by which categorical structure
each one exercises, not by size: System A uses only sequential
composition, System B introduces the product, System C introduces the
coproduct, System D introduces a higher-order signature whose domain is
itself a function type, Systems E and F each combine two of the preceding
structures into one pipeline, at the seam where one structure's output
becomes another's input, and System G shows the same coproduct rule
applied twice, nested, to reach three cases from a construct that is only
ever binary. Each is a complete, runnable Rebis program in its own right —
parser-checked as part of this paper's own build, the same way every other
listing in it is — not a fragment isolating one line of syntax.

[[FIGURE:50_seven_systems_overview.svg|Seven systems, seven categorical shapes: four base structures, two combinations of them, and one depth extension — the whole of Part IV at a glance, before working through each one in full.]]

## 17. System A — a sequential pipeline: incident triage

The simplest categorical shape a type system can check is a straight
chain: an object flows through a sequence of morphisms, each one's
codomain matching the next one's domain.

```rebis
(
  (_ classify Report Severity)
  (_ triage Severity Plan)
  (_ dispatch Plan Assignment)

  (~ classify (report)
    '(-> ,report
         "Read the report above. Classify its severity as exactly one 
          word: CRITICAL, HIGH, MEDIUM, or LOW."))

  (~ triage (severity)
    '(-> ,severity
         "Given this severity, name the response plan: who is paged, 
          what the first action is, and the time budget before 
          escalation."))

  (~ dispatch (plan)
    '(-> ,plan
         "Turn this plan into one assignment: a named owner, a first 
          concrete action, and a deadline."))

  (~ triage-incident (report)
    '(-> (classify ,report) (triage) (dispatch)))
)
```

Three objects — `Report`, `Severity`, `Plan`, `Assignment` — and three
declared morphisms chain them: `classify : Report → Severity`,
`triage : Severity → Plan`, `dispatch : Plan → Assignment`. `triage-incident`
composes all three directly; its own type, `Report → Assignment`, is not
declared but is exactly what the chain's first domain and last codomain
already fix, and if it *were* declared, the checker would verify the body
delivers precisely that (§14, item 4).

Breaking the chain — declaring `dispatch`'s domain as `Directive` rather
than `Plan` — is caught at the one boundary that disagrees: `triage`
answers `Plan`, `dispatch` consumes `Directive`, and the two composed
stages do not name the same object. Nothing about the rest of the chain
needs to be examined to find it; the mismatch is local to the one boundary
where it actually occurs, which is the property associativity (§7) gives a
category for free — a chain's correctness decomposes into checking each
adjacent pair once, never the whole chain's history at once.

## 18. System B — a product: an editorial review board

A product-shaped system converges *independent* branches through one
mediator — §10's structure, applied to a domain where the independence is
the entire point: three reviewers must not see each other's drafts before a
decision is made.

```rebis
(
  (_ legal-review Manuscript Clearance)
  (_ style-review Manuscript Notes)
  (_ fact-review Manuscript Corrections)
  (_ editorial-board ([Board] Clearance Notes Corrections) Decision)

  (~ legal-review (draft)
    '(-> ,draft
         "Read for legal exposure only. Report CLEARED or the specific 
          liability concern."))

  (~ style-review (draft)
    '(-> ,draft
         "Read for house style only. Report the changes needed, or NONE."))

  (~ fact-review (draft)
    '(-> ,draft
         "Read for factual accuracy only. Report each claim that needs a 
          source, or NONE."))

  (~ editorial-board (findings)
    '(-> ,findings
         "Given the legal clearance, the style notes, and the fact-check 
          findings above, decide: PUBLISH, REVISE, or REJECT — and one 
          sentence why."))

  (~ decide (draft)
    '([(editorial-board)]
      (legal-review ,draft) (style-review ,draft) (fact-review ,draft)))
)
```

`editorial-board`'s domain is a `Board`-tagged product of exactly three
factors, in the order the three branches supply them: `Clearance`,
`Notes`, `Corrections`. `decide` calls all three reviewers on the *same*
draft, each reading its own snapshot in isolation — the legal reviewer
never sees the style notes, the fact-checker never sees the legal
concern — and hands all three answers to `editorial-board` as one call.

Swapping two reviewers' positions — passing `(fact-review draft)` before
`(style-review draft)` — is caught immediately as a factor mismatch: the
second branch now answers `Corrections` where the mediator's domain
declares `Notes` at that position, even though every individual reviewer's
own signature is unchanged. This is the practical weight of §10's "in
source order": a product's factors are positional, and the type system
enforces the position, not merely the presence, of each one.

Adding a fourth reviewer without updating `editorial-board`'s own
declaration is caught as an arity mismatch — a product declared over three
factors given four branches — reported before any branch's own answer is
even examined, because there is no candidate factor to check a fourth
branch against.

## 19. System C — a coproduct: a moderation pipeline

A coproduct-shaped system is the dual of System B: instead of converging
independent branches, it commits to exactly one of two mutually exclusive
cases, and both cases must honor the same promise to whatever reads the
result next.

```rebis
(
  (_ screen Post Signal)
  (_ auto-resolve Signal Outcome)
  (_ escalate-to-human Signal Outcome)
  (_ moderate Post Outcome)

  (~ screen (post)
    '(-> ,post
         "Score this post's policy risk. Answer with only the digit 1 
          for clearly violating, or 0 for anything else, including 
          borderline cases."))

  (~ auto-resolve (signal)
    '(-> ,signal
         "The automated screen found no clear violation. Write the 
          OUTCOME: PUBLISHED, and nothing else."))

  (~ escalate-to-human (signal)
    '(-> ,signal
         "The automated screen flagged a clear violation. Write the 
          OUTCOME: QUEUED FOR REVIEW, and the one sentence a human 
          reviewer needs to start from."))

  (~ moderate (post)
    '(= risk (screen ,post)
        (% risk
           (escalate-to-human risk)
           (auto-resolve risk))))
)
```

Both `auto-resolve` and `escalate-to-human` are declared `Signal →
Outcome` — the shared codomain every reader of `moderate`'s result is
written against, regardless of which branch actually ran. This is exactly
§11's requirement: `moderate`'s own caller does not know, and must not need
to know, which of the two cases fired, only that whichever one did
answered with an `Outcome`.

Declaring `escalate-to-human`'s codomain as `ReviewTicket` instead of
`Outcome` — a real, easy mistake, since a human-escalation path often *is*
shaped differently in a first draft — is caught as a coproduct disagreement:
the two cases of `moderate`'s own `%` no longer answer the same object, and
the diagnostic names both objects and which branch produces which, exactly
the shape §14 item 3 describes. The mismatch is caught at `moderate`'s own
definition, before anything downstream that reads its result has a chance
to be handed a `ReviewTicket` where it expected an `Outcome`.

## 20. System D — higher-order morphisms: a retry router

The systems so far declare domains and codomains that are plain objects.
Rebis's object grammar (§12) also reads `(-> A B)` as a domain or codomain
in its own right — the type of a morphism, passed as a value rather than
called — and a system that genuinely needs this is one whose behavior is
parameterized by *which strategy* to use, not merely by which data to
process.

```rebis
(
  (_ attempt Task Result)
  (_ recover-with-backoff (-> Task Result) Task)
  (_ recover-with-fallback (-> Task Result) Task)
  (_ run-with-recovery (-> (-> Task Result) Task) Result)

  (~ attempt (task)
    '(-> ,task
         "Attempt this task exactly as given. Report SUCCEEDED with the 
          result, or FAILED with the reason."))

  (~ recover-with-backoff (worker)
    '(-> ,worker
         "The attempt above failed. Wait, then produce the SAME task, 
          unchanged, ready to attempt again."))

  (~ recover-with-fallback (worker)
    '(-> ,worker
         "The attempt above failed twice. Produce a reduced-scope 
          version of the task that trades completeness for a higher 
          chance of succeeding."))

  (~ run-with-recovery (recovery)
    '(-> ,recovery
         (l-do "Run attempt on the current task. If it fails, call the 
                given recovery strategy on it to produce the next task, 
                and try again, up to three times.")))

  (~ run (task)
    '(run-with-recovery recover-with-backoff task))
)
```

`run-with-recovery`'s domain is `(-> (-> Task Result) Task)` — a morphism
whose *own* domain is itself a morphism type: it takes a recovery
*strategy*, which is itself a function from a failed worker to a retried
`Task`, and answers a `Result`. `recover-with-backoff` and
`recover-with-fallback` are both declared `(-> Task Result) → Task` — each
is a valid strategy, interchangeable at `run-with-recovery`'s call site
precisely because they share that one signature — and `run` picks
`recover-with-backoff` by name, passing the *macro itself*, unapplied, as
the value: a bare reference to a declared macro types as that macro's own
signature (§14's closing point), which is what makes `recover-with-backoff`
a legal value in a domain position that declares a function type, rather
than something that must first be called.

Passing `attempt` itself where `run-with-recovery` expects a recovery
strategy — an easy mistake, since both are plausible-sounding "task
handlers" — is caught as a mismatch between morphism types: `attempt` is
declared `Task → Result`, but the domain position declares
`(-> Task Result) → Task`, a strategy that itself *consumes* something
already shaped like `attempt`'s own signature and *produces* a `Task`, not
a `Result`. The two arrow types disagree at exactly the depth the mistake
was made, structurally, the same way §12's hypercomplex example is caught
three levels down.

## 21. System E — combining structures: a deployment pipeline

The four systems so far — A through D — each isolate one categorical
structure. A real pipeline usually needs more than one at once, and the
interesting question is what happens at the *seam* between two
structures — where a product's codomain becomes a coproduct's domain.

[[FIGURE:46_combining_structures.svg|Two structures, one seam: a product's mediator settles on one object, which becomes the shared domain both cases of a coproduct are declared to consume.]]

```rebis
(
  (_ unit-tests Build Signal)
  (_ integration-tests Build Signal)
  (_ smoke-tests Build Signal)
  (_ test-report ([Suite] Signal Signal Signal) Verdict)
  (_ deploy Verdict Outcome)
  (_ rollback Verdict Outcome)

  (~ unit-tests (build)
    '(-> ,build "Run the unit suite against this build. Report PASS or the first failing test."))
  (~ integration-tests (build)
    '(-> ,build "Run the integration suite. Report PASS or the first failing scenario."))
  (~ smoke-tests (build)
    '(-> ,build "Run the smoke suite against a staging deploy. Report PASS or what broke."))

  (~ test-report (results)
    '(-> ,results "Given the three suite results above, decide READY or BLOCKED, and one line why."))

  (~ deploy (verdict)
    '(-> ,verdict "Promote this build to production. Report the release tag."))
  (~ rollback (verdict)
    '(-> ,verdict "Do not promote. Report which suite blocked it and who it is assigned to."))

  (~ ship (build)
    '(= verdict
        ([(test-report)]
         (unit-tests ,build) (integration-tests ,build) (smoke-tests ,build))
        (% verdict (deploy verdict) (rollback verdict))))
)
```

`test-report`'s domain is a `Suite`-tagged product of three `Signal`
factors — System B's structure, unchanged. Its codomain, `Verdict`, is
exactly the object both `deploy` and `rollback` are declared to consume —
System C's structure, unchanged — so the product's output *is* the
coproduct's input, and `ship` composes both structures through the one
shared object at the seam.

The seam is also where a new class of mistake becomes possible that
neither System B nor System C could exhibit alone: declaring `rollback`'s
domain as `Signal` instead of `Verdict` — plausible, since `rollback` also
reads suite signals in its own prompt text — is caught not as a product
mismatch (all three suites still answer their declared `Signal`) and not
as an isolated coproduct mismatch either, but as a disagreement between
`deploy` and `rollback`'s own two cases: one consumes `Verdict`, the other
`Signal`, and `%`'s two branches no longer agree on what they each
consume, exactly where the two structures actually meet.

## 22. System F — combining structures: a coproduct of strategies

System D showed a morphism passed as a value where a signature declares a
function type. Combining that with a coproduct — the case actually
selected is itself one of several interchangeable *strategies*, chosen at
run time rather than fixed at the call site — is what a genuinely adaptive
system needs, and it type-checks because a bare reference to a declared
macro types as that macro's own signature (§14's closing point), the same
fact System D's own `run` relies on.

```rebis
(
  (_ recover-with-backoff (-> Task Result) Task)
  (_ recover-with-fallback (-> Task Result) Task)
  (_ run-with-recovery (-> (-> Task Result) Task) Result)
  (_ attempt Task Result)
  (_ is-flaky Task Signal)

  (~ is-flaky (task)
    '(-> ,task
         "Has this task failed for a transient reason before — a timeout, 
          a lock, a busy resource — as opposed to a defect in the task 
          itself? Answer 1 or 0."))

  (~ choose-recovery (task)
    '(= flaky (is-flaky ,task)
        (% flaky recover-with-backoff recover-with-fallback)))

  (~ run (task)
    '(run-with-recovery (choose-recovery ,task) ,task))
)
```

`choose-recovery`'s two branches are bare references, not calls — neither
`recover-with-backoff` nor `recover-with-fallback` is *applied* here, each
is passed as the value it names — so each branch types as that macro's own
signature read as a morphism object (§14's closing point again): both are
`(-> Task Result) → Task`, structurally identical, and `%`'s coproduct
check (§11, §14 item 3) confirms the two cases agree without needing
either strategy to actually run. `run-with-recovery`'s own declared domain,
`(-> (-> Task Result) Task)`, is exactly the shape either branch of
`choose-recovery` can supply, so the two structures compose cleanly at
that seam.

Introducing a third candidate, `recover-by-escalating-to-human`, declared
`(-> Task Result) → Ticket` rather than `→ Task` — a plausible design, since
escalating to a person is a genuinely different kind of recovery than
retrying automatically — and swapping it into `choose-recovery` in place of
one of the two existing branches is caught exactly the way System C's
moderation pipeline catches a codomain disagreement between two cases:
`recover-with-backoff` still answers (as a value) the morphism type ending
in `Task`, `recover-by-escalating-to-human` answers one ending in
`Ticket`, and the two branches of `choose-recovery` no longer name the same
object — reported before `run-with-recovery` is ever reached, at the
definition where the two candidate strategies were declared interchangeable
and, structurally, are not.

## 23. System G — scaling the coproduct: three cases from two

`%` is binary — exactly two cases, no more — and a decision that genuinely
needs three or more outcomes is built the ordinary way any binary
coproduct scales to a larger one: by nesting. This is not a workaround the
checker merely tolerates; it is the same construction category theory
itself uses to build an `n`-ary coproduct from repeated binary ones, and
Rebis's checker verifies each nesting level exactly the way it verifies
any other `%`, with no special case for depth.

```rebis
(
  (_ is-critical Incident Signal)
  (_ is-at-least-moderate Incident Signal)
  (_ page-immediately Incident Plan)
  (_ schedule-response Incident Plan)
  (_ file-for-later Incident Plan)

  (~ is-critical (incident)
    '(-> ,incident "Answer 1 if this incident is critical, 0 otherwise."))
  (~ is-at-least-moderate (incident)
    '(-> ,incident "Answer 1 if at least moderate severity, 0 if low."))

  (~ page-immediately (incident)
    '(-> ,incident "Page on-call now. Report who was paged and when."))
  (~ schedule-response (incident)
    '(-> ,incident "Schedule a response within four hours. Report the owner and deadline."))
  (~ file-for-later (incident)
    '(-> ,incident "File this for the weekly review. Report the ticket number."))

  (~ triage (incident)
    '(% (is-critical ,incident)
        (page-immediately ,incident)
        (% (is-at-least-moderate ,incident)
           (schedule-response ,incident)
           (file-for-later ,incident))))
)
```

`triage`'s outer `%` has two branches: `page-immediately` on one side, and
an entire *nested* `%` on the other. The checker's coproduct rule (§11,
§14 item 3) is applied twice, once at each level, and each application is
ordinary: the *inner* `%`'s own two branches, `schedule-response` and
`file-for-later`, must agree — both are declared `Incident → Plan`, so they
do — which gives the inner `%` itself an inferred type of `Incident →
Plan`, exactly as if it were a single declared macro. The *outer* `%` then
compares `page-immediately`'s type against the inner `%`'s own inferred
type, the same comparison it would make between any two ordinary branches.
Three leaves, two coproduct checks, no third construct — `n` cases need
`n - 1` nested `%` forms and exactly that many applications of the one
rule already stated in §11. This is the same move Example 4 makes in the
other direction: a monoid's binary operation extends to combine any finite
sequence of elements by repeated pairwise application, never needing a
dedicated `n`-ary operation of its own. `%`'s binary case scales to three
outcomes, five, or fifty the identical way — by nesting, not by a new
primitive — which is the sense in which "the checker verifies each nesting
level exactly the way it verifies any other `%`" is not merely a
convenience of this particular implementation, but a direct consequence
of what an associative binary operation already gives for free.

Changing `file-for-later`'s declared codomain to `Ticket` is caught at the
*inner* level, independent of the outer one entirely: the inner `%`'s two
branches, `schedule-response : Incident → Plan` and `file-for-later :
Incident → Ticket`, disagree, and the diagnostic names that disagreement
before the outer `%` is ever reached — because the inner `%` is checked as
its own complete coproduct, not merely as a piece of the outer one's own
larger structure. Depth changes nothing about which rule applies.

[[FIGURE:49_nested_coproduct.svg|A three-way decision built from two nested binary coproducts: every leaf, at every depth, is still required to answer the one shared object — the same rule applied twice, not a third construct.]]


# Part V — Context and Reproducibility

## 24. Notation

Rebis's own grammar is deliberately, entirely ASCII. This paper's own
notation departs from that on purpose — a mathematical claim is
communicated as mathematics, not as a request to be typed back into a
program — and the correspondence is fixed:

| Rebis source | Notation | Read as |
|---|---|---|
| (-> A B) | A -> B | the type of a morphism from A to B |
| (<- B A) | A -> B | the same object, <-'s dual spelling |
| ([Tag] A B) | Tag<A, B> | a Tag-labeled categorical product |
| (* Tag A) | Tag A | A under a unary type-level marker |
| ^ | (dagger) | not an Object constructor; operates on programs, not declared types |

Every diagnostic this checker reports follows one shape — what was
expected, what was actually found, and a one-line hint naming the fix —
rather than a flat sentence:

```
type mismatch in `->`: expected `Report` (what the next stage consumes),
found `Verdict` (what the producer answers) — hint: the two sides of a
composition must name the same object; declare a matching signature, or
route through a stage that converts one into the other
```

## 25. Relation to other type disciplines

Rebis's checker sits closest to a **nominal, structural type system with no
inference** — closer to a typed record calculus than to Hindley-Milner,
since there is no unification and no principal-type inference, and closer
to a contract system than to a dependent type theory, since a declaration
is a promise about shape, not a proof carried through evaluation. What
distinguishes it operationally is where the type language comes from:
there is no separate grammar for types, parsed by different code, living
beside the language's own expression grammar the way a type-declaration
file lives beside an implementation file in some other languages. An
object is read by reinterpreting the same expression a `->`/`[]`/`*`-headed
sub-program already parses to, in a position the interpreter is not asked
to run it. The type language is exactly as powerful, and exactly as
constrained, as the fragment of Rebis's own expression grammar this
reading recognizes.

[[FIGURE:51_comparison.svg|Four disciplines, one question each: what is checked, when, and what counts as "the same type" — Hindley-Milner inference, nominal subtyping, design-by-contract, and Rebis's own narrower structural check.]]

Three further comparisons are worth stating precisely, because each
clarifies a boundary this paper has otherwise had to state as a bare
negative in §16.

**Against Hindley-Milner-style inference.** A Hindley-Milner system infers
a *principal* type for an unannotated expression by generating and solving
a system of unification constraints, and generalizes an inferred type over
any variable not constrained by its context — which is exactly the
machinery §16 declines to build. Rebis's checker never generates a
constraint and never solves one; every object it ever reasons about was
written down by a caller, in full, as an ordinary expression. The
difference is not merely "less inference" — it is a difference in what
question is even being asked. Hindley-Milner answers "what is the most
general type this expression *could* have, given how it is used?" Rebis's
checker answers only "does this expression's declared type agree with
what it is composed against?" — a strictly narrower, strictly cheaper
question, asked only of code that opted in.

**Against nominal subtyping.** A system with nominal subtyping (as in Java
or C#) allows a value of a declared subtype to flow anywhere its declared
supertype is expected, and the compiler tracks a subtyping *hierarchy*
between named types. Rebis's object equality (§12, §14) has no hierarchy
at all: two objects agree only when their entire nested structure is
identical, with no notion of "close enough" or "more specific." This is
closer to the *structural* end of the structural-versus-nominal spectrum
in one sense (equality is checked over shape, recursively) and closer to
the nominal end in another (a `Tag` is part of the shape being compared,
so two objects with identical factors but different tags are as unequal
as two objects with nothing in common) — which is why §23's own summary
calls it a nominal, structural system rather than placing it cleanly on
one side of that usual divide.

**Against design-by-contract.** A contract system (Eiffel's preconditions
and postconditions, or a language's own `requires`/`ensures` annotations)
checks a predicate about an implementation's actual runtime behavior,
often only on the executions a test suite happens to exercise. A `(_ f A
B)` declaration checks something narrower and, unlike a contract, checks
it *before* any execution at all: not "does `f` behave correctly," but
"does `f`'s declared shape agree with how it is composed" — a purely
structural question with no runtime component, except for the one
explicitly runtime-checked exception §13 already names, the character
budget, which is deliberately kept separate from the shape check for
exactly this reason.

## 26. Reproducing the claims in this paper

Every categorical claim in Part I is standard — stated the way any
category theory text states it, checkable against any of the usual
references. Every Rebis claim in Parts II through IV is checked directly
against the real interpreter, not asserted from reading source:

- `->`'s associativity and `(.)`'s identity laws are proven properties of
  the real evaluator, exercised directly rather than assumed.
- The product check (§10, §14 item 2) verifies branch-by-branch agreement
  in source order, arity before factor, exactly as System B's editorial
  board demonstrates: swapping two reviewers is caught as a factor
  mismatch, and an unregistered fourth reviewer is caught as an arity
  mismatch, before any branch's own answer is examined.
- The coproduct check (§11, §14 item 3) verifies agreement between two
  branches on both what they consume and what they answer, exactly as
  System C's moderation pipeline demonstrates: declaring one case's
  codomain differently from its sibling's is caught at the definition,
  naming both disagreeing objects.
- The higher-order signature check (§12, §20) verifies structural equality
  through an arrow nested inside a domain, exactly as System D's retry
  router demonstrates: passing a plain `Task → Result` worker where a
  `(-> Task Result) → Task` strategy is declared is caught at the depth
  the mistake was actually made.
- Composing two structures at one seam (§21, §22) is checked the same way
  as either structure alone, exactly at the boundary where they meet:
  System E's mismatch is caught as a coproduct disagreement between
  `deploy` and `rollback`, not as a product mismatch among the three test
  suites; System F's mismatch is caught as a coproduct disagreement
  between two candidate *strategies*, each itself a higher-order value.
- Nesting the coproduct check (§23) is checked identically at every depth:
  System G's inner `%` is a complete coproduct in its own right, and a
  mismatch introduced at that depth is caught there, independent of
  whatever the outer `%` goes on to do with the inner one's — by then
  correctly inferred — combined type.
- Every listing in this paper — every system in Part IV — is parsed by the
  same checker a caller would run on it, as part of this paper's own
  build, so a listing here that failed to parse would fail the
  repository's own build, not merely this prose.

## Conclusion

A category needs four ingredients and two laws; Rebis's own `->` supplies
all four, `<-` reads them from the opposite side, `^` is a dagger over
them, and `[]`/`%` approximate the two shapes — products and coproducts —
that give the theory its practical teeth. None of this is metaphorical:
every claim in Part II is a direct instance of a definition stated
precisely in Part I, and every worked system in Part IV is a complete,
parser-checked program exercising exactly the structure it claims to.
Scaling the type system past a single declared pair does not require new
machinery — the same four object constructors, the same four checked
shapes, and the same structural-equality rule cover a sequential pipeline,
a product, a coproduct, a higher-order signature, two systems combining
these at a shared seam, and one system nesting a binary construct to reach
three cases, without any of them needing a feature the simplest system did
not already have. That is the whole claim this paper set out to check: a
small, precise categorical core, applied honestly, scales.

## Further reading

Every definition in Part I is standard and can be found, stated more
completely and with proofs this paper omits as out of scope, in any of the
usual references: Saunders Mac Lane's *Categories for the Working
Mathematician* is the classical, terse treatment the field measures itself
against; Steve Awodey's *Category Theory* is a gentler, more example-driven
introduction covering the same ground as Part I and considerably further,
including the limits and colimits §4's extension only gestures at, and
adjoint functors, which this paper does not develop at all; Emily Riehl's
*Category Theory in Context* is a modern treatment aimed at readers who
already know some abstract algebra or topology, with the concrete examples
in §1 and §2 drawn from exactly the areas it assumes. None of the Rebis
material in Parts II through V has an external reference — it is checked
directly against the real interpreter, as §26 states — but the category
theory it is built on has been settled mathematics for decades, and reading
it from a source written for its own sake, rather than for the sake of one
language's type checker, is worth doing regardless of what brought a reader
to this paper.
