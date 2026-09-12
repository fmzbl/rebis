# A Category Enriched over Cost: The Rebis Type System

## Abstract

Rebis is an S-expression language whose primitive effect is a language-model
call. `->` is an associative composition operator with a two-sided identity;
`<-` reads the same composition from the opposite side; `[]` and `%`
approximate a categorical product and coproduct; `^` is an involutive dagger.
Together these give Rebis the structure of a category.

Most type systems built on such a structure ask *what shape is this value?*
For Rebis that question is close to vacuous: every value is a model's answer,
and every model's answer is text. This paper argues that the question worth
asking instead is the one a language whose primitive operation costs money
must answer — *what does this morphism promise, and what does it spend to
keep that promise?* — and that the answer has an exact mathematical form.
Rebis's category is **enriched** over a cost monoid, in Kelly's and Lawvere's
established sense, and the enrichment is not decorative: each of its
operations is forced by a semantics already proven of the interpreter. The
identity morphism fires nothing and costs the monoid's unit. Composition
sums. A product **sums** its branches, because a product runs every branch. A
coproduct **mins** its branches, because a coproduct runs exactly one. The
duality that governs the objects governs the prices too.

Cost so defined is a provable *floor*, never an estimate: constructs the
checker cannot see through contribute the unit rather than an invented
number. This makes the enrichment enforceable in the one direction that
matters — a program whose own structure already guarantees more model calls
than it declared is refused before making the first — while a lazily-chosen
expensive branch is never charged for.

The paper has three purposes. The first is to give category theory its own
proper treatment — categories, functors, natural transformations, universal
properties, and enrichment — grounded in standard mathematical examples
before any of it is applied. The second is to establish the enrichment
precisely, and prove the sum/min asymmetry from the operational semantics
rather than asserting it. The third is to show the resulting type system
scaling: from a single declared pair, through product- and coproduct-shaped
systems, higher-order signatures whose domain is itself a function type,
generic signatures instantiated at several concrete types, and systems
combining two structures at the seam where one's output becomes another's
input, and finally one complete regulated pipeline whose deepest
declaration nests five constructors — eight worked systems, building in
complexity, each priced as well as typed. Every category-theoretic claim is stated as mathematics;
every Rebis claim is stated as the language's current behavior, checked
against the real interpreter.

## Table of contents

**Part I — Category Theory**
1. Categories
2. Functors
3. Natural transformations
4. Universal properties: products and coproducts
5. Duality and the opposite category
6. Enrichment: when hom is not a set

**Part II — Rebis as a Category**
7. Objects and morphisms in Rebis
8. `->` and `<-`: composition and its opposite
9. `(.)`: the identity morphism
10. `^`: a dagger functor
11. `[]` as a product
12. `%` as a coproduct

**Part III — The Enrichment**
13. The cost monoid
14. Why a product sums and a coproduct mins
15. A floor, not an estimate
16. Declaring and enforcing a price

**Part IV — The Object Model and the Checker**
17. Objects are Rebis expressions
18. Declaring a signature, and naming a type
19. Totality: every expression has a type
20. Inference and generality
21. What the checker guarantees
22. Enforcement
23. Scope: what is not built

**Part V — Scaling Up: Eight Worked Systems**
24. System A — a sequential pipeline (incident triage)
25. System B — a product (an editorial review board)
26. System C — a coproduct (a moderation pipeline)
27. System D — higher-order morphisms (a retry router)
28. System E — combining structures (a deployment pipeline)
29. System F — combining structures (a coproduct of strategies)
30. System G — scaling the coproduct (three cases from two)
31. System H — a complete regulated pipeline (drug-safety case processing)

**Part VI — Context and Reproducibility**
32. Notation
33. Relation to other type disciplines
34. Reproducing the claims in this paper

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


## 6. Enrichment: when hom is not a set

Every category so far has had, between any two objects `A` and `B`, a
**set** of morphisms `Hom(A, B)`. Enriched category theory asks what happens
when that collection is not a set but an object of some other category —
when the arrows between two objects carry structure of their own. The theory
is standard: Lawvere introduced the key example in 1973, and Kelly's *Basic
Concepts of Enriched Category Theory* (1982) is its reference treatment.

### 6.1 Monoidal categories

Enrichment needs somewhere for hom-objects to live, and that place must know
how to combine two things into one — because composition combines two
morphisms into one.

**Definition.** A **monoidal category** is a category `V` equipped with a
bifunctor `⊗ : V × V → V` (the tensor), an object `I` (the unit), and natural
isomorphisms `(X ⊗ Y) ⊗ Z ≅ X ⊗ (Y ⊗ Z)`, `I ⊗ X ≅ X`, and `X ⊗ I ≅ X`,
subject to coherence conditions ensuring every way of reassociating agrees.

Two examples carry everything below:

- `(Set, ×, 1)`: sets under cartesian product, unit the one-element set.
- `([0, ∞], ≥, +, 0)`: the non-negative extended reals, ordered by **greater-than-or-equal**, tensored by ordinary addition, unit `0`. A poset is a category, and this one is monoidal. Note the order is *reversed*: smaller is higher.

### 6.2 V-categories

**Definition.** Let `V` be a monoidal category. A **category enriched over
V**, or **V-category**, `C` consists of:

1. a class of objects;
2. for each ordered pair of objects `A`, `B`, an object `Hom(A, B)` of `V` — the hom-**object**, replacing the hom-set;
3. for each triple `A`, `B`, `C`, a composition morphism in `V`, written `∘ : Hom(A, B) ⊗ Hom(B, C) → Hom(A, C)`;
4. for each object `A`, an identity morphism in `V`, written `j : I → Hom(A, A)`;

subject to associativity and unit axioms, stated as commuting diagrams in
`V` rather than as equations between arrows.

The composition is written here in **diagrammatic order** — `A` to `B`, then
`B` to `C` — to match Rebis's `->`, which reads left to right. Much of the
literature writes it in the opposite order; nothing depends on the choice.

[[FIGURE:54_enriched_category.svg|An enriched category. The hom-object lives in V, and composition and identity become morphisms of V rather than operations on elements.]]

### 6.3 The two instances that matter

**V = Set.** A `Set`-category is exactly an ordinary category: `Hom(A, B)`
is a set of arrows, `∘` is a function taking a composable pair to its
composite, and `j : 1 → Hom(A, A)` picks out one element — the identity
morphism. Enrichment is a strict generalization: it loses nothing.

**V = ([0, ∞], ≥, +, 0).** This is Lawvere's example, and it is the one this
paper builds on. In a poset, there is at most one morphism between any two
elements, so a composition morphism `Hom(A, B) ⊗ Hom(B, C) → Hom(A, C)` is
not a choice of function — it is simply the *assertion* that the relation
holds. Write `d(A, B)` for the hom-object. Then:

- the composition axiom `d(A, B) + d(B, C) ≥ d(A, C)` is the **triangle inequality**;
- the unit axiom `0 ≥ d(A, A)` says `d(A, A) = 0`.

A category enriched over this `V` is precisely a generalized metric space:
distances that satisfy the triangle inequality and vanish on the diagonal.
Lawvere's observation was that metric spaces are not merely *analogous* to
categories — under the right `V` they *are* categories, and their axioms are
the category axioms.

This is the precedent the rest of the paper leans on. Enriching over a
numerical monoid turns hom-objects into **quantities**, and turns the
category axioms into statements about how those quantities accumulate.

### 6.4 Quantales, and why parallel routes take a minimum

One more piece. Lawvere's `V` has all joins, and `+` distributes over them —
it is a **quantale**. In the reversed order `≥`, the join of a family is its
numerical **infimum**, so:

- `x ⊗ (y ⊕ z)` is `x + min(y, z)`, and
- `(x ⊗ y) ⊕ (x ⊗ z)` is `min(x + y, x + z)`,

and these are equal. The quantale's two operations, `⊗ = +` and `⊕ = min`,
are the **tropical semiring** — the structure `(ℕ ∪ {∞}, min, +)` that appears
wherever shortest paths do.

Read as costs, the two operations mean exactly what their names suggest.
Tensor is *sequential*: to do this and then that, pay both. Join is
*alternative*: given two routes to the same place, only one is taken, and
what you can guarantee about the trip is what the cheaper one costs.

Part III shows that Rebis's product and coproduct land on these two
operations respectively, and that they do so because of what the interpreter
provably does, not because the arithmetic is convenient.


# Part II — Rebis as a Category

## 7. Objects and morphisms in Rebis

Rebis's objects are programs — any expression, or sub-expression, that a
composition operator can route a value into or out of. Its morphisms are
`->`, read as "from whatever a producer answers to whatever its consumer
receives." This section states, one at a time, why this satisfies §1's
definition, then builds the further structure of Parts II and III on top of
it.

The runtime carrier also includes `Value::Context`: immutable selections of
charged context-tree nodes. `?< ... >` constructs this value locally, and `->`,
`=` and `(.)` preserve its identity and provenance. Rendering it for a model is
a boundary operation. It is therefore incorrect to identify every runtime value
with model-produced text. Named object signatures describe declared composition
boundaries; they do not prove a selection's cardinality or factual reliability.

## 8. `->` and `<-`: composition and its opposite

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
— §24's own incident-triage chain, three stages, one report flowing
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

## 9. `(.)`: the identity morphism

`(.)` fires nothing and answers with exactly its own input — `None`
included, never coerced into an empty answer. `(-> a .) ≡ a` and
`(-> . a) ≡ a` hold for every `a`, which is precisely §1's identity law,
verified directly rather than assumed: an identity morphism composed on
either side of any morphism changes nothing about the result.

## 10. `^`: a dagger functor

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
functor's action on a morphism — the notation §28 uses consistently for `^`.

`^` is not part of the *type* grammar Part IV builds — it operates on
programs, transforming their structure, not on declared objects — but it is
part of the same categorical picture, and stating it precisely here is what
justifies calling it a dagger rather than merely an operator that happens
to look symmetric.

[[FIGURE:38_composition_and_duals.svg|Associativity, <- as -> read in the opposite category, ^ as an involutive dagger, and (.) as a genuine two-sided identity — the whole structural picture in one figure.]]

## 11. `[]` as a product

`([m] a b)` runs branches `a` and `b`, each against its own snapshot of
whatever the program has produced so far — proven mutually isolated:
neither branch can observe what the other fired, which is the independence
§4's product definition requires of its factors — and then hands both
answers to a mediator `m`.

Compare this against §4's universal property directly. Given a mediator `m`
declared with domain `(A × B)` and codomain `C` — read `m : (A × B) → C` —
the square as a whole behaves as a morphism `(A × B) → C`: it takes
something that could produce an `A` and something that could produce a `B`,
and settles on one `C`. What the checker in Part IV actually verifies is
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

## 12. `%` as a coproduct

`(% condition when-yes when-no)` is the exact dual of §11, in precisely
§4's and §5's technical sense: reverse the direction, and "into" becomes
"out of." A product's two branches are independent and both run; a
coproduct's two cases are mutually exclusive and only one runs — which is
precisely `%`'s own semantics, with no adjustment needed to make the
analogy hold. Read `when-yes : A → C` and `when-no : B → C` as the two
injections' targets: the universal property a coproduct's mediating
morphism must satisfy is that both cases agree on what they hand to
whatever consumes the result, `[when-yes, when-no] : A + B → C` — and this
is exactly what Part IV's checker verifies for `%`: both branches, when
both are declared, must answer the same object (the shared codomain `C`
every case's injection targets) and must consume the same object (the
shared domain each case's own injection is defined over), because which
case actually runs is chosen only at evaluation time, and a caller
downstream is written against the *one* promise `[when-yes, when-no]`
makes, not two different ones depending on which branch happened to fire.

The same honest bound as §11 applies, dualized: this is not a proof that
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


# Part III — The Enrichment

Part II established that Rebis is a category. This part establishes that it
is an *enriched* one, identifies the enriching structure exactly, and derives
its two composition laws from the operational semantics rather than
asserting them.

## 13. The cost monoid

Rebis's primitive effect is a language-model call. It is the only operation
in the language that costs money, takes appreciable time, and cannot be
undone. Everything else — routing an answer forward, choosing a branch,
recalling from the record, holding an invariant — is arithmetic on values
that have already been paid for.

That makes model calls the natural thing to count, and gives the counting a
monoid.

**Definition.** The **Rebis cost quantale** is

```
V = (ℕ ∪ {∞},  ≥,  +,  0)
```

the natural numbers extended with infinity, ordered by greater-than-or-equal,
tensored by addition, with unit `0` — Lawvere's quantale from §6.3,
restricted to whole numbers because model calls are not divisible.

### 13.1 One call is not one price

Counting calls alone understates exactly the programs that spend most. A
`(: max …)` deliberation and a one-token classification both fire once and
cost very differently, so a budget denominated in calls says nothing about
the difference between them.

Rebis's effort ladder has four rungs, and they are written in the source,
which makes the difference *statically visible*. So the enrichment is taken
over a **product quantale** — a product of quantales is a quantale, with `⊗`
and `⊕` componentwise — carrying two numbers rather than one:

- `fires`, the model calls, and
- `weight`, the same calls each multiplied by the deliberation its enclosing rung asks for: `low` 1, `medium` 2, `high` 4, `max` 8.

Nothing in §14 changes: componentwise `+` is still `+`, componentwise `min`
is still `min`, and every proof below holds in each component
independently. A rung resolved at run time (`,name`) is unknown at check
time and is charged the cheapest rung, as is a call under no rung at all —
because a floor may under-count and must never over-count. With no effort
declared anywhere, `weight` equals `fires` exactly, which is why the second
component costs nothing to a program that never asked for it.

The componentwise minimum is the product quantale's meet, and it is worth
being precise about what that buys: it is a sound floor in each component,
though a sharply asymmetric coproduct may take its two components from
different branches. That is the price of a lattice rather than a total
order, and it is the honest one.

**Claim.** Rebis's category is enriched over `V`, where `Hom(A, B)` is the
number of model calls a morphism from `A` to `B` cannot avoid making.

The two axioms are exactly the two facts Part II already proved of the
interpreter, now read quantitatively:

- **Unit.** `d(A, A) = 0`. The identity morphism `(.)` fires nothing: `run_identity`'s whole body forwards its input unchanged. §9 established this as the categorical identity; the enrichment says it must also be *free*, and it is. The two facts are one fact.
- **Composition.** `d(A, B) + d(B, C) ≥ d(A, C)`. Composing two stages pays for both. The inequality rather than an equation is deliberate: a cheaper direct route from `A` to `C` may exist, and the triangle inequality is precisely the statement that composing is never cheaper than the best available path.

The identity being free is worth dwelling on. In an ordinary category the
identity is a structural necessity with no content — it exists because the
axioms demand it. Under enrichment it acquires one: it is the morphism you
may insert anywhere without being charged. `(-> a .) ≡ a` holds as an
equation between programs *and* as an equation between prices, and it holds
for the same reason.

## 14. Why a product sums and a coproduct mins

This is the paper's central technical claim, and it is a claim about the
interpreter, not about the arithmetic.

[[FIGURE:55_cost_of_each_form.svg|The cost of each form. Every entry is forced by an operational fact established in Part II.]]

### 14.1 Cost as a lower bound

Fix a program `e`. Different executions of `e` may fire different numbers of
model calls — a conditional takes one branch on one run and the other on the
next. Define

```
cost(e)  =  min over all possible executions of e of (model calls fired)
```

the greatest number the program cannot avoid spending. This is a **floor**.
§15 justifies the choice; for now it is simply the definition.

### 14.2 The product sums

**Proposition.** For a square `([m] b₁ … bₙ)`,
`cost = cost(m) + Σᵢ cost(bᵢ)`.

*Proof.* §11 established `[]` as a product on the strength of `run_square`'s
proven branch isolation: each branch reads its own snapshot of the record, so
no branch can observe another's state. Isolation is a statement about
*interference*, but it presupposes what matters here — every branch is
evaluated. There is no short-circuit, no branch skipped because another
answered first; the mediator receives one `RESULT n` block per branch, in
source order, and cannot receive one for a branch that did not run.

Model calls fired during disjoint evaluations add. Since every execution
evaluates every branch and then the mediator, every execution fires at least
`cost(m) + Σᵢ cost(bᵢ)`, and the minimum over executions is that sum. ∎

In the language of §6.4, a product's branches combine under the quantale's
**tensor**, `⊗ = +`. They are not alternatives. They all happen.

### 14.3 The coproduct mins

**Proposition.** For a conditional `(% c y n)`,
`cost = cost(c) + min(cost(y), cost(n))`.

*Proof.* §12 established `%` as a coproduct's case analysis on the strength
of its laziness: the condition is evaluated and must answer exactly `0` or
`1`, then the chosen branch is evaluated, and the other is never evaluated at
all. "Never evaluated" is exact — the unchosen branch is not merely
discarded after running; it does not run, and therefore fires nothing.

Every execution evaluates `c`, so every execution fires at least `cost(c)`.
Beyond that, executions split into two families: those taking `y`, which fire
at least `cost(c) + cost(y)`, and those taking `n`, which fire at least
`cost(c) + cost(n)`. The minimum over *all* executions is therefore
`min(cost(c) + cost(y), cost(c) + cost(n))`, which by distributivity of `+`
over `min` — the quantale law of §6.4 — equals
`cost(c) + min(cost(y), cost(n))`. ∎

In the language of §6.4, a coproduct's branches combine under the quantale's
**join**, `⊕ = min`. They are alternatives, and exactly one is taken.

[[FIGURE:56_sum_versus_min.svg|The same two branches, priced twice. Under a product both run and the costs add; under a coproduct one runs and the floor takes the cheaper.]]

### 14.4 What the asymmetry means

`[]` and `%` were already dual in Part II: a product asks each branch to
answer its own distinct factor, a coproduct asks every branch to answer the
same object, and §12's branch-agreement check is the exact dual of §11's
factor-matching one. The enrichment shows the duality reaches the prices.

The distributivity step in §14.3 is worth naming. `cost(c) + min(y, n)`
equals `min(cost(c) + y, cost(c) + n)` says: the condition is paid no matter
which way the choice falls. The quantale axiom and the operational fact are
the same statement.

This has a direct consequence for how programs should be written, and it is
the one piece of practical advice this paper offers. When work is genuinely a
choice, `%` is not merely clearer than `[]` — it is cheaper, and provably so.
When it is not a choice, `[]` is honest about what will be spent. A program's
shape and its bill are the same fact viewed twice.

## 15. A floor, not an estimate

Defining cost as a minimum rather than a maximum is the decision that makes
the enrichment enforceable, and it deserves its own argument.

A checker cannot see through everything. A host builtin's body is not Rebis.
A `><` form generates source at run time that does not exist yet. A module
may fail to resolve. A recursive macro's depth is bounded by budgets rather
than structure. Under a *ceiling* semantics each of these would have to be
`∞` — a ceiling must over-approximate — and one unresolved builtin anywhere
would make the whole program's bound infinite and the analysis worthless.

Under a floor semantics, each of them contributes `0`. The floor is then
sound in the sense that matters: whatever the program actually does, it fires
at least this many times. It may fire more. It cannot fire fewer.

**Soundness.** For every expression `e` and every execution of `e`, the
number of model calls fired is at least `cost(e)`.

*Proof.* By structural induction. Prompts fire once. `(.)` fires nothing.
The composition and product cases add over sub-executions that all occur.
The coproduct case takes a minimum over the only two families of execution
available. The **interpolating** forms — `$`, `><`, and `*`'s topic — fire
once for the assembled string and *not once per operand*, because their
operands contribute text rather than running. A **call** `(f a …)` is the
cost of its expansion: `f`'s body with the arguments substituted, which is
the expression the interpreter will actually run in its place, so the
induction hypothesis applies to it directly. A call whose expansion is
already in progress on the current path — recursion — contributes `0`.
Every remaining case either passes its body's cost through unchanged — an
effort rung, a model binding, a context prefix do not change *what* runs,
only how — or contributes `0`, which is a lower bound on any non-negative
quantity. ∎

The interpolating clause is worth flagging, because an earlier version of
this checker did not have it: `$` and `><` summed their operands, so
`($ "a" "b" "c")` was priced at three calls when it makes one. That is an
**over**-count, and a floor that over-counts is not a floor — it would
refuse a program a budget for spending the program never does, which is
precisely the false alarm this section promises cannot happen. The error was
found by auditing the checker against the interpreter rather than against
this paper's own prose, which is the only direction that finds it. A
sound-by-construction argument is only as good as its case analysis.

The **call** clause has the same history, and the same moral, one level
deeper. An earlier version summed a call's arguments alongside its callee's
body — the obvious reading, and wrong twice over. Rebis expands a macro by
*substituting* its parameters rather than by evaluating its arguments, so
an argument whose parameter the body never mentions is not deferred: it is
never inserted anywhere and disappears with the expansion.
`(~ ignore (x) "fixed")` applied to a prompt fires once, and the sum said
twice.

Correcting only that was still wrong, because it kept the assumption that
an argument *has* a cost. It does not. Its price is decided by where its
parameter sits in the body: unmentioned, it never runs; inside a `$`, it
becomes text and still does not fire; inside a `%` branch, it fires only if
that branch is chosen. `(~ use (x) ($ "wrap" x))` fires once and
`(~ stage (x) (-> "first" x))` fires twice, on the same argument.

So the call clause does not compute anything about arguments at all. It
expands, and prices the expansion — asking the question the interpreter
will answer rather than modelling it. This is why the clause is sound by
construction rather than by argument: it calls the interpreter's own
substitution, so it cannot drift from it, which is precisely what the `$`
error was.

The recursion sub-clause is a separate choice worth naming. Stopping at a
fixed expansion depth would also terminate, but it would make the floor a
property of the checker rather than of the program: a self-calling macro
expanded twelve times reports thirteen firings, and thirteen is a fact
about the traversal. Stopping on the *cycle* keeps the number a statement
about the program, at the price of under-counting recursion — the safe
direction, and the same one every unseeable construct here takes.

One boundary the claim does not cross: the floor is a statement about
executions that run to completion, not about executions cut short. Every
model call in Rebis is claimed from a runtime budget, and an exhausted
budget stops a program wherever it stands. Reading that as "any program may
fire zero times" would make the floor vacuous and is not what is meant.

The one-sidedness is the point. A floor supports exactly one kind of
statement, and it is the useful one:

> This program declared it would fire at most `k` times, and its own
> structure guarantees at least `m > k`. It is refused.

That refusal cannot be a false alarm. It does not depend on estimating the
unseen, on a heuristic, or on a model's cooperation. It follows from what the
program *is*.

The converse statement — "this program will fire at most `k` times" — is not
available, and the paper does not claim it. Bounding above would require
seeing through generation, recursion, and the host, and the honest answer
there is `∞`.

### 15.1 Local context work and the call floor

Structural selection `?< selector <refinement> ... >` has a model-call floor of
zero. Selector strings are data; nested navigation, matching, origin/span/charge
filters, and ordered sibling unions never reach the oracle. A malformed or
exhausted selector reports a diagnostic instead of executing its operands.

```rebis
(= evidence
   ?< (origin output) <"retry queue" <(take 8)>> >
   ($ "Explain these observations; identify missing evidence: " evidence))
```

The successful program makes one model call through `$`. This does not mean
that retrieval is computationally free: the runtime enforces a shared per-query
work budget and a maximum selected-node count. Fibonacci partitions, charge
weights, and bounded excerpts constrain representation and presentation; the
call-floor model proves no retrieval-quality or CPU-performance claim.
The retained archive is distinct from accepted evidence, so accessing a node
also establishes no truth or authority for the text it contains.

## 16. Declaring and enforcing a price

A signature may carry a ceiling on its own cost:

```rebis
(_ triage Severity Plan * 2)
(~ triage () ([judge] "plan A?" "plan B?" "plan C?"))
```

The fourth operand is the character ceiling of §18; `*` declines to
declare one. The fifth is the firing ceiling. `triage`'s body is a product
over three prompts, so by §14.2 its floor is `3`, and `3 > 2`:

```
budget exceeded in `triage`: declared to fire at most 2 model call(s),
but its own structure guarantees at least 3 — this is a floor, not an
estimate; the program cannot avoid spending it.
```

The program is refused before it runs — no engine constructed, nothing
fired — exactly as a type mismatch is refused (§22).

The ceiling is checked against the **weighted** count of §13.1, which is
what makes it a claim about spending rather than about arithmetic: three
calls at `max` are charged twenty-four, and a budget of three refuses them.
For a program that declares no effort, weight and calls coincide and the
check reads exactly as it always did.

The contrast with the character ceiling is instructive, because the two
budgets are checked at opposite moments and the reason is structural. An
answer's *length* cannot be known until the answer exists, so `MAX` is
necessarily a run-time check. A *firing count* is a property of the program's
shape, available before anything runs. Enrichment is what makes the second
one static: cost is part of the type, so it is checked when types are.

And because the floor never over-counts, laziness is respected exactly:

```rebis
(_ maybe A B * 2)
(~ maybe (x) (% "which?" ([judge] "a" "b" "c" "d" "e") "cheap"))
```

Five calls sit in the expensive branch. Only one branch ever runs, so by
§14.3 the floor is the condition plus the *cheaper* branch — `2`, within
budget, accepted. A checker that summed a coproduct would refuse a program
that is genuinely within its means, and would push authors away from the
construct that actually saves them money.


# Part IV — The Object Model and the Checker

## 17. Objects are Rebis expressions

A declared type is not a new grammar bolted onto the language; it is an
ordinary Rebis expression, read in a position the interpreter would
otherwise evaluate. Six shapes are recognized, and every declarable type
reduces to one of them, nested arbitrarily:

| Written | Category-theoretic reading | Notation |
|---|---|---|
| A | a plain object — the leaf case | A |
| (-> A B) | the type of a morphism itself, from A to B — a macro passed by name, unapplied, not a value it has produced | A → B |
| (<- B A) | the same object, read through §8's swap | A → B |
| ([Tag] A B) | a Tag-labeled product of factors — §11's structure, reused as a type | Tag<A, B> |
| (* Tag A) | A, marked by Tag — a qualified object | Tag A |
| (.. (* X A) (* Y B)) | an n-ary tagged sum — §12's structure, reused as a type | X A + Y B |
| (? A) | a variable, quantified over the declaration it appears in — §20 | ?a |

[[FIGURE:37_object_constructors.svg|The four constructors, each shown as the Rebis syntax it is read from beside the shape it produces, with a fully nested declaration underneath.]]

These compose freely, because each is defined recursively in terms of the
others. A declaration is not limited to naming two leaves:

```rebis
(_ route
   (-> Incident ([Escalation] Severity Owner))
   Plan)
```

`route` does not take an `Incident` directly — its domain is itself a
function type (a morphism as an object, §7): `route` takes a *worker*, one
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
recursively from the same four shapes in §17's table, decoding one is a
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

## 18. Declaring a signature, and naming a type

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

### 18.1 Naming a type: aliases

A signature's operand count is what says which kind of declaration it is.
Three operands declare a morphism. **Two** declare a **type alias**:

```rebis
(_ CodedCase (* Coded ([Case] Narrative ([Reaction] Term Seriousness))))
```

`CodedCase` now stands for that object anywhere a type is read. No new head
and no grammar change were needed to tell the two apart — `(_ f A B)` says
what `f` consumes and answers, `(_ Name TYPE)` says that `Name` *is* `TYPE`,
and the arity is unambiguous.

Aliases are **transparent**, not nominal. The alias and the type it names
are the *same object*: a macro declared over `CodedCase` composes with one
declared over the written-out form, in either direction, and no conversion
exists or is needed. This is deliberate — a nominal alias would create new
distinctions, and the reason to name a type here is to stop repeating it,
not to make it incompatible with itself. (Making an alias opaque is a
different feature, and §23 lists it among the things not built.)

They nest, including through arrows, which is where they pay for
themselves:

```rebis
(_ ScoredCause (* Scored ([Causality] Score Rationale)))
(_ Method      (-> CodedCase ScoredCause))
```

`Method` names a *morphism type* — the higher-order case of §17 — so a
declaration whose domain is a product of two methods and a case reads as
`([Assessment] Method Method CodedCase)` rather than as twenty-odd lines of
nested constructors. §31 shows the same system written both ways.

Diagnostics fold back through aliases at every depth, so what a reader
wrote is what a reader is shown. The fold is by exact shape, which produces
a useful asymmetry: an object that *is* the alias prints as the alias, and
one that has drifted from it prints expanded, at the leaf where it drifted
(§31.5).

A self-referential alias — `(_ Loop (* Wrap Loop))` — is refused rather
than expanded forever. Rebis's object grammar has no fixed-point operator,
so a recursive type has no meaning here to give it; a recursive *shape* is
modelled with a `Coproduct` over finite variants instead.

## 19. Totality: every expression has a type

An earlier form of this checker assigned types only where a declaration
supplied one, and left everything else untyped. "Untyped" there meant
*unchecked*: an undeclared stage in the middle of a chain made the chain's
own type unknowable, and the checker fell silent from that point on. The
silence was indistinguishable from success, which is the worst property a
checker can have.

The judgment is now **total**. Every expression receives a type. Where a
type is not yet determined, the checker writes a fresh **unification
variable** rather than a blank:

```rebis
(_ step X Measurement)
(_ f Built Verdict)
(~ f (built) (-> (step) (wrap "judge")))
```

`wrap` is a host builtin the checker cannot see into. Under the old reading
the chain went dark at `wrap` and `f`'s promise went unchecked. Now `wrap`
receives a variable `?a → ?b`; composing `step` into it binds `?a` to
`Measurement`; checking `f`'s body against its declared codomain binds `?b`
to `Verdict`. Nothing is asserted that was not derived, and the chain is
checked *through* the unknown rather than stopping at it.

A fresh variable can never produce a false positive. It carries no
commitment, so it cannot conflict with anything; it can only be filled in.
Totality therefore strictly increases coverage without increasing risk —
the property that made the change safe to make against an existing corpus.

### 19.1 One root cause, one diagnostic

Totality creates a hazard. If every stage has a type, a single bad boundary
early in a chain will conflict with the next stage, and the next, and the
next — and one mistake will be reported four times.

The checker uses the standard remedy: an **error object**. A failed
unification is reported once and yields `Error`, which unifies silently with
everything thereafter. The mistake is announced at its origin; the stages
downstream of it, which are now carrying the error, stay quiet.

```rebis
(_ f A B) (_ g X C) (_ h C D) (_ k D E)
(-> (f 1) (g 2) (h 3) (k 4))
```

`f` answers `B`; `g` consumes `X`. One diagnostic, at that boundary. Without
the error object this program reports three, and a reader has to work out
which was the cause and which were consequences.

### 19.2 Wrappers are read through

An effort rung, a model binding, a context prefix, an invariant, a dream:
none of these change *what* an expression answers, only how it is run. Each
therefore passes its body's type through unchanged. This is what allows a
declared macro whose real work sits inside `(: low …)` to be checked against
its own promise, rather than disappearing behind the wrapper.

## 20. Inference and generality

A macro with no declaration is no longer invisible. The checker infers a
signature for it from its own body.

```rebis
(_ g Verdict Report)
(~ g (x) "g")
(~ f (x) (g x))
```

`f` is never declared. Its body calls `g`, whose codomain is `Report`, so
`f`'s codomain is solved to `Report`, and a later composition placing `f`'s
answer into a stage that consumes something else is caught — with no `_`
line written for `f` at all.

### 20.1 Typing a macro's parameters

Inference of a *codomain* needs only a body. Inference of a **domain**
needs the body's parameters to mean something, and that takes a rule.

**One parameter** is bound to the macro's own domain — the same
identification §17's call check already makes from the caller's side. With
it, `(~ f (x) '(g ,x))` where `g : Verdict → Report` solves `f` to `Verdict
→ Report`; without it, `f`'s domain stays an unconstrained variable and
"inference" infers half a type.

**Several parameters** bind positionally against a product domain of
matching arity. A parameter list is an ordered tuple of what a macro is
handed, which is what `[]`'s product shape already describes — so the same
constructor serves twice, once for a mediator's branches and once for a
parameter list:

```rebis
(_ std-gate ([Gate] Topic (? A)) (? A))
(~ std-gate (topic work) '([,topic] ,work))
```

Call sites are checked the same way, naming the position that disagrees.
Without this rule every multi-parameter macro is untypeable, which is most
of any structural library.

**Which channel a domain describes.** Rebis feeds a macro two ways —
arguments, substituted into the body, and routed input, handed over by an
arrow — and they are not the same channel. Most macros use one or the
other. Some use both differently, and for those a single domain cannot
describe both. An effort rung is the clearest case: `(~ l-considered
(work) '(: high ,work))` answers whatever `work` answers and ignores what
is routed in, so declaring it `(? A) → (? A)` claims the *routed*
value is the answer and refuses every composition that passes through it.

So the shape of the domain says which channel it describes. A plain domain
is what the macro consumes, by whichever channel, and an arrow into it is
checked against it. A domain that is a product of the macro's own arity
describes the parameter list, and leaves routed input free — at arity one
as much as at arity three, which is what makes `(_ l-considered ([Rung]
(? A)) (? A))` expressible. An inferred domain is read the same way,
because the solver solved it from parameter use and had nothing else to go
on; only a hand-written plain domain is a claim about what an arrow may
deliver. Codomains are unaffected either way.

This is also what lets an arrow be used for plain sequencing — three
stages that each name their own subject and are chained to run in order —
without the checker inventing a dataflow claim nobody made.

A mediator is unaffected: it takes one parameter, the gathered reports,
while declaring a product over its *branches*, so the arities do not match
and the whole-domain rule applies instead.

One subtlety keeps this honest. A parameter is *syntax substituted* at each
call site, so `'(-> (a ,x) (b ,x))` legitimately hands one argument to two
stages that consume different objects. A conflict there is not the author's
mistake — it is inference discovering the parameter is used at two types —
so a bare parameter argument is unified but never reported on. The first
use solves the domain; a genuine disagreement still surfaces at the
composition or conditional that owns it.

### 20.2 Dependency order

Solving is done **callees before callers**. The checker builds the call
graph over macro definitions, orders it by depth-first post-order, and
solves in that order, so a macro's own body is solved before any caller's
use of it is considered.

This removes a defect that single-pass inference otherwise has: source order
deciding the outcome. A macro used in a composition *before* its own
definition appears would otherwise have its variables bound by that first
use rather than by its body, and the same program would check differently
depending on where its definitions were written. Recursive cycles are
broken by a visiting mark; a recursive self-reference contributes nothing to
its own cost, which keeps both the solver and the cost floor of §15 sound.

[[FIGURE:57_solving_order.svg|Solving in dependency order. Callees are solved and generalized before any caller is considered, so source order never decides what gets inferred.]]

### 20.3 Generality

A declaration may quantify over an object:

```rebis
(_ echo (? A) (? A))
(~ echo (x) x)
```

`echo` consumes and answers the same object, whatever it is. `(? A)` is
scoped to the declaration it appears in: two uses of `(? A)` inside one
declaration name the same variable, and another declaration's `(? A)` is
unrelated even if it reuses the letter.

Every *use* of a general signature is checked against a **fresh
instantiation** of its variables. Two compositions may therefore use `echo`
at two different concrete objects without either constraining the other:

```rebis
(echo (produce-number 1))   ; A is Number here
(echo (produce-report 1))   ; A is Report here, independently
```

This is let-polymorphism in its ordinary sense — generalization at the
binding, instantiation at each use — and not the unrestricted polymorphism
of System F. A variable is generalized where a declaration is written; it is
never left free inside a body.

Generality still constrains. `echo`'s single variable ties its domain to its
codomain, so a chain that feeds it a `Number` and then routes its answer
into a stage consuming `Report` is a genuine mismatch and is reported as
one. A general type is a promise about a *relationship*, not an absence of
one.

**A quantified variable is rigid where its definition is checked.** This is
the other half of let-polymorphism, and omitting it costs the whole
discipline. `(? A)` means "the caller picks" at a use site and "this body
works for every choice" at the definition site, and the two readings pull
in opposite directions: a use needs a solvable hole, a definition needs
something the body cannot solve. Instantiating freshly in both places lets
a body *choose*, and a body that chooses has not implemented the promise:

```rebis
(_ double Number Number)
(_ ident (? A) (? A))
(~ ident (x) (double x))       ; refused
```

Skolemizing the declared variables while checking the definition — holding
them rigid, so they unify with themselves and nothing else — is what makes
the promise a promise. Without it this program was accepted, and the
substitution the body produced was then read back over the declaration, so
the checker reported `ident : Number → Number`. The declaration a reader
sees is now the declaration the author wrote, unconditionally; a solved
substitution describes one body and is never mistaken for the contract
every caller was given.

Inferred signatures are generalized by the same rule as declared ones. There
is no second class of inferred type: what a declaration buys is not
checkability, which inference already provides, but the ability to state a
promise the body has not yet earned — and, per §16, to attach a price to it.

## 21. What the checker guarantees

[[FIGURE:40_checker_architecture.svg|Two passes over a program — first building a table of every declared signature, then checking every composition against it — followed by the one gate: a program refuses to run on any diagnostic, and costs an untyped program nothing.]]

Four shapes are checked against the table of declared signatures:

1. **Sequential composition**, `(-> a b)` (and `(<- b a)`, read through
   §8's swap): the object `a` answers with must equal the object `b`
   consumes.
2. **Product composition**, `[]` (§11): each branch's own answer is checked
   against the corresponding factor of the mediator's declared domain, in
   source order, and the branches are required to agree on what they
   *consume*, since a product hands every branch the same input. The square
   answers `X → C` for that common input `X` — not the mediator's product
   domain, which is what the square hands the mediator rather than what it
   asks a caller for. A mediator declared over a different arity than it was
   actually given branches is reported before any branch's own type is
   examined. The square as a whole also carries a type of its own for
   whatever composes it further: a declared mediator's codomain is exactly
   what leaves the square, so a `->` placed immediately after a `[]` is
   checked against what the mediator actually promised, the same as any
   other two composed stages.
3. **Coproduct case analysis**, `%` (§12): the two branches are checked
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
§9's law states; and a bare reference to a declared macro's own name — not
calling it — types as that macro's own signature, read as a morphism-typed
object, because a bare reference has not run and has not yet answered with
anything.

## 22. Enforcement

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

## 23. Scope: what is not built

- **No subtyping, and no equality up to isomorphism.** Two objects agree when their entire nested shape agrees, and not otherwise. Category theory treats isomorphic objects as interchangeable — §4's uniqueness argument is exactly that kind of reasoning — but mechanizing it is a research problem, and no system in Part V has needed it.
- **No unrestricted polymorphism.** §20's generality stops at let-polymorphism. System F's impredicative quantification buys expressiveness that ML-family languages have spent decades showing is rarely worth its cost.
- **No dependent types.** A type cannot mention a value. That is a different instrument, built for proving programs correct rather than well-typed.
- **No functor laws are checked.** §2 develops functors as mathematics; the checker does not verify that a macro claiming to act like one preserves identity and composition.
- **The cost floor bounds below, never above.** §15 argues this is the sound direction and the useful one. A ceiling on spending is not available, and is not claimed.
- **Tagged sum equality is by distinct label.** A predicate tree does not prove tag coverage; the checker validates branch agreement and makes no claim of tag exhaustiveness.
- **Nothing is typed about the record.** `*` buries what the record held on a subject and `?` recalls it; whether a stage depends on evidence a later stage supersedes is a real, checkable question, and this checker does not ask it. The most substantial thing on this list.
- **No attempt to type `$` or `!` structurally.** They are priced (§14) but their own algebraic and memory semantics stay outside the object model. A caller may still declare a signature for a macro built from them; the reasoning is over the macro's boundary, not over what happens inside it.

Each is a decision about what a concrete case needs rather than an
oversight. The list is notably shorter than it was: unification, type
variables, generics, inference, and multi-parameter signatures all appear
in earlier drafts of this section as things deliberately not built, and all
of them are now built — because two things forced the checker's coverage to
matter. The enrichment of Part III meant a program's price could only be
computed if its whole shape was visible. And typing a real standard library
(§34) turned every convenient gap into a macro somebody actually needed to
declare.

That second pressure is worth naming, because it is the one that found the
mistakes. A type system that only checks what you remember to declare can
afford to leave most of a program alone; one asked to describe four hundred
existing macros cannot, and each thing it could not describe turned out to
be a defect in the checker rather than a limit of the language.

[[FIGURE:48_correspondence_summary.svg|The complete correspondence: every concept developed in Parts I through III, matched to the Rebis operator or syntax that realizes it, with the section where each is developed.]]

Parts I through III have been theory and machinery; Part V puts both to
work, in seven complete systems of increasing structural complexity.


# Part V — Scaling Up: Eight Worked Systems

The eight systems in this Part are ordered by which categorical structure
each one exercises, not by size: System A uses only sequential
composition, System B introduces the product, System C introduces the
coproduct, System D introduces a higher-order signature whose domain is
itself a function type, Systems E and F each combine two of the preceding
structures into one pipeline, at the seam where one structure's output
becomes another's input, and System G shows the same coproduct rule
applied twice, nested, to reach three cases from a construct that is only
ever binary, and System H puts every one of these into a single regulated
pipeline whose deepest declaration nests five constructors. Each is a
complete, runnable Rebis program in its own right —
parser-checked as part of this paper's own build, the same way every other
listing in it is — not a fragment isolating one line of syntax.

Each system is also **priced**. Part III established that a Rebis type has
two components, and the systems below exercise both: what each morphism
promises, and what reaching it provably costs. Systems B and C are the pair
to compare — structurally dual, and dual in their bills for exactly the
reason §14 gives.

[[FIGURE:50_seven_systems_overview.svg|Seven systems, seven categorical shapes: four base structures, two combinations of them, and one depth extension — the whole of Part V at a glance, before working through each one in full.]]

## 24. System A — a sequential pipeline: incident triage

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
delivers precisely that (§21, item 4).

Breaking the chain — declaring `dispatch`'s domain as `Directive` rather
than `Plan` — is caught at the one boundary that disagrees: `triage`
answers `Plan`, `dispatch` consumes `Directive`, and the two composed
stages do not name the same object. Nothing about the rest of the chain
needs to be examined to find it; the mismatch is local to the one boundary
where it actually occurs, which is the property associativity (§8) gives a
category for free — a chain's correctness decomposes into checking each
adjacent pair once, never the whole chain's history at once.

## 25. System B — a product: an editorial review board

A product-shaped system converges *independent* branches through one
mediator — §11's structure, applied to a domain where the independence is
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
own signature is unchanged. This is the practical weight of §11's "in
source order": a product's factors are positional, and the type system
enforces the position, not merely the presence, of each one.

Adding a fourth reviewer without updating `editorial-board`'s own
declaration is caught as an arity mismatch — a product declared over three
factors given four branches — reported before any branch's own answer is
even examined, because there is no candidate factor to check a fourth
branch against.

**What it costs.** Three reviewers, each firing at least once, plus the
mediator's own synthesis: by §14.2 the floor is the sum, and every run pays
all of it. This is the honest price of a product, and it is not reducible —
convening a board means convening the whole board. A declaration may say so
out loud, and be held to it:

```rebis
(_ editorial-board ([Board] Notes Notes Notes) Decision * 4)
```

Compare System C.

## 26. System C — a coproduct: a moderation pipeline

A coproduct-shaped system is the dual of System B: instead of converging
independent branches, it commits to exactly one of two mutually exclusive
cases, and both cases must honor the same promise to whatever reads the
result next. It is also the dual of System B in what it spends, and for the
same reason — the board pays for every member, the moderator pays for one
verdict.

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
§12's requirement: `moderate`'s own caller does not know, and must not need
to know, which of the two cases fired, only that whichever one did
answered with an `Outcome`.

Declaring `escalate-to-human`'s codomain as `ReviewTicket` instead of
`Outcome` — a real, easy mistake, since a human-escalation path often *is*
shaped differently in a first draft — is caught as a coproduct disagreement:
the two cases of `moderate`'s own `%` no longer answer the same object, and
the diagnostic names both objects and which branch produces which, exactly
the shape §21 item 3 describes. The mismatch is caught at `moderate`'s own
definition, before anything downstream that reads its result has a chance
to be handed a `ReviewTicket` where it expected an `Outcome`.

**What it costs.** Here the contrast with System B is exact. `moderate`
always pays for its own risk assessment, then for exactly one of the two
outcomes — never both. By §14.3 its floor is the condition plus the
*cheaper* branch, so a deliberately expensive human-escalation path costs
the declaration nothing:

```rebis
(_ moderate Signal Outcome * 2)
```

Five model calls could sit inside `escalate-to-human` and this ceiling
would still hold, because escalation is the branch that may never run. The
board of System B has no such relief: every reviewer it declares, it pays
for. Two systems, the same size on the page, priced differently by which
categorical shape they are — which is the whole of §14 in one comparison.

## 27. System D — higher-order morphisms: a retry router

The systems so far declare domains and codomains that are plain objects.
Rebis's object grammar (§17) also reads `(-> A B)` as a domain or codomain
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
signature (§21's closing point), which is what makes `recover-with-backoff`
a legal value in a domain position that declares a function type, rather
than something that must first be called.

Passing `attempt` itself where `run-with-recovery` expects a recovery
strategy — an easy mistake, since both are plausible-sounding "task
handlers" — is caught as a mismatch between morphism types: `attempt` is
declared `Task → Result`, but the domain position declares
`(-> Task Result) → Task`, a strategy that itself *consumes* something
already shaped like `attempt`'s own signature and *produces* a `Task`, not
a `Result`. The two arrow types disagree at exactly the depth the mistake
was made, structurally, the same way §17's hypercomplex example is caught
three levels down.

## 28. System E — combining structures: a deployment pipeline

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

## 29. System F — combining structures: a coproduct of strategies

System D showed a morphism passed as a value where a signature declares a
function type. Combining that with a coproduct — the case actually
selected is itself one of several interchangeable *strategies*, chosen at
run time rather than fixed at the call site — is what a genuinely adaptive
system needs, and it type-checks because a bare reference to a declared
macro types as that macro's own signature (§21's closing point), the same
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
signature read as a morphism object (§21's closing point again): both are
`(-> Task Result) → Task`, structurally identical, and `%`'s coproduct
check (§12, §21 item 3) confirms the two cases agree without needing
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

## 30. System G — scaling the coproduct: three cases from two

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
an entire *nested* `%` on the other. The checker's coproduct rule (§12,
§21 item 3) is applied twice, once at each level, and each application is
ordinary: the *inner* `%`'s own two branches, `schedule-response` and
`file-for-later`, must agree — both are declared `Incident → Plan`, so they
do — which gives the inner `%` itself an inferred type of `Incident →
Plan`, exactly as if it were a single declared macro. The *outer* `%` then
compares `page-immediately`'s type against the inner `%`'s own inferred
type, the same comparison it would make between any two ordinary branches.
Three leaves, two coproduct checks, no third construct — `n` cases need
`n - 1` nested `%` forms and exactly that many applications of the one
rule already stated in §12. This is the same move Example 4 makes in the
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


## 31. System H — a complete regulated pipeline: drug-safety case processing

Systems A through G each isolate one structure. This one uses all of them
at once, on a domain where the cost of getting it wrong is not
hypothetical.

### 31.1 The domain

When a patient or a clinician reports a suspected adverse reaction to a
medicine, the manufacturer is legally obliged to turn that report into a
regulatory case. The obligations are specific, and they are the reason this
example is worth typing:

- Every reaction must be coded to a controlled vocabulary, not left as free text, because regulators aggregate across cases and free text does not aggregate.
- Seriousness determines a reporting clock. A serious case is expedited on a statutory deadline; a non-serious one goes into a periodic aggregate report. Getting this branch wrong is a compliance failure, not a bug.
- Causality must be assessed by a named, auditable method — Naranjo, WHO-UMC — and in practice by more than one, reconciled.
- Different regulators take different submissions, and none of them may be skipped.
- The whole file is auditable, so provenance travels with the data.

Each of those obligations is a statement about *shape*, and each is
therefore something a type system can hold. The last one — provenance
travelling with the data — is the case for generality: the same attestation
applies to a coded case, to a causality score, and to a filed dossier, and
writing it three times would be three chances to write it differently.

### 31.2 The type vocabulary

The leaf objects are the domain's own nouns:

| Object | What it is |
|---|---|
| Report | the raw inbound text, unstructured |
| Narrative, Reporter, Product | the three things extracted from it |
| Term, Seriousness | a controlled-vocabulary code and its severity determination |
| Score, Rationale | a causality assessment and its justification |
| Clock, Receipt | the statutory deadline and the transmission record |
| Acknowledgement | what a regulator returns |

The composite objects are where the domain's structure lives, and they nest
because the domain nests:

| Object | Reading |
|---|---|
| ([Intake] Narrative Reporter Product) | the three extractions, as one product |
| (* Triaged ([Intake] ...)) | that product, marked as having passed triage |
| ([Reaction] Term Seriousness) | one coded reaction |
| ([Case] Narrative ([Reaction] Term Seriousness)) | a case: narrative plus coded reaction |
| (* Coded ([Case] ...)) | that case, marked as coded |
| (* Scored ([Causality] Score Rationale)) | an assessment, marked as scored |

The deepest declaration in the system is `adjudicate`'s domain, five
constructors down: an `Assessment`-tagged **product** of three factors, the
first two of which are **arrows** — causality methods, passed by name and
unapplied — whose own codomains are **tagged** **products**. Written out in
full, it is a single expression in the language's ordinary grammar:

```rebis
(_ adjudicate
   ([Assessment]
     (-> (* Coded ([Case] Narrative ([Reaction] Term Seriousness)))
         (* Scored ([Causality] Score Rationale)))
     (-> (* Coded ([Case] Narrative ([Reaction] Term Seriousness)))
         (* Scored ([Causality] Score Rationale)))
     (* Coded ([Case] Narrative ([Reaction] Term Seriousness))))
   (* Scored ([Causality] Score Rationale)))
```

In notation: `adjudicate : Assessment⟨(Coded Case⟨Narrative, Reaction⟨Term,
Seriousness⟩⟩ → Scored Causality⟨Score, Rationale⟩), (Coded Case⟨Narrative,
Reaction⟨Term, Seriousness⟩⟩ → Scored Causality⟨Score, Rationale⟩), Coded
Case⟨Narrative, Reaction⟨Term, Seriousness⟩⟩⟩ → Scored Causality⟨Score,
Rationale⟩`. It says exactly what the domain requires: to reconcile a
causality assessment you need two *methods* and one *case*, and the methods
are things you run, not things you have already run.

### 31.2.1 Naming the types

Written that way, the declaration is correct and nearly unreadable — and
the same nested object appears six times across the system, which is six
chances to write it differently. A **type alias** (§18.1) gives it a name:

```rebis
(_ CodedCase   (* Coded ([Case] Narrative ([Reaction] Term Seriousness))))
(_ ScoredCause (* Scored ([Causality] Score Rationale)))
(_ Method      (-> CodedCase ScoredCause))
```

and the declaration becomes the sentence the domain would have used
anyway:

```rebis
(_ adjudicate ([Assessment] Method Method CodedCase) ScoredCause)
```

Nothing about the checking changes. Aliases are **transparent**: `Method`
and the arrow it names are the same object, so a macro declared over one
composes with a macro declared over the other, and the equality checked is
still equality of the fully expanded shape. What changes is what a reader —
and a diagnostic — has to hold in their head. The system below is written
this way throughout.

### 31.3 The system

```rebis
(
  (_ Triaged     (* Triaged ([Intake] Narrative Reporter Product)))
  (_ CodedCase   (* Coded ([Case] Narrative ([Reaction] Term Seriousness))))
  (_ ScoredCause (* Scored ([Causality] Score Rationale)))
  (_ Method      (-> CodedCase ScoredCause))
  (_ FiledCase   (* Filed ([Dossier] Clock Receipt)))
  (_ Regulator   (.. (* FDA FiledCase) (* EMA FiledCase) (* PMDA FiledCase)))

  (_ read-narrative Report Narrative)
  (_ read-reporter  Report Reporter)
  (_ read-product   Report Product)
  (_ triage ([Intake] Narrative Reporter Product) Triaged)
  (_ code-reaction Triaged CodedCase)

  (_ naranjo CodedCase ScoredCause)
  (_ who-umc CodedCase ScoredCause)
  (_ adjudicate ([Assessment] Method Method CodedCase) ScoredCause)

  (_ expedite  ScoredCause FiledCase * 6)
  (_ aggregate ScoredCause FiledCase * 1)
  (_ route     ScoredCause FiledCase * 2)

  (_ submit-fda  FiledCase Acknowledgement)
  (_ submit-ema  FiledCase Acknowledgement)
  (_ submit-pmda FiledCase Acknowledgement)
  (_ file-with   Regulator Acknowledgement)

  (_ attest (? A) (* Attested (? A)))

  (~ read-narrative (r) '(-> ,r "Extract the clinical narrative only."))
  (~ read-reporter  (r) '(-> ,r "Extract the reporter's qualification only."))
  (~ read-product   (r) '(-> ,r "Extract the suspect product only."))
  (~ triage (parts) '(-> ,parts "Assemble one case record."))
  (~ code-reaction (c) '(-> ,c "Code the reaction to a controlled term."))
  (~ naranjo (c) '(-> ,c "Score causality by the Naranjo algorithm."))
  (~ who-umc (c) '(-> ,c "Score causality by WHO-UMC categories."))
  (~ adjudicate (panel) '(-> ,panel "Reconcile the two causality scores."))
  (~ attest (x) '(-> ,x "Stamp with reporter, timestamp, and method."))
  (~ submit-fda  (d) '(-> ,d "Transmit to FDA FAERS."))
  (~ submit-ema  (d) '(-> ,d "Transmit to EMA EudraVigilance."))
  (~ submit-pmda (d) '(-> ,d "Transmit to PMDA."))

  (~ file-with (d)
    '(% (is-fda)
        (submit-fda ,d)
        (% (is-ema) (submit-ema ,d) (submit-pmda ,d))))

  (~ expedite (s)
    '(-> ,s
         ([submit] "Draft the 15-day expedited narrative."
                   "Confirm the reporting clock start date."
                   "Assemble the regulator submission package."
                   "Validate every mandatory field."
                   "Record the transmission receipt.")))

  (~ aggregate (s) '(-> ,s "Add one line to the periodic aggregate report."))
  (~ route (s) '(% (is-serious) (expedite ,s) (aggregate ,s)))

  (~ intake (r)
    '([(triage)] (read-narrative ,r) (read-reporter ,r) (read-product ,r)))

  (~ process (r)
    '(-> ([(adjudicate)] naranjo who-umc (code-reaction (intake ,r)))
         (route)))

  (process "Patient reports rash 3 days after starting therapy.")
)
```

### 31.4 Reading it

**Intake is a product.** `intake` fans one report out to three extractors
that must not see each other's work — the narrative reader must not be
influenced by the reporter's qualification — and converges them through
`triage`, whose domain declares the three factors in the order the branches
supply them. This is System B's structure on a domain that genuinely
requires the isolation.

**Assessment is a product with morphisms in it.** `process` hands
`adjudicate` two methods, by name and unapplied, alongside one coded case.
Because a bare reference to a declared macro types as that macro's own
signature (§21), `naranjo` and `who-umc` are legal in factor positions that
declare arrow types, and the third branch — an actual call — supplies the
case. Swapping a method for the case, or supplying a method with the wrong
shape, is a factor mismatch at a named position.

**Routing is a coproduct.** `route` commits to exactly one of expedited or
periodic handling. Both are declared over the same domain and the same
codomain, which is §12's requirement and, here, a regulatory one: whatever
reads a filed case downstream must not need to know which clock it came in
on.

**Filing uses an n-ary tagged sum.** `file-with` declares three variants.
Its predicates and coverage remain program obligations; counting leaves in
its `%`-tree cannot establish which tags it handles.

**Attestation is generic.** `attest : ∀A. A → Attested A` is declared once
and instantiated fresh wherever it is used (§20.3), so the same audit stamp
applies to a coded case and to a filed dossier without either use
constraining the other, and without the obligation being written twice.

### 31.5 What the checker catches

Three structural mistakes are reported before any model call is made.
Predicate coverage remains outside the static guarantee.

**A dropped regulator is not proved statically.** Removing a handler may
still leave a total boolean conditional. The predicates must be validated
against their intended tags; a matching branch count is insufficient.

**A method whose own answer drifted.** Declaring `who-umc` to answer
`(* Scored ([Causality] Score Certainty))` rather than `Rationale` — one
leaf, five constructors deep, inside an arrow, inside a product:

```
type mismatch in `[]`: mediator `adjudicate`'s product
Assessment⟨Method, Method, CodedCase⟩ expects Method at position 2
(counting from 1), found
CodedCase → Scored Causality⟨Score, Certainty⟩
```

Nothing about the signature being large hides the one leaf that disagrees,
and the diagnostic names the position rather than leaving a reader to
compare two long objects by eye. Note which side folds back to a name and
which does not: the *expected* factor is exactly `Method`, so it prints as
`Method`; the *found* one matches no alias, because it is precisely the
thing that drifted, so it prints expanded — showing the disagreement at
the leaf where it happened. An alias says what was wanted; the expansion
says what went wrong.

**Two paths that stopped agreeing.** Changing `aggregate`'s codomain to a
`Queued` batch — an entirely reasonable refactor in isolation, and a
coproduct violation in context:

```
type mismatch in `%`: the two branches of a conditional must answer with
the same object, since only one of them actually runs — found
Filed Dossier⟨Clock, Receipt⟩ when the condition holds and
Queued Batch⟨Clock, Receipt⟩ when it does not
```

**A budget that no longer holds.** Tightening `expedite`'s declared ceiling
to four while its body is a five-branch product:

```
budget exceeded in `expedite`: declared to fire at most 4 model call(s),
but its own structure guarantees at least 5 — this is a floor, not an
estimate; the program cannot avoid spending it.
```

### 31.6 What it costs

This is the system where Part III earns its place, because the two
structures price differently inside one program and the difference is
large. The checker reports:

| Macro | Structure | Floor |
|---|---|---|
| intake | product of three extractors, plus a mediator | 4 calls |
| expedite | product of five submission steps | 5 calls |
| aggregate | one line into a periodic report | 1 call |
| route | coproduct over expedite and aggregate | 1 call |
| process | the whole pipeline | 7 calls |

`intake` costs `4` because a product runs everything: three extractors and
the mediator that converges them, and no execution avoids any of them
(§14.2). `route` costs `1` — despite containing `expedite`, a five-call
branch — because a coproduct runs exactly one branch, and the floor is what
every execution must spend, which is the cheaper one (§14.3). The expensive
path is real, and on a serious case it will be taken; it is simply not
*guaranteed*, and a floor reports only what is.

That distinction is the practical content of the enrichment. A checker that
summed the coproduct would price `route` at `6` and refuse the declaration
`(_ route … * 2)` — pushing an author to either raise a budget that is
not actually being spent or abandon the construct that is saving the money.
The correct arithmetic is not a nicety; it is what makes a declared budget
something an author can write honestly.

The whole pipeline's floor of `7` is likewise a claim about what cannot be
avoided: four for intake, one to code the reaction, one to adjudicate, one
for the cheaper routing path. Every serious case will cost more. No case
will cost less, and that is the sentence a budget can be written against.

### 31.7 What it demonstrates

Every mechanism in this paper appears here, in one program, on one domain:
sequential composition, a product, a product containing morphisms, a binary
coproduct, an n-ary tagged coproduct, a generic signature
instantiated at more than one type, inferred signatures for the macros left
undeclared, and both budget kinds. Nothing needed to be added to the type
system to reach this scale — the same object constructors and the same
checked shapes that handled System A's two-stage chain handle a five-deep
declaration without extension.

What changes with scale is not the machinery but the value of it. In System
A a reader can verify the composition by looking at it. Here, `adjudicate`'s
domain does not fit on one line, three of the objects differ only in a leaf
several levels down, and the difference between a case that is filed and one
that is queued is invisible in the prose of a prompt. That is the point at
which a type system stops being a formality and starts being the only
practical way to know the pipeline is wired correctly — and the point at
which knowing what it will cost, before it is run, stops being a curiosity.


# Part VI — Context and Reproducibility

## 32. Notation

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

## 33. Relation to other type disciplines

Rebis's checker is a structural type system with unification-based
inference and let-polymorphism — in the ML family by mechanism — carrying
one component no member of that family has: a cost, checked statically
alongside the shape.

Two things distinguish it operationally. The first is where the type
language comes from: there is no separate grammar for types, parsed by
different code, living beside the language's own expression grammar the
way a type-declaration file lives beside an implementation file
elsewhere. An object is read by reinterpreting the same expression a
`->`/`[]`/`*`-headed sub-program already parses to, in a position the
interpreter is not asked to run it. The type language is exactly as
powerful, and exactly as constrained, as the fragment of Rebis's own
expression grammar this reading recognizes. The second is Part III: a
signature states a price as well as a shape, and both are enforced before
the program runs.

[[FIGURE:51_comparison.svg|Four disciplines, one question each: what is checked, when, and what counts as "the same type" — Hindley-Milner inference, nominal subtyping, design-by-contract, and Rebis's own enriched check.]]

**Against Hindley-Milner-style inference.** The mechanism is now largely
shared: constraints are generated and solved by unification with an occurs
check, undeclared bindings receive inferred types, and generalization
happens at the binding rather than at each use (§20). Three differences
remain. Rebis solves in dependency order over a call graph of top-level
macros rather than over nested `let` bindings, because Rebis has no nested
binding forms to generalize at. Its objects are nominal at the leaves — a
`Tag` is part of the shape compared, not a structural row — so two objects
with identical factors and different tags are as unequal as two with
nothing in common. And a Rebis signature carries a cost component, which
has no counterpart in the ML family: HM asks what type an expression has,
never what it will spend to produce a value of that type.

**Against nominal subtyping.** A system with nominal subtyping (Java, C#)
lets a value of a declared subtype flow anywhere its supertype is
expected, tracking a hierarchy between named types. Rebis has no hierarchy
at all: two objects agree only when their entire nested structure is
identical, with no notion of "close enough" or "more specific." Variables
(§20) provide the flexibility that subtyping provides elsewhere, and they
provide it in the other direction — by leaving an object unspecified until
a use fixes it, rather than by admitting a range of objects at a fixed
position.

**Against design-by-contract.** A contract system (Eiffel's pre- and
postconditions) checks a predicate about runtime behavior, often only on
the executions a test suite happens to exercise. A `(_ f A B)` declaration
checks something narrower and checks it before any execution: not "does
`f` behave correctly," but "does `f`'s declared shape agree with how it is
composed."

The comparison is more interesting for the *budgets*, because there Rebis
sits on both sides at once, and the split is principled rather than
accidental. The character ceiling `MAX` is genuinely a contract: it is a
predicate about an answer, and an answer does not exist until the program
runs, so it is checked then. The firing ceiling `FIRES` looks like the
same kind of promise but is not — it is a property of the program's
structure, derivable before anything runs, and so it is checked statically,
with the type. §16 makes the argument; the general form is that enrichment
turns a class of resource claims from contracts into types.

**Against effect systems.** The closest relative to Part III is the
effect-and-coeffect literature: type systems tracking what a computation
*does* or *requires* alongside what it returns, and graded monads, where a
type is annotated by an element of a monoid that composition multiplies
out. Rebis's cost is a graded structure of exactly that kind. What differs
is the grading's direction and its motive. Most effect systems
over-approximate — an effect annotation is a ceiling, a promise that
nothing outside it happens — whereas §15 argues that for an unbounded,
generative, model-calling language the only sound direction is a floor, and
that a floor is the direction that supports the check worth making.

## 34. Reproducing the claims in this paper

Every categorical claim in Part I is standard — stated the way any
category theory text states it, checkable against any of the usual
references. Every Rebis claim in Parts II through IV is checked directly
against the real interpreter, not asserted from reading source:

- `->`'s associativity and `(.)`'s identity laws are proven properties of
  the real evaluator, exercised directly rather than assumed.
- The product check (§11, §21 item 2) verifies branch-by-branch agreement
  in source order, arity before factor, exactly as System B's editorial
  board demonstrates: swapping two reviewers is caught as a factor
  mismatch, and an unregistered fourth reviewer is caught as an arity
  mismatch, before any branch's own answer is examined.
- The coproduct check (§12, §21 item 3) verifies agreement between two
  branches on both what they consume and what they answer, exactly as
  System C's moderation pipeline demonstrates: declaring one case's
  codomain differently from its sibling's is caught at the definition,
  naming both disagreeing objects.
- The higher-order signature check (§17, §27) verifies structural equality
  through an arrow nested inside a domain, exactly as System D's retry
  router demonstrates: passing a plain `Task → Result` worker where a
  `(-> Task Result) → Task` strategy is declared is caught at the depth
  the mistake was actually made.
- Composing two structures at one seam (§28, §29) is checked the same way
  as either structure alone, exactly at the boundary where they meet:
  System E's mismatch is caught as a coproduct disagreement between
  `deploy` and `rollback`, not as a product mismatch among the three test
  suites; System F's mismatch is caught as a coproduct disagreement
  between two candidate *strategies*, each itself a higher-order value.
- Nesting the coproduct check (§30) is checked identically at every depth:
  System G's inner `%` is a complete coproduct in its own right, and a
  mismatch introduced at that depth is caught there, independent of
  whatever the outer `%` goes on to do with the inner one's — by then
  correctly inferred — combined type.
- The enrichment (§13, §14) is checked against the interpreter's own accounting: the identity fires nothing, a prompt fires once, composition and a product's branches sum, and a coproduct's branches take a minimum. The product/coproduct asymmetry is exercised directly on the same two branches, priced both ways.
- The floor's soundness (§15) is exercised where it matters most — an expensive branch inside a coproduct is not charged against a declared ceiling the program stays within, and a product whose branches provably exceed one is refused before any call is made.
- Totality (§19) is exercised by an undeclared host wrapper mid-chain, which must not break the surrounding macro's promise; the error object is exercised by a four-stage chain with one bad boundary, which must report exactly once.
- Dependency-ordered solving (§20.2) is exercised by a program whose macro is defined before the one it calls, which must solve identically to the reverse arrangement; generality (§20.3) by one signature instantiated at two different concrete objects in the same program.
- System H (§31) is checked end to end by the real `rebis typecheck`, not by inspection: the clean program solves 16 declared and 2 inferred signatures, and each of the four mistakes in §31.5 is a single edit to that program producing exactly the diagnostic quoted. Its cost table in §31.6 is the checker's own output.
- The type system is exercised against a real corpus, not only against this paper's own examples: the whole 40-module standard library and a separate 15-module collection are declared and checked, as one merged program in each case — which is how each is loaded, and which is the only way a conflict between two modules that never mention each other can surface at all.
- The laws this paper states are checked as LAWS, not only as examples: a property suite generates hundreds of programs and asserts that the checker never panics, that a program declaring nothing is never refused, that composition sums cost and the identity is neutral in it, that a coproduct never costs more than the product of the same branches, that a higher effort rung never costs less, that solving does not depend on the order definitions were written in, and that a transparent alias never changes what is reported.
- Every listing in this paper — every system in Part V — is parsed by the same checker a caller would run on it, as part of this paper's own build, so a listing here that failed to parse would fail the repository's own build, not merely this prose.

## Conclusion

A category needs four ingredients and two laws; Rebis's own `->` supplies
all four, `<-` reads them from the opposite side, `^` is a dagger over
them, and `[]`/`%` approximate the two shapes — products and coproducts —
that give the theory its practical teeth. None of this is metaphorical:
every claim in Part II is a direct instance of a definition stated
precisely in Part I, and every worked system in Part V is a complete,
parser-checked program exercising exactly the structure it claims to.

The paper's substantive claim is the one Part III makes. A type system for
a language whose primitive operation is a model call should not spend its
effort asking what shape a value has, because in such a language every
value has the same shape. It should ask what a morphism promises and what
it spends — and that second question has an exact mathematical form
already: the category is enriched over a cost quantale, and the enrichment
is Lawvere's, the same one under which metric spaces are categories and
the triangle inequality is the composition axiom.

What makes the enrichment more than a relabeling is that its operations
were not chosen. The identity is free because `run_identity` fires
nothing — the categorical unit law and the cost unit law are one law. A
product sums because a product runs every branch. A coproduct mins because
a coproduct runs exactly one. The duality that Part I develops abstractly
and Part II finds in the interpreter turns out to reach the prices as well
as the shapes, and lands precisely on the tropical semiring's two
operations. A program's structure and its bill are the same fact seen
twice.

Two consequences follow, and both are practical. Because cost is part of
the type, a resource claim that would elsewhere be a runtime contract
becomes a static check: a program whose own structure guarantees more model
calls than it declared is refused before making the first, and the refusal
cannot be a false alarm. And because the floor never charges for a branch
that may not run, the construct that saves money is also the construct the
checker rewards — the mathematics and the incentive point the same way.

Scaling the resulting system past a single declared pair needs no new
machinery: the same object constructors and the same checked shapes cover
a sequential pipeline, a product, a coproduct, a higher-order signature,
two systems combining these at a shared seam, and one nesting a binary
construct to reach three cases. What the enrichment adds is that each of
them now also has a price, derived rather than estimated, and visible
before it is paid.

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
in §1 and §2 drawn from exactly the areas it assumes.

Part III's enrichment has its own literature, and two references carry it.
F. William Lawvere's *Metric spaces, generalized logic, and closed
categories* (1973) is the paper that observed metric spaces are categories
enriched over the non-negative reals — the observation §6.3 and §13 are
built on, and the reason a triangle inequality and a composition axiom turn
out to be the same statement. G. M. Kelly's *Basic Concepts of Enriched
Category Theory* (1982) is the standard systematic treatment, and covers
the monoidal and quantale machinery §6 states without proof. Readers coming
from programming languages rather than from mathematics may find the
graded-monad and effect-system literature a more familiar entry to the same
structure, though §33 notes where its direction differs from this one's.

None of the Rebis
material in Parts II through V has an external reference — it is checked
directly against the real interpreter, as §34 states — but the category
theory it is built on has been settled mathematics for decades, and reading
it from a source written for its own sake, rather than for the sake of one
language's type checker, is worth doing regardless of what brought a reader
to this paper.
