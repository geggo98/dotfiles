# Limits of Coverage and Mutation Testing

Read this when you judge how much a suite proves: after 100 % branch coverage or MC/DC (modified condition/decision coverage), after a mutation run, or when you choose mutants and boundary tests.
The rules are in the `testing` skill, sections "Mutations", "Coverage" and "Sharp Boundary Conditions".
"Original" below means the code under test as it is now. Abbreviations in parentheses after a source, such as ICSE or TSE, name the conference or journal. Every source with a URL in section 6 was opened on 2026-12-02 or 2026-12-03; sources marked unconfirmed were not read in the original.

## 1. The Measure: a Thought Experiment

A suite is complete for the observable behaviour when this holds:
**every admissible implementation that passes all tests behaves like the original within the agreed scope.**
100 % MC/DC and 100 % mutation score do not imply it. Three things must be fixed and shown:

1. **What "behaves like" means.** Which inputs, start states and call sequences count, and what must match: return values, errors, persisted data, external calls, termination. With concurrency, the set of possible observable traces can matter.
2. **Correct expected values.** The tests capture the original correctly. A historical bug kept for compatibility belongs to the original.
3. **A class of admissible implementations.** Every relevant deviation fails at least one test, and that needs a defined class. If the claim holds only for state machines (section 4) with at most ten states, a reimplementation must be shown to respect that bound.

The thought experiment is a measure of test quality. It steers two choices: which mutants you make (`manual-mutation.md`, "Choosing the Mutant"), and how sharp the test conditions at a boundary are (`testing`, "Sharp Boundary Conditions").
It is no procedure: never delete or replace the original to check a suite.

## 2. What Branch Coverage and MC/DC Do Not Show

**Wandering boundaries.** Branch coverage and MC/DC need each outcome taken, not the exact boundary of a condition.
`x > 10` rewritten as `x > 11` or as `x >= 10` keeps 100 % branch coverage and 100 % MC/DC when the tests use values far from 10.
No test fails, so the boundary can move unnoticed.

**Structure.** Rajan, Whalen and Heimdahl (ICSE 2008): "the rigor of the MC/DC metric is highly sensitive to the structure of the implementation and can therefore be misleading as a test adequacy criterion."
In their extended version, suites with 100 % MC/DC on non-inlined code "achieve between 20.15 and 86.07% coverage when applied to semantically equivalent inlined systems."

**Faults that reach no checked output.** Gay et al. (TSE 2015): "When covered expressions do not propagate to an observable output, faults cannot be observed."
With an output-only oracle, coverage-directed generated suites were "less effective than pure random test suites by 2.6% to 59.2%".
Observable MC/DC (Whalen et al., ICSE 2013) requires that "a fault encountered when covering a structural obligation propagates to a monitored variable"; no mainstream tool offers it outside research.

**Correlation with fault detection: the studies disagree.**
Inozemtseva and Holmes (ICSE 2014, "31,000 test suites for five systems", mutants as stand-in faults) found "low to moderate correlation between coverage and effectiveness when the number of test cases in the suite is controlled for"; coverage "should not be used as a quality target."
Gopinath, Jensen and Groce (ICSE 2014) found "statement coverage is the best predictor for mutation kills … R2 = 0.94 for original tests and 0.72 for generated tests".
Chen et al. (ASE 2020): "Gopinath et al. found test set size to play essentially no role, whereas Inozemtseva and Holmes found test set size to play a dominant role."

**What helps:**

- **ON and OFF points** for each boundary the specification names (rule and smallest step: `testing`, "Sharp Boundary Conditions"). Cohen and White (1977): "for each border we have N linearly independent ON points and a single OFF point".
  Their limit: "a finite ε means that we won't be able to catch certain border shifts of magnitude less than ε." For integers the smallest step is 1, so no shift is missed under the assumptions in the next sentence.
  The theory catches every shift only if the boundaries are linear, the OFF point lies within one smallest step, and no coincidental correctness occurs (a wrong path that yields the right output). The last assumption has no quotable source (unconfirmed).
  For `==` and `!=`, one ON point and two OFF points (Jeng and Weyuker 1994, read in a textbook only; unconfirmed against the primary).
- **Three-value boundary value analysis.** ISO/IEC/IEEE 29119-4 (2015 sample): coverage items "could be the boundary itself and immediately either side of the boundary." Three-value analysis tests the boundary and both neighbours; two-value analysis tests the boundary and its closest neighbour in the adjacent partition (this wording is from a secondary wiki).
- **Assertions on the output**: `testing`, "Sharp Boundary Conditions".
- **Property tests aimed at the boundary**: for the boundary constant `c`, a generator that produces `c-2 … c+2` and the extreme values of the type, checked against an independent oracle. That such tests kill more mutants is practice; no primary source was found (unconfirmed).

## 3. What Mutation Testing Does Not Show

- **Only the mutants that were made.** Jia and Harman (TSE 2011): "the number of such potential faults for a given program is enormous; it is impossible to generate mutants representing all of them. Therefore, traditional Mutation Testing targets only a subset of these faults".
  Google's system skips "lines of code without statement coverage and lines that are determined to be uninteresting - we dub these arid lines", and "For each line, at most one mutant is generated" (Petrović and Ivanković, ICSE-SEIP 2018).
- **Coupling is a hypothesis.** Jia and Harman call both the competent programmer hypothesis (programmers write code close to correct, so faults are small) and the coupling effect hypotheses. The coupling effect (DeMillo, Lipton, Sayward 1978): "Test data that distinguishes all programs differing from a correct one by only simple errors is so sensitive that it also implicitly distinguishes more complex errors".
  Offutt (1992, abstract): "All of the results from this investigation support the validity of the coupling effect." The figure of more than 99 % of second- and third-order mutants (mutants with two or three faults at once) killed comes from Jia and Harman, on small programs (unconfirmed in Offutt's own text).
  The coupling effect does not cover faults that interact so that the combination behaves unlike either fault alone (Gopinath, Jensen, Groce 2017).
- **73 % of real faults coupled.** Just et al. (FSE 2014): "73% of real faults are coupled to the mutants"; "(10% of real faults require a new or stronger mutation operator) … (17% of real faults are not coupled to mutants)".
  Most uncoupled faults "were due to incorrect algorithms"; and "Faults caused by extra code that has to be deleted are not coupled to mutants".
  Papadakis et al. (ICSE 2018): "all correlations between mutation scores and real fault detection are weak when controlling for test suite size"; "mutants provide good guidance for improving the fault detection of test suites".
- **Equivalent mutants are undecidable.** Budd and Angluin (1982), via Jia and Harman: "To detect if a program and one of its mutants programs are equivalent is undecidable" (original not read).
- **Subsumed mutants inflate the score.** A subsuming mutant belongs to the minimal set of mutants: killing it kills the mutants it subsumes, relative to the given tests (Ammann et al., below). Whether a tool in `tools.md` computes that set was not checked. Papadakis et al. (ISSTA 2016): "subsumed mutants (also known as redundant mutants), can artificially inflate the apparent ability of a test technique to detect faults"; "fewer than 5% of all mutants are subsuming".
  Ammann, Delamaro and Offutt (ICST 2014): "dynamic subsumption completely captures the notion of redundant mutants"; the minimal set is relative to a given test set.
- **Pseudo-tested methods.** Vera-Pérez et al. (EMSE 2019): "63 pseudo-tested methods across all projects have a 100% mutation score … the body of the method can be removed and the absence of effects is unnoticed by the test suite." A share of 6 to 53 % pseudo-tested methods, found in a search summary of Niedermayr et al. (2016), is unconfirmed.
- **A boundary mutator moves the boundary one step.** PIT, StrykerJS, mutmut and cargo-mutants are mutation testing tools for Java, JavaScript/TypeScript, Python and Rust (`tools.md`). Each boundary variant of these tools moves a boundary by at most one step (PIT `CONDITIONALS_BOUNDARY`, StrykerJS `EqualityOperator`, mutmut); cargo-mutants has no `<` to `<=` mutation (table: `mutation.md`, "Boundary Mutators per Tool").
  A killed boundary mutant shows that the tests see a one-step shift. By itself it does not show that they catch a shift to any other value (inference). The killing test is usually the ON or OFF point itself, which also catches larger shifts, but only if it asserts the result.
- **No theorem gives equivalence.** No theorem was found that turns 100 % mutation score, alone or with 100 % MC/DC, into behavioural equivalence or "every faulty program fails". "Not found" is not "proven impossible". Every guarantee is relative to a fixed set: the mutants, a test set, a fault model.

**What helps:**

- Mutants chosen from the domain cases, with several distances at each ordered boundary: `testing`, "Mutations".
- Extreme mutation: remove a method's body or return a constant (Descartes, an extreme-mutation engine for PIT).
- Add the operators that Just et al. propose for uncoupled faults: "Omit chaining method call" and "Similar method called".
- Count the score over subsuming mutants, not over all mutants.

## 4. When a Finite Suite Can Be Complete

- **Finite input domain.** A small deterministic stateless function with a finite input domain: for one byte, all 256 inputs against the original give the full behaviour table. Hidden inputs (locale, clock, floating-point mode, environment) must be fixed, or "stateless" is itself an assumption.
- **Deterministic finite state machine (FSM)** with finite inputs, a reliable reset and a proven upper bound on its states: a systematically generated finite suite detects every deviating implementation within that bound. Visiting each state or transition once is not enough.
  The bound comes from the FSM line of research, not from Tretmans. Chow (1978, read only through Peleska's tutorial): for a specification with n states and an implementation with m ≥ n states, "If B passes all W-test cases from W(A) then A and B are bi-similar." W(A) is the test suite that Chow's W method generates from the specification A; bi-similar means that A and B give the same outputs for every input sequence. "Test suites that detect any fault in this class are called m-complete" (Vaandrager and Melse), and "the size of m-complete test suites grows exponentially in m−n".
  W (Chow's method), Wp, H, HSI, SPY and SPYH are methods that generate test suites for finite state machines; Wp, H and HSI refine W. Vaandrager and Melse (CONCUR 2025) use a variant of m-complete: Wp and HSI give suites complete in that sense under a sufficient condition; H, SPY and SPYH "do not always" give them.
  In a black-box setting there is "no sensible way to bound the number of possible states of an implementation" (Vaandrager and Melse); Chow's bound needs white-box knowledge.
- **Otherwise every finite suite has a gap.** If the longest tested sequence has 100 steps, an implementation can match up to step 100 and deviate at step 101, while both percentages stay at 100 %.

Use Tretmans' terms (1996) in his sense. His relation ioco (input-output conformance) relates an implementation i to a specification s. Completeness is relative to a test hypothesis, not a state bound. A suite is **sound** when "i ioco s implies i passes T": no false alarm. It is **exhaustive** when "i ioco s if i passes T": it finds every deviation.
"Unfortunately, in almost all practical cases such a test suite would be infinitely large, hence for practical testing we have to restrict to test suites that can only detect non-conformance".

## 5. How to Come Closer

A reference table, not a procedure: each method below gives a guarantee only under its assumption; when you use one, report the method, its guarantee and its assumption.

| Method | Guarantee | Assumption and limit |
|---|---|---|
| Differential testing against the original: a property test or fuzzer that asserts `new(x) == old(x)` (the property-test libraries Hypothesis and proptest, the fuzzers Jazzer and cargo-fuzz); for services, Diffy, which "multicasts whatever requests it receives to each of the running instances … compares the responses" | no disagreement on the inputs sampled | only sampled inputs or seen traffic; Diffy often disables side effects (POST, PUT, DELETE). Hypothesis on a small domain gives no guarantee that every value is tried: loop over all values or use `@example` |
| Bounded-exhaustive testing: Korat "generates all (nonisomorphic) inputs for which the predicate returns true" up to a size bound; SmallCheck tests "all the finitely many values up to some depth" (its README calls it "largely obsolete" as of 2023); LeanCheck enumerates in tiers of increasing size | every input up to the bound | the small-scope hypothesis, "many bugs have small counterexamples" (Jackson; unconfirmed), is empirical; LeanCheck needs much memory for millions of values |
| Equivalence check: a Kani (Rust bounded model checker) harness with `kani::any()` and `assert(old(x) == new(x))`; CBMC and JBMC (bounded model checkers for C and Java; skill `formal-verification`) likewise (no source fetched); regression verification after Godlin and Strichman (2013) | a proof up to the unwind bound (`#[kani::unwind(n)]`) | regression verification needs a mapping between the recursive functions and is undecidable in general. Method choice and the assumption ledger: skill `formal-verification` |
| Model-based testing with ioco (JTorX, a tool that derives tests from a model and runs them against the implementation on the fly) | exhaustive with respect to ioco | "very large (infinite) sets of tests" |
| Concurrency: Porcupine, a linearizability checker for Go, checks recorded histories against a sequential specification; deterministic simulation replays a failing run from a seed | violations in the given histories; a replayable failure | Porcupine cannot prove linearizability; simulation holds only while the workload adds no nondeterminism of its own. See `formal-verification`, `references/infra/conformance.md`, and `testable-architecture`, `references/simulation.md` |

**Conformance is an inclusion, not equality.** ioco is an inclusion: after each sequence of observations σ, the outputs that the implementation can show are a subset of the outputs that the specification allows (out(i after σ) ⊆ out(s after σ)). So an implementation may show fewer behaviours than the specification. Two implementations that both conform to a nondeterministic or underspecified contract can differ observably. For exact equality you need a deterministic contract, a stronger contract, or a direct equivalence proof.

## 6. Sources

Every source with a URL below was opened on 2026-12-02 or 2026-12-03. "Unconfirmed" means the original was not read.

- Cohen, White 1977, technical report: <https://apps.dtic.mil/sti/tr/pdf/ADA054771.pdf> (precursor of White and Cohen, IEEE TSE 1980, which was not read)
- Jeng, Weyuker 1994, TOSEM 3(3), via <https://www.softwaretestinggenius.com/download/staqtpsn.pdf> (unconfirmed)
- ISO/IEC/IEEE 29119-4, 2015 sample (the quoted coverage items): <https://preview.sist.si/sist-preview/60245/8543ef28dcbf4e04b4e386c5464e7895/ISO-IEC-IEEE-29119-4-2015.pdf>; 2021 sample (the definition of boundary value analysis): <https://cdn.standards.iteh.ai/samples/79430/28673d807f0b43a19747f0d4de5fdb44/ISO-IEC-IEEE-29119-4-2021.pdf>; two- and three-value wording: <https://landing.complexqa.com/en/wiki/test-design/equivalence-partitioning-and-boundary-values>
- Rajan, Whalen, Heimdahl 2008: <https://homepages.inf.ed.ac.uk/arajan/My-Pubs/rajan-icse08.pdf>, extended: <https://homepages.inf.ed.ac.uk/arajan/My-Pubs/tosem-main.pdf>
- Whalen et al. 2013: <https://greg4cr.github.io/pdf/13omcdc.pdf>; Gay et al. 2015: <https://greg4cr.github.io/pdf/15covrisks.pdf>
- Inozemtseva, Holmes 2014: <https://cs.uwaterloo.ca/~rtholmes/papers/icse_2014_inozemtseva.pdf>; Gopinath, Jensen, Groce 2014: <https://agroce.github.io/icse14.pdf>; Chen et al. 2020: <https://rahul.gopinath.org/resources/ase2020/chen2020revisiting.pdf>
- Jia, Harman 2011: <http://crest.cs.ucl.ac.uk/fileadmin/crest/sebasepaper/JiaH10.pdf>, text read from <https://eecs481.org/readings/mutation-testing.pdf>; Budd, Angluin 1982 and DeMillo, Lipton, Sayward 1978 through it
- Offutt 1992, abstract: <https://mutationtesting.uni.lu/search_paper.php?func=2&pid=Offutt92>
- Gopinath, Jensen, Groce 2017: <https://rahul.gopinath.org/publications/2017/03/13/icstw-the-theory>
- Just et al. 2014: <https://homes.cs.washington.edu/~mernst/pubs/mutation-effectiveness-fse2014.pdf>
- Papadakis et al. 2018: <https://conf.researchr.org/details/icse-2018/icse-2018-Technical-Papers/78/Are-Mutation-Scores-Correlated-with-Real-Fault-Detection-A-Large-Scale-Empirical-stu>; Papadakis et al. 2016: <https://discovery.ucl.ac.uk/1508136/1/ISSTA16.pdf>; Ammann, Delamaro, Offutt 2014: <https://www.albany.edu/faculty/offutt/research/papers/MiniMutant-ICST2014.pdf>
- Niedermayr, Juergens, Wagner 2016: <https://arxiv.org/abs/1611.07163>; Vera-Pérez et al. 2019: <https://arxiv.org/pdf/1807.05030v2>; Descartes: <https://arxiv.org/abs/1811.03045>
- Petrović, Ivanković 2018: <https://storage.googleapis.com/gweb-research2023-media/pubtools/4203.pdf>
- Tretmans 1996: <https://ris.utwente.nl/ws/portalfiles/portal/6961049/Tre96-SCT.pdf>; Chow 1978 via Peleska: <https://www.cs.uni-bremen.de/agbs/jp/papers/peleska_ictac2008_tutorial1.pdf> (Chow unconfirmed); Vaandrager and Melse, "New Fault Domains for Conformance Testing of Finite State Machines", preprint, to appear in the proceedings of CONCUR 2025 (comment on the arXiv page, read 2026-12-03): <https://arxiv.org/html/2410.19405v1>, abstract page <https://arxiv.org/abs/2410.19405>
- Diffy: <https://blog.x.com/engineering/en_us/a/2015/diffy-testing-services-without-writing-tests>; Hypothesis: <https://hypothesis.readthedocs.io/en/latest/reference/api.html>; SmallCheck: <https://hackage.haskell.org/package/smallcheck>; LeanCheck: <https://hackage.haskell.org/package/leancheck>; Kani: <https://model-checking.github.io/kani/>; JTorX: <https://research.utwente.nl/en/publications/jtorx-a-tool-for-on-line-model-driven-test-derivation-and-executi/>; Porcupine: <https://pkg.go.dev/github.com/anishathalye/porcupine>
- Cited without a URL: Korat (Boyapati, Khurshid, Marinov, ISSTA 2002); Godlin, Strichman, STVR 23(3) 2013; Jackson on the small-scope hypothesis (unconfirmed).

## Origin, Rationale and Limits

Origin: the skill owner's request of 2026-12-02 (the thought experiment as a measure, never as a deletion guide; the limits of both methods in a separate reference). The facts: the sources in section 6.
Rationale: an agent that reads 100 % branch coverage or 100 % mutation score as proof stops testing where the boundaries and the unmade mutants are still open; this file names those gaps and what closes part of them.
Limits: the measure in section 1 is a yardstick, not a procedure; never delete the original. The studies cited measured specific programs and tools; their figures do not transfer to every code base.
