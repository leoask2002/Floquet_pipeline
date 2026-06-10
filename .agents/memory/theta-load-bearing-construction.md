---
name: Theta-load-bearing Floquet example
description: How to build a minimal Floquet protocol where the record-dependent logical term Theta is load-bearing for the certified distance (so a Theta-blind checker over-certifies). Hard-won; the routing depends on the DECLARED final frame and on transport-witness semantics that are easy to get wrong.
---

# Goal
A worked example proving omitting Theta is UNSOUND: an undetected fault e* with
Delta e*=0, Lambda_pauli e*=0 (Theta-blind: benign) but Lambda_total e*!=0 (truly harmful).
Acceptance: |e*| = d_true STRICTLY below the pauli-dropped distance. d_true=1 vs
pauli-dropped=2 is the cleanest illustration. SHIPPED in `theta_toy_floquet.py`.

# The winning construction (n=4, k=1)
- Code C = [[4,1,2]] = <XXXX, ZZZZ, Z1Z2>; logicals Xbar=X1X2, Zbar in {Z1Z3, Z2Z3} (weight 2).
- Period (4 layers): {XXXX,ZZZZ}, {X2X3}, {XXXX,ZZZZ}, {Z1Z2}, then a closing {XXXX,ZZZZ}.
  The 3rd check alternates Z1Z2 <-> X2X3 (anticommute), so S flows S0 -> S2=<XXXX,ZZZZ,X2X3>
  -> back to S0: genuinely time-dependent.
- Each free check (X2X3, Z1Z2) is measured ALONE (obstruction 2 below).
- Declared Zbar frame BY ISG TYPE: Z2Z3 at S2-type slots (X2X3 in S_t), Z1Z3 at S0-type slots
  (Z1Z2 in S_t). The final slot is S0-type so the declared readout is Z1Z3 = Z2Z3 * Z1Z2; the
  transport's switch-BACK to Z1Z3 absorbs the Z1Z2 generator of S4 whose value IS the free L3
  record -> Theta routes that record into Zbar. e* = the L3 Z1Z2 measflip: Delta=0,
  Lambda_pauli=0, Lambda_total=[0,1]. true distance 1; Theta-blind distance 2.

# CRITICAL, NON-OBVIOUS lessons (these reversed earlier wrong conclusions)
- **Transport-witness semantics.** find_transport_witness_* updates a logical by multiplying by
  an ALREADY-DETERMINED stabilizer of the OLD group S_t (rep = ell + c.S_t commuting with M),
  NOT by the measured operator M. So a frame absorbs record r only when the crossed stabilizer's
  value at that slot equals a FREE record (rho_t(g) = r), not the init-pinned value (rho=0).
- **The routing is FRAME-DEPENDENT, and that is fine.** The "canonical"/forward-transported final
  frame Zbar=Z2Z3 traces back to the INIT-pinned Z1Z2 (rho_1=0) => Theta=0, NOT load-bearing.
  The equally-valid final frame Zbar=Z1Z3 reads the free L3 record => Theta!=0, load-bearing.
  The checker certifies the DECLARED frame; a Theta-blind checker is unsound for that declared
  readout. (Real Floquet logicals ARE products of dynamically-measured outcomes, so Z1Z3 is the
  physically generic case, not a gimmick.) Earlier bruteforce-vs-linear confusion was a red herring:
  what matters is which final frame you DECLARE.
- **Even number of frame switches CANCELS the routing.** If the frame switches out at slot a and
  back at slot b while the record value is unchanged between them, Theta picks up rho twice ->
  1 XOR 1 = 0. The alternate rep (Z1Z3) is only VALID inside one ISG-type window, so a free
  record's dependence is local to its window; you cannot carry it across a type flip to a far
  boundary. => in this 4-qubit code a Theta-routed free record is INHERENTLY tied to the terminal
  readout (it ends up in / adjacent to the pre-readout ISG).
- **Boundary closure tension => use a NOISY final readout.** Sealing via ideal_readout=True forces
  the final layer to read the FULL pre-readout ISG (incl. Z1Z2), which creates an L3-vs-final
  detector that DETECTS the witness (CLOSURE_READOUT_NOT_IDEAL fires otherwise). Resolution that
  ships: max_pauli_slot=L-1 (sound: removes only never-measured terminal Paulis) WITH
  ideal_readout=False (realistic noisy final layer). Then the terminal logical genuinely depends
  on the noisy free record via Theta; true distance 1 is honest. Manuscript framing: certifying the
  REALISTIC noisy-readout distance requires tracking Theta; an idealized noiseless full-ISG readout
  would detect it at the cost of an extra round.

# Three non-obvious obstructions (each killed an earlier attempt)
1. **Single-qubit logical => Pauli distance 1.** A 3-qubit toy with Zbar=Z1 has a weight-1 Pauli
   (Y1@slot0) undetected+harmful (RHS=1), masking Theta. Use a code whose logicals are weight>=2
   so no single Pauli is logical: smallest is [[4,1,2]]/[[4,2,2]] on n=4.
2. **Same-layer product-in-ISG => spatial detector => no weight-1 free record.** Measuring
   {XXXX,ZZZZ,g} with g free: canonicalisation splits X-space into {X1X4,X2X3} whose PRODUCT XXXX
   is predetermined, emitting a SPATIAL detector that pins both records (free direction is weight-2
   in record space). Fix: measure the free generator ALONE.
3. **Single-generator free layers => boundary Pauli window.** Measuring g alone drops a stabilizer;
   without a later full XX/ZZ check a single Pauli escapes (RHS->1). Fix: end the period on a full
   {XXXX,ZZZZ} layer (and seal max_pauli_slot=L-1) so every Pauli slot is followed by a full check.

# How to verify (empirically; do not assume)
- A measflip on record r is undetected iff column r of propagate_records().detectors is all-zero.
- Reconstruct Lambda_pauli = Lambda_total XOR (Theta @ Omega) % 2 to split the two channels;
  B_pauli = kernel_intersection(Delta, Lambda_pauli, N) is the (unsound) Theta-blind benign space.
- Measflips have ZERO Pauli part, so Lambda_pauli . (any measflip) = 0 ALWAYS: an undetected
  measflip with Lambda_total!=0 is necessarily Theta-routed and frame-invariantly so.
- Run scripts from PROJECT ROOT (module imports fail from /tmp).
