# SOTA & Novelty Audit

**Project:** Proof-Carrying Synthesis of Fault-Tolerant Floquet QEC Protocols
**Scope of this document:** research and positioning only — no code, math, or experiments are changed here.
**Question answered:** Is the central claim — a *proof-carrying certificate* built on the Floquet
spacetime quotient `ker(Δ)/B`, verified by a trusted GF(2) checker proving
`ker(Δ) ∩ W_{<d} ⊆ B` — a genuine, defensible contribution, or a repackaging of existing
results? And exactly where is it novel vs. not?

> **Status update (written after this audit).** All three conditions flagged below as not-yet-met —
> §0's (a) the checker re-deriving the maps, (b) a machine-checkable proof artifact, and (c) a
> genuinely time-dependent example — together with risk **R1** in §5, have since been **CLOSED**.
> See `AUDIT_soundness_and_gap.md` §1.3 (trust-model re-derivation) and risks **R6/R7** below
> (already marked [CLOSED]). The positioning analysis below is preserved as the original audit;
> read it together with that closure (and with `PROJECT_STATUS.md` for the consolidated status).

---

## 0. Executive verdict

**There is a real, but narrow, contribution.** It is *not* a new distance notion and *not* a new
fault model. It is a **proof-carrying bridge**: an untrusted generator proposing a Floquet
schedule + certificate, and a small trusted checker that re-derives the exact GF(2) obligations and
certifies a machine-checkable distance lower bound, with the **benign quotient `ker(Δ)/B` promoted
to an explicit certified object** and a UNSAT proof artifact for the low-weight bad-fault formula.

- The distance definition (min-weight undetectable *non-benign* spacetime Pauli error; benign
  errors as a binary subspace generalizing stabilizers) is **owned by Blackwell–Haah** — claim no
  novelty there.
- The fault→detector / fault→logical linear language (detector error models) is **owned by Derks
  et al. / Stim** — claim no novelty there.
- SAT-backed, machine-checked *stabilizer-code* distance certificates are **owned by Lean-QEC /
  Veri-QEC** — claim no novelty for static-code verification.

The defensible delta is the **integration**: lifting SAT-backed proof-carrying distance
certification from the static stabilizer quotient `S⊥/S` to the **Floquet spacetime quotient
`ker(Δ)/B`**, with a checker that recomputes Δ, Λ, B from the schedule (not from generator-supplied
maps) and demonstrates on a real code that the quotient is *materially* tighter than the naive
detector kernel (`naive ker Δ` distance 2 vs. `ker Δ / B` distance 3 on Floquetified Bacon–Shor).

**Strength of the claim was originally conditional on three things** (all since **CLOSED** — see the
status update at the top of this file) (see §6): (a) the checker independently re-deriving the maps (currently it trusts them — a hole in
the very trust model being sold), (b) an actual machine-checkable proof artifact (DRAT/LRAT/Lean),
not just an in-process brute-force/z3 `UNSAT`, and (c) at least one example beyond a Floquetified
static code that exercises genuinely time-dependent stabilizer flow. Without (a)–(c), a reviewer can
fairly say "interesting synthesis of known ideas, where is the new result?"

---

## 1. The claim, stated self-contained (independent of any single prior paper)

**Objects.** Over GF(2), with Paulis in the binary-symplectic space `V_n = F_2^{2n}`:

- A finite measurement schedule `{S_t, M_t, L_t}` (instantaneous stabilizers, measurement layers,
  logical frame), with the ideal measurement-update law `S_{t+1} = (S_t ∩ M_t⊥) + M_t` and
  rank-preserving logical-frame transport.
- A finite set of elementary spacetime Pauli fault mechanisms `F = {f_1,…,f_N}`; a fault pattern is
  `e ∈ F_2^N` with weight `|e| = #{i : e_i = 1}` (Hamming; Y is its own weight-1 column).
- The **detector map** `Δ : F_2^N → F_2^m` (fault pattern → detector flips).
- The **logical map** `Λ : F_2^N → F_2^{2k}` (fault pattern → induced logical Pauli action,
  including the record-dependent `Θ` term from logical-frame transport).
- The **benign subspace** `B = ⟨B⟩ ⊆ F_2^N`, with required soundness condition
  `B ⊆ ker Δ ∩ ker Λ` (every declared-benign fault is detector-invisible *and* logically harmless).

**Conceptual move.** Replace the static harmful-undetected space `S⊥/S` by the **spacetime
quotient** `ker Δ / B`: harmful low-weight spacetime faults are the nonzero elements of `ker Δ / B`.

**Certificate object.**
`FloquetCert = (n, T, k, S_t, M_t, L_t, Γ, A, w, η_t, D, Δ, Λ, F, B, R_B, d, π_d)`.

**Soundness obligation (what the checker proves).**
```
ker Δ ∩ W_{<d} ⊆ B      ⟺      ¬∃ e : |e| < d,  Δ e = 0,  R_B e ≠ 0
```
where `R_B e = 0 ⟺ e ∈ B`. The artifact `π_d` is a checkable UNSAT proof of the bad-fault formula.

**Soundness statement.** `Verify(S, FloquetCert) = ACCEPT ⟹ d_cert(S) ≥ d` in the specified finite
Pauli spacetime fault model, conditional on ideal time-boundary closures (ideal final readout +
no post-readout Pauli slot).

**Trust model.** Untrusted generator (heuristics / SAT-SMT / Stim / ML / manual) proposes schedule +
certificate; a small trusted checker verifies exact GF(2) obligations and the UNSAT proof. The
generator's correctness is irrelevant to soundness — only the checker is trusted.

---

## 2. State of the art — per-work summaries

References were verified against arXiv during this audit; IDs are given for attribution.

### 2.1 Blackwell–Haah — "The code distance of Floquet codes" (arXiv:2510.05549, 2025) — *closest prior art*
Establishes the intrinsic distance of a *bounded-inference* Floquet (periodic Pauli-measurement)
code as the **minimum weight of an undetectable spacetime Pauli error that is not benign**, where
**benign spacetime errors form a binary subspace that generalizes stabilizers**. This is exactly the
`min{|e| : Δe = 0, e ∉ B}` quantity our project certifies. *Our distance definition is theirs.*

### 2.2 Hastings–Haah — dynamically generated logical qubits / honeycomb code (arXiv:2107.02194, 2021)
Introduces Floquet codes: logical qubits generated dynamically by a periodic schedule of
(non-commuting) Pauli measurements rather than a fixed stabilizer group. Provides the protocol class
(`S_{t+1} = (S_t ∩ M_t⊥) + M_t` instantaneous-stabilizer flow) our certificate operates on. *Our
object of study is theirs; we add certification, not the code family.*

### 2.3 Fu–Gottesman — "Error Correction in Dynamical Codes" (arXiv:2403.04163, Quantum 2025)
General framework for codes defined by a sequence of measurements; formalizes that **dynamical-code
distance depends on syndrome accessibility through the measurement sequence** (you can only correct
what the schedule lets you infer). Grounds our use of *spacetime* faults and detectors rather than a
single-time stabilizer quotient, and motivates the bounded-inference assumption. *Conceptual
foundation, not a certifier.*

### 2.4 Derks, Townsend-Teague, Burchards, Eisert — "Designing fault-tolerant circuits using detector error models" (arXiv:2407.13826, Quantum 9:1905, 2025)
Argues the stabilizer formalism alone does not capture circuit-level fault tolerance and gives the
**detector-error-model language** (faults → detector flips, faults → logical-observable flips) as the
correct circuit-level object — and uses it to *design* circuits. This is the `Δ`/`Λ` layer our
project consumes. *Our fault→detector/logical maps are an instance of theirs; the DEM is not our
contribution.*

### 2.5 Gidney — Stim (arXiv:2103.02202, 2021)
High-performance stabilizer-circuit simulator and **detector-error-model generator**. In our
architecture Stim is exactly the kind of *untrusted generator* whose DEM output must be independently
re-checked by the trusted checker. *Tooling / generator, explicitly outside the trust boundary.*

### 2.6 Higgott–Gidney — sparse blossom / PyMatching (arXiv:2303.15933, 2023)
Fast MWPM decoder for graphlike detector error models; used for Monte-Carlo logical-error-rate
estimation. Relevant only to *empirical* performance experiments, **orthogonal to exact distance
certification** (decoding ≠ proving a distance lower bound). *Different problem; not competing prior
art for the certificate claim.*

### 2.7 Machine-checked QEC: Lean-QEC (arXiv:2605.16523, 2026), Veri-QEC (arXiv:2504.07732), VOQC (Hietala et al., POPL 2021)
- **Lean-QEC**: end-to-end Lean 4 formalization of *stabilizer-code* theory with **SAT-backed,
  machine-checked distance certificates**, motivated precisely by the *trust gap* in unverified
  solver-based distance claims. This is the conceptual template we lift to Floquet codes — and the
  sharpest "are you actually new?" comparison.
- **Veri-QEC**: efficient formal verification of QEC programs/conditions.
- **VOQC**: verified optimizer for quantum circuits (Coq).
*These own machine-checked verification for static stabilizer codes / circuits. Our novelty must be
the move to the dynamical `ker Δ / B` setting, not the idea of machine-checked distance.*

### 2.8 Rodatz–Peham–Kissinger — "Fault Tolerance by Construction" (arXiv:2506.17181, 2026) — *adjacent, must distinguish*
Derives fault-tolerant circuits via **ZX calculus + spacetime fault-equivalent rewrites**, i.e.
correctness *by construction* rather than post-hoc verification, on a spacetime Pauli fault model.
Closest in *spirit* (spacetime faults, construct-don't-just-verify). **Different route:** graphical/
rewrite-derivational vs. our **algebraic GF(2) proof-carrying certificate for periodic measurement
protocols**. Must be cited and contrasted explicitly or a reviewer will say "already covered."

---

## 3. Overlap / departure matrix

For each component of our claim: verdict (NOVEL / PARTIAL / NOT-NOVEL) with the prior art it touches
and the justification.

| # | Component of our claim | Closest prior art | Verdict | Justification |
|---|------------------------|-------------------|---------|---------------|
| 1 | Floquet distance = min-weight undetectable **non-benign** spacetime error | Blackwell–Haah 2510.05549 | **NOT-NOVEL** | This is their theorem verbatim. Our Prop. "D.16" explicitly states agreement *when B = B_BH*. Claim none. |
| 2 | Benign errors form a binary subspace generalizing stabilizers | Blackwell–Haah; (static) Gottesman | **NOT-NOVEL** | Their structural result. We *use* it; `B_stab ⊆ B_max` is just an instance. |
| 3 | Detector / logical linear maps `Δ`, `Λ` over GF(2) | Derks et al. 2407.13826; Stim | **NOT-NOVEL** | DEM is the established circuit-level language; `Δ`,`Λ` are an instance. |
| 4 | Dynamical-code distance depends on syndrome accessibility / bounded inference | Fu–Gottesman 2403.04163 | **NOT-NOVEL** | Their framing; we adopt it as an assumption. |
| 5 | SAT/SMT-checked distance lower bound with proof artifact | Lean-QEC 2605.16523; Veri-QEC | **PARTIAL** | The *technique* (SAT-backed, machine-checked distance) is theirs for **static** codes. Novelty only in lifting the encoded predicate to the spacetime quotient (rows 6–8). |
| 6 | The spacetime quotient `ker Δ / B` as the *certified* harmful-fault object (replacing `S⊥/S`) | Blackwell–Haah (defines distance); Lean-QEC (certifies `S⊥/S`) | **NOVEL (integration)** | Neither side does both: BH define the quotient but do not build a proof-carrying certificate over it; Lean-QEC builds certificates but only over the *static* `S⊥/S`. Promoting `ker Δ / B` to an explicit certificate field is the new object. |
| 7 | Untrusted-generator + trusted-checker architecture for **Floquet measurement protocols**, checker re-deriving `Δ,Λ,B` from the schedule | Lean-QEC (trust-gap motivation, static); Stim (untrusted gen) | **NOVEL (integration), conditional** | The proof-carrying split applied to dynamical schedules is new — **realized now that the checker recomputes the maps from the schedule** (R1 closed; see `AUDIT_soundness_and_gap.md` §1.3). |
| 8 | UNSAT proof of `∃e:|e|<d, Δe=0, R_B e≠0` as the soundness witness, with the `Θ` record-dependent logical term derived intrinsically | Lean-QEC (UNSAT-for-distance, static); BH (benign defn) | **PARTIAL→NOVEL** | The bad-fault formula's *form* mirrors static SAT distance; novelty is the spacetime instantiation incl. correctly deriving `Θ` (omitting it misclassifies harmful measflip faults as benign) and the two time-boundary closures. |
| 9 | Demonstration that `ker Δ / B` is materially tighter than naive `ker Δ` on a real code | — (empirical) | **NOVEL (evidence)** | The Bacon–Shor result `naive 2 < quotient 3` is the concrete payoff; it is the evidence that the quotient *matters*, not just that it is definable. The checker-rederivation hole (R1) is now closed, so this counts. |
| 10 | CEGIS-style *synthesis* of schedules whose certificates pass | "Fault Tolerance by Construction" (different route); SAT synthesis | **PARTIAL / aspirational** | Synthesis-by-search-then-verify is generic; ZX "by construction" is a different and arguably stronger constructive route. Only mildly novel and not yet built — keep as optional, do not headline. |

---

## 4. Where it is explicitly NOT novel (attribution boundary the manuscript must respect)

The paper must state these plainly and cite the owner — every distance/fault claim must trace back
to one of these:

1. **The Floquet distance definition itself** (min-weight undetectable non-benign spacetime error;
   benign = binary subspace generalizing stabilizers) → **Blackwell–Haah (2510.05549)**. Do not
   present `ker Δ / B` distance as our definition; present it as the object we *certify*.
2. **Detector error models** as the circuit-level fault language (`Δ`, `Λ`) → **Derks et al.
   (2407.13826)** and **Stim (Gidney, 2103.02202)**.
3. **Dynamical-code distance / syndrome-accessibility / bounded inference** → **Fu–Gottesman
   (2403.04163)**; Floquet code family → **Hastings–Haah (2107.02194)**.
4. **SAT-backed, machine-checked distance certificates and the "trust gap" motivation** →
   **Lean-QEC (2605.16523)**; verified QEC programs → **Veri-QEC (2504.07732)**; verified circuit
   compilation → **VOQC**.
5. **Constructive spacetime fault-tolerance** (the "construct, don't just verify" idea) →
   **Rodatz–Peham–Kissinger (2506.17181)** — our route is algebraic/certificate-based, theirs is
   ZX/rewrite-based; say so.
6. **MWPM decoding / sparse blossom** → **Higgott–Gidney (2303.15933)** — orthogonal; cite only if
   empirical logical-error-rate plots are added, and do not conflate decoding with certification.

---

## 5. Positioning risks

- **R1 — The trust model isn't (yet) honoured by the checker. [CLOSED]** The `FloquetVerifier`
  *originally* trusted generator-supplied `Δ/Λ/B` and checked everything *relative to them*; an
  adversarial generator could supply fabricated-but-self-consistent maps (e.g. `Δ = I`) and pass on a
  distance-1 schedule. The headline ("untrusted generator + trusted checker") is the paper's main
  selling point, so this gap *was* the existential risk to the contribution. **Closed:** when a
  certificate sets `spacetime_maps=True` the checker now re-derives `Ω, Δ, Θ, Λ` from the schedule
  and validates the closure fields, rejecting a fabricated certificate
  (`DELTA_/LAMBDA_NOT_DERIVED_FROM_SCHEDULE`, `CLOSURE_*`); see `AUDIT_soundness_and_gap.md` §1.3.
- **R2 — "Just Lean-QEC for Floquet codes."** The single sharpest reviewer objection. Mitigation:
  foreground rows 6–8 (the static `S⊥/S` → spacetime `ker Δ / B` lift, the `Θ` term, the two
  time-boundary closures) — these are genuinely absent from the static setting.
- **R3 — "Just restating Blackwell–Haah."** If the paper leads with the distance definition it has
  no delta. Mitigation: lead with the *certificate object + checker + proof artifact*, and treat the
  BH distance as the (cited) semantics the certificate is sound against.
- **R4 — Quotient may not look like it "matters."** If `B = B_max = ker Δ ∩ ker Λ` then
  `benign_quotient(B_max) ≡ detector_logical_distance` by construction, making the `B ⊆ ker Δ ∩ ker Λ`
  check tautological. The non-circular content lives in (i) the intrinsic derivation of `Λ` incl.
  `Θ` and (ii) the separate low-weight UNSAT. This must be stated, or a reviewer reads the headline
  result as circular. The `naive 2 < quotient 3` contrast is what shows the quotient is not vacuous.
- **R5 — "By construction" already covers it.** Mitigation: explicit contrast with
  Rodatz–Peham–Kissinger (algebraic certificate vs. ZX derivation; verification-with-witness vs.
  derivational correctness).
- **R6 — Single example is a Floquetified static code. [CLOSED]** Bacon–Shor's Floquetification risks
  looking like a static code in disguise. Mitigation (DONE): `theta_toy_floquet.py` adds an n=4
  [[4,1,2]] target whose ISG genuinely changes across the period (rank profile [3,3,3,3,3,3] with the
  3rd check alternating `Z1Z2`↔`X2X3` measured alone). `Θ` is nonzero (rank 1) and *load-bearing*:
  the true (Θ-aware) distance is **1** while the Θ-blind distance is **2**, so dropping `Θ`
  over-certifies. Witness `e* = Mflip@t3,m0` has `Δe*=0`, `Λ_pauli e*=0`, `Λ_total e*=[0,1]`. Verifier
  accepts d=1 and rejects d=2 (`DISTANCE_COUNTEREXAMPLE`). Negative tests: `test_theta_negative.py`.
- **R7 — No machine-checkable artifact yet. [CLOSED]** Brute-force + in-process z3 `UNSAT` is not a
  *proof-carrying* artifact a third party can re-check. Mitigation (DONE): `drat_artifact.py` emits an
  exportable **DRAT** UNSAT certificate for the bad-fault CNF (Tseitin XOR chains for `Δe=0`; parity
  vars + OR for `e∉B`; Sinz at-most-(d−1) cardinality) via cadical; the checker re-emits its *own*
  canonical CNF from the re-derived `Δ`/`R_B` and re-runs `drat-trim`, gating on `s VERIFIED`
  (`UNSAT_DRAT_VERIFIED`, else `DRAT_NOT_VERIFIED`). The certificate carries `π_d` in
  `FloquetCertificate.pi_d`. Brute force stays authoritative; DRAT is an independently re-checkable
  witness. Negative tests: `test_drat_artifact.py` (corrupt/truncated/wrong-distance proofs rejected;
  over-claim yields a real SAT counterexample).

---

## 6. Minimum evidence the paper needs (to make each claim defensible)

Targets for the downstream Soundness & Gap and End-to-End Prototype tasks — listed here so they can
aim at the novelty, not duplicated work:

1. **Close the checker-rederivation hole (R1). [DONE]** The trusted checker must recompute `Ω, Δ, Θ, Λ, B`
   from `cert.protocol + frames + transport` and require equality, recording `max_pauli_slot` /
   `ideal_readout` as *checked* fields. Add a negative test feeding a fabricated-but-self-consistent
   `Δ/Λ/B` on a distance-1 schedule and require REJECT. *This is what makes claim-rows 7–9 real.*
2. **An exportable, third-party-checkable proof artifact (R7). [DONE]** DRAT UNSAT certificate for the
   bad-fault CNF, emitted by `drat_artifact.py` and independently re-checked by `drat-trim` against the
   checker's own re-emitted CNF (`UNSAT_DRAT_VERIFIED`). Lean remains future work.
3. **The tightness payoff, audited (R4).** Document and defend `naive ker Δ (2) < ker Δ / B (3) =
   detector_logical (3)` with the `Θ` derivation made explicit, so the quotient is demonstrably
   non-vacuous and non-circular.
4. **A genuinely time-dependent example (R6). [DONE]** The n=4 [[4,1,2]] `theta_toy_floquet.py` target:
   `S_t` changes across the period, `Θ`≠0 and load-bearing (true d=1 < Θ-blind d=2), certified
   end-to-end with negative tests.
5. **Explicit comparison table vs. Lean-QEC and "Fault Tolerance by Construction" (R2, R5).** State,
   per prior tool, exactly what our framework certifies that theirs does not (spacetime quotient,
   record-dependent `Θ`, time-boundary closures) — this *is* the contribution paragraph.
6. **Scope statement.** Distance is certified *conditional on* the finite Pauli spacetime fault
   model and ideal time-boundary closures; this must be stated, not buried (it is honest and it
   pre-empts the "arbitrary CPTP / threshold?" objection).

---

## 7. One-paragraph contribution statement (defensible form)

> We give a proof-carrying certification framework for finite Floquet (periodic Pauli-measurement)
> quantum error-correcting protocols. Building on the Blackwell–Haah characterization of Floquet
> distance as the minimum weight of an undetectable non-benign spacetime Pauli error, and on the
> detector-error-model language of Derks et al. and Stim, we lift SAT-backed machine-checked distance
> certification — established for static stabilizer codes by Lean-QEC — from the static quotient
> `S⊥/S` to the **spacetime quotient `ker Δ / B`**. The contribution is an explicit certificate
> object and a small trusted checker that recomputes the detector and (record-dependent) logical maps
> from the schedule and emits a checkable UNSAT proof that `ker Δ ∩ W_{<d} ⊆ B`, so that an untrusted
> generator's distance claim becomes independently verifiable. We demonstrate that the benign quotient
> is materially tighter than the naive detector kernel on a concrete code (Floquetified Bacon–Shor:
> naive 2 vs. certified 3). We do **not** claim a new distance notion, a new fault model, or a new
> decoder; the novelty is the integration into a proof-carrying certificate for dynamical protocols.
