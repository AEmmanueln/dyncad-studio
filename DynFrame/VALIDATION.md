# DynFrame — Verification & Validation report

Every analysis and design feature in DynFrame is checked against an independent
reference: a **closed-form / textbook** result, or a **real Autodesk Robot**
run. The checks are executable and reproducible — they live in
`tests/validate.py`, which prints each benchmark with its expected value and
**exits non-zero on any mismatch**:

```
python3 DynFrame/tests/validate.py        # the V&V suite (numbers below)
python3 DynFrame/tests/test_registration.py   # all commands register
freecadcmd DynFrame/tests/freecad_spring_solids.py  # needs FreeCAD
```

This is the same discipline commercial tools rely on; here it is open and you
can run it.

## 1. Cross-checked against Autodesk Robot (the strongest evidence)

A real Robot steel-design export (BS-EN 1993-1:2005/NA, a steel portal building,
sections UB 356×171×57 / 610×229×101 / 203×133×30) is reproduced **to the
digit** by DynFrame's `_ec3_member_check`:

| Member / section | Robot | DynFrame |
|---|---|---|
| Column UB356×171×57 — N_c,Rd | 2577.30 kN | 2577.30 |
| — M_y,c,Rd / M_z,c,Rd | 358.19 / 70.29 kN·m | 358.19 / 70.29 |
| — V_y,c,Rd / V_z,c,Rd | 970.70 / 646.30 kN | 970.69 / 646.24 |
| — class, χ_y, χ_z | 2, 0.94, 0.28 | 2, 0.94, 0.29 |
| — **Eq 6.62 interaction** | **1.07 (fails)** | **1.06 (fails)** |
| Beam UB610×229×101 — N_c,Rd / M_y,c,Rd | 4579.50 / 1024.88 | 4579.50 / 1024.88 |
| — χ_LT (restrained) | 1.00 | 1.00 |
| Beam UB203×133×30 — M_cr / χ_LT (LTB) | 67.04 kN·m / 0.53 | 68.6 / 0.54 |
| — verdict (overloaded) | fails (M/M_b ≈ 3.5) | fails |
| Torsion (6.2.7) — V_pl,T,Rd | 920.84 kN | 893 (−3 %, warping) |
| Shear–moment (6.2.8) — V_pl,web (UB356) | 646.3 kN | 646.24 |
| — M_y,V,Rd at V = 500 kN (ρ = 0.300) | — | 334.7 kN·m (hand 334.7) |

Matching Robot's beam-column interaction and LTB uses the Steel Code Check's
**LTB-susceptible** and **LTB load-position** options. The 3 % difference in
the torsion row is open-section **warping**: Robot runs a full thin-walled
analysis, and DynFrame's *member* code check uses St-Venant torsion alone.
Warping is now covered by its own **Warping Torsion** command, which solves
E·I_w·θ'''' − G·I_t·θ'' = 0 in closed form for the standard cases (the
torsional bending length for this very member is a = 2.92 m, which is why a
6 m member sits in the transition zone where the two differ) — but that is a
separate check, not yet folded into the member utilisation.

## 2. Validated against closed-form / textbook results

- **Static FE** — cantilever/simply-supported/fixed beams, both planes, all six
  force components and load-case superposition, exact (wL⁴/8EI, 5wL⁴/384EI,
  wL²/8, wL²/12); bar loads exact (PL³/3EI, PL, UDL, triangular); releases give
  the propped cantilever (wL²/8), and a **semi-rigid end spring** reproduces
  both limits (wL²/8 as S → 0, wL²/12 as S → ∞) with the closed-form
  5wL²/48 and wL²/24 at S = 4EI/L to 1 part in 10⁶. **Axis convention**: the element triad follows
  the drawn profile, so a gravity-loaded IPE 300 beam deflects PL³/3EI_strong
  (0.1590 vs 0.1588 exact, moment in Mz = the EC3 major axis) and a horizontal
  load gives PL³/3EI_weak (2.1070 vs 2.1069) — a 13× stiffness ratio caught to
  three figures in both planes, for beams and columns.
- **Modal** f₁ = (1.875²/2π)√(EI/ρAL⁴) to 4 figures; **buckling** P_cr = π²EI/(2L)²
  (ratio 1.000); **P-Δ** the 1/(1−P/P_cr) amplification.
- **Buckling lengths** — the five classic end conditions, each the same
  column with only its supports changed, driven through the whole chain
  (build → solve (K+λK_g)φ=0 → Ncr = λ·N → invert Euler): fixed-free
  **2.0000** (exact 2), pinned-pinned **0.9997** (1), fixed-pinned **0.6984**
  (π/4.49341 = 0.69926), fixed-fixed no sway **0.4981** (0.5), fixed-fixed
  free to sway **0.9997** (1) — worst error 0.37 %. An HEB 200 cantilever,
  whose I_maj/I_min is 2.76, returns k_y = k_z = 2.000 from two *different*
  modes, which is the answer its end conditions demand; reading both axes
  from the one mode would have called the strong axis 3.32. Both consumers
  are checked to honour them: the same 350 kN 4 m column group is sized
  **HEA 160** on a typed k=1.0 and **HEA 240** once the member's own k=2.5
  is used, and an HEB 200 cantilever goes from U=0.219 to U=0.408.
- **Dynamics** — time-history (Newmark-β) DAF = 2.0, period T₁, heavy-damping
  static limit; modal superposition to 0.5 %; a recorded accelerogram to the
  digit; **CQC** ρ=1 identical / →0 separated; response spectrum S_a→PGA,
  resonant peak PGA/2ζ; **pushover** reproduces the plastic-collapse loads to the
  newton (8/6/4 M_p/L, 3/2/1 hinges).
- **Plates/shells** — simply-supported plate w_c=0.00406qa⁴/D (ratio 0.996),
  Timoshenko moment M=0.0479qa² (0.99); Wood-Armer corner cases; principal-moment
  direction exact.
- **Section engine** reproduces published tables (IPE 300 A/I/W_el/W_pl/I_t/I_w;
  rectangle shape factor 1.5); **full EC3 check** classifies, picks buckling
  curves, LTB reduction, Annex-B interaction, and the **6.2.8 shear–moment**
  reduction (reduced W_pl at high web shear, to the hand calc); the **detailed
  station-wise check** evaluates the simultaneous force state along the member
  and picks the governing position (verified: a linearly varying moment governs
  at the max-moment end, x = 1.00 L, not a blend of maxima; a solved SS beam
  governs at 0.50 L with the **ratio diagram** 0→max→0 along the member); the
  **section optimiser** returns the lightest family member that passes —
  verified against the invariant that every lighter size fails; **code group
  design** sizes a group for its governing member (verified: the proposed size
  passes both members, every lighter size fails the loaded one, and the
  sections are applied).
- **Design** — EC2 slab reinforcement (≈757 mm²/m), punching (util 1.50), beam
  (K=0.137, A_s≈1486; shear A_sw/s≈682), column N-M (M_Rd=246 at N=960 kN),
  slenderness (λ=52, M₂≈48), biaxial (a=1.25), pad footing, combined footing;
  EC5 timber (f_m,d, buckling k_c=0.285); EC6 masonry (f_k=4.06, Φ Annex G);
  EC9 aluminium; AISC 360 (F_cr=306.9, φP_n=2762); connections (bolt
  94.1/88.3/141.1 kN, weld 233.7 MPa; **end-plate joint** T-stub modes
  412.5/248.5/282.2 kN with the thick→mode-3 / thin→mode-1 flips, the 6.2.7.2
  row allocation M_j = 90 kN·m exact, and a UB356 joint's V_wp,Rd / F_c,fb to
  the digit; the **6.3 stiffness chain** k₃/k₄/k₅/k₁₀ → k_eq → S_j,ini =
  15 557 kN·m/rad, every coefficient to 1 part in 10⁵, with the 5.2.2.5
  classification and its braced/unbraced limits); EN 1990 combinations exact;
  SLS deflection.
- **Moving load with releases / springs** — a two-span girder gives the
  classic continuous envelope (0.203 PL); releasing the internal connection
  takes the released span to exactly PL/4 with **zero moment at both its
  ends**, and softening the centre support on a spring walks the girder
  monotonically to a single 2L simply supported span, reaching 99.2 % of its
  PL/4 at k = 0.05 N/mm against the beam's own 46.7 N/mm centre stiffness.
  (Before this, the live-load model ignored releases and springs entirely, so
  all of these gave the identical continuous answer.)
- **Plastic N–M interaction (6.2.9.1)** — a = 0.38402 and the web resistance
  to the hand calc; no reduction below the 6.2.9.1(4) thresholds; past them
  M_N,y/M_pl = 0.51733 and M_N,z/M_pl = 0.89670 at n = 0.582, both the code
  expressions exactly, monotonic in n and never above M_pl. The reported
  utilisation stays meaningful rather than becoming the raw criterion: 0.5 at
  half the plastic moment (not 0.25, which the α = 2 expression alone would
  give) and exactly 1.0 at the limit, verified on a stocky HEB 200 where the
  reduction genuinely bites — a load the linear sum would have called
  over-stressed at 1.0+. 118 catalogue section/load cases exercise the
  reduction; non-I and Class 3/4 sections keep the linear sum and report it.
- **Class 4 effective widths (EN 1993-1-5)** — k_σ and ρ to the code tables
  at every tabulated anchor; an IPE 400 at S235 (Class 4 in pure compression)
  gives ρ_w = 0.93229 and A_eff = 7850.59 mm² to the hand calc, while its
  W_eff stays equal to W_el because that same web is fully effective in
  **bending** — the distinction the two stress states demand; a slender welded
  girder loses 41 % of its area and 20 % of its modulus with a 52 mm centroid
  shift, and its W_eff is rebuilt independently from the hole bookkeeping to
  1 part in 10¹². The member check uses them, so N_c,Rd for that IPE 400 is
  now 2.8 % below the old gross-property answer, while a Class 1/2 section
  (and the Robot cross-check figure of 2577.30 kN) is untouched.
- **Warping torsion** — the closed-form solution satisfies the governing
  equation G·I_t·θ′ − E·I_w·θ‴ = T to 1 part in 10¹² at every station, meets
  θ′(0) = 0 at the warping restraint, and integrates to the stated θ(L) to
  1 part in 10⁹; it reproduces both asymptotes — T·L/(G·I_t) for L = 200a
  (pure St-Venant) and T·L³/(3E·I_w) for L = a/50 (a pure warping cantilever)
  — with |B| = T·a·tanh(L/a) and the σ_w / τ_w expressions consistent with the
  I_w = I_z·h_m²/4 used for M_cr.
- **Footfall** — the resonant branch reproduces the SDOF identity
  a = ω²(F/k)/2ζ exactly and scales correctly with damping and the mode
  factors (R = 11.79 for F = 100 N, ζ = 3 %, M_e = 20 t); the impulsive rms
  matches numerical quadrature of v·e^(−ζωt)·sin(ωt) itself to 1 part in 10⁵
  and reduces to v/√2 at zero damping.
- **Fatigue (EC3-1-9)** — Δσ_D = 58.945 / Δσ_L = 32.377 for category 80, the
  curve through 2×10⁶ cycles at the category, the m = 3 and m = 5 branches
  meeting exactly at 5×10⁶ and the cut-off exactly at 10⁸, N(160) = 250 000,
  N(40) = 3.475×10⁷, γ_Mf scaling as 1/γ³, and Palmgren-Miner
  D = 1.3766 = 0.4 + 0.9766.
- **Pile groups** — the rigid-cap distribution satisfies ΣP = N, ΣP·x = M_y and
  ΣP·y = −M_x exactly (4-pile and biaxial 3×2 grids), gives 600/400 kN for
  2000 kN + 600 kN·m at ±1500, shares pure axial load equally and puts piles
  into tension under a large moment.
- **Composite beams (EC4)** — E_cm to Table 3.1; b_eff with both the L_e/8 and
  b_i branches; stud P_Rd = 81.66 kN (shank) against 83.13 (concrete) with the
  α = 1 / 0.2(h_sc/d+1) / 0 branches; an IPE 400 + 120 mm C30/37 slab gives
  x = 67.39 mm and M_pl,Rd = 820.0 kN·m (bare steel 439.6), a thin slab drives
  the plastic neutral axis 32.95 mm into the **web** for 589.0 kN·m with
  compression = tension to 1 part in 10⁹, and full shear connection needs
  35.07 studs per half span — every figure the hand calc.
- **Harmonic (FRF)** — a tip-loaded cantilever resonates at its exact
  f₁ = 16.18 Hz with DAF = 9.70 (≈ 0.97/2ζ, the mode-1 share of the static
  tip deflection), flattens to 2.48 (≈ 1/2ζ) at ζ = 20 %, and reads 1.015
  well below resonance.
- **Seismic (EC8)** — all four design-spectrum S_d(T) branches to the hand
  calc; the **lateral force method** gives F_b = S_d(T1)·m exactly on a
  2-storey column (T1 = C_t·H^¾ on the plateau), split F_b/2 per level by
  eq 4.11, into a ready load case.
- **Load generators** — EN 1991-1-3 **snow**: μ₁ = 0.8/0.8/0.533/0.4/0 at
  0/30/40/45/60°, the C_e and drift scaling, and a 26.6° rafter → 2.1466 N/mm
  (s·spacing·cos α), with a 70° roof shedding its snow entirely; **cladding
  area loads**: a 6×4 m panel at 2.5 kN/m² transfers exactly 60 kN with the
  textbook two-way (2.5 / 3.333 N/mm) and one-way (7.5 / 5.0 N/mm) values,
  and triangles, skewed quads and tilted roof panels conserve the total to
  1 part in 10¹².
- **Plates on elastic foundation** — a free raft on Winkler springs under
  uniform pressure settles w = q/k uniformly (0.2000 mm exact), independent
  of plate stiffness, with no nodal supports.
- **Building physics** — EN ISO 6946 U-value, Glaser condensation, EN ISO 13786
  thermal mass, 2D thermal bridge, EN 1991-1-2 fire vs the erf solution.

## 2b. Large models: the banded solver

A dense eigen solve is O(n²) memory, which put a 385-member building out of
reach (1.4 GB) and a 1400-member one at 18.9 GB. `dynframe_solver.py`
renumbers by reverse Cuthill-McKee and factorises only the **band**; a
building's connectivity is local, so the half-bandwidth stays at 47 whatever
the length and the cost becomes near-linear:

| bars | dense would need | banded |
|---|---|---|
| 382 | 1416 MB | 5.5 s, 95 MB |
| 697 | 4.7 GB | 28 s, 131 MB |
| 1397 | 18.9 GB | 153 s, 212 MB |

- The **static** solve keeps assembly triplets rather than a dense n×n
  array and bands them above a crossover, taking a 3497-bar frame from
  3071 MB to **166 MB** (and 15.9 s to 5.3 s). Dense and banded agree to
  1e-8 on the solve, 1e-9 on the settlement block and on K·x; a negative
  append (how the tension-only iteration removes a member) subtracts
  exactly; a clone (the P-Δ geometric stiffness) leaves its parent alone;
  and a full RunAnalysis cantilever gives 42.85700 mm either way.
- **Insert Frame** — the catalogue is checked to reach every one of the 209
  sizes exactly once, and each one round-trips back to its own family, so a
  size library the picker cannot see fails the suite rather than shipping.
  `_frame_axes` matches the analysis triad exactly on seven directions, so
  the panel and the solver mean the same section orientation; `_align_twist`
  lands the section's local Y on the target to 9.8e-16 over 200 random
  axis/target pairs, and returns nothing (rather than a wrong angle) for a
  target running along the member. Merging is checked on a four-line chain
  shuffled and half-reversed (one run), an L (two), a T (the through run
  merges, the branch does not), three collinear lines from one node (left as
  drawn, not half-merged), and for idempotence. The panel itself is built
  against a recording Qt stand-in in `tests/test_panel.py` — real about
  state, permissive about drawing — which asserts the field rows come out
  as *Placement, Category, Standard, Family, Size, Material, Appearance,
  Rotate, Offset A, Offset B, Align* in that order, that the cascade works
  both ways (picking CHS 88.9x4.0 walks all four combos back to it), that
  the zoom row reaches the 3D view, and that the enabling rules hold. It also
  drives **live placement** against a fake document: three clicks (one
  repeated) plus a click on empty space leave exactly two members where
  reading the live selection would have left one; Remove takes back the last
  placement, or a named one by the line it sits on; two collinear picks under
  Merge leave one member spanning both; changing the size or rotation re-makes
  what is already standing; Cancel takes everything back and OK keeps it. The
  straight-edge filter is checked on a 90° arc of radius 1000 (length 1570.8,
  chord 1414.2), which is refused rather than placed as a 1414 mm straight
  member. The **alignment point** is checked against the placement code
  itself: for all nine anchors the point the pad draws is exactly the
  negative of the translation `apply_align` applies, the outline is confirmed
  bounding-box-centred (a channel is not symmetric about its centroid, so
  centring on that would put the anchors off the section), and the offsets
  are confirmed to move the line rather than the section. All **93
  appearances** are range-checked on colour, highlight and transparency, with
  the finishes that should read as glass asserted transparent and the
  polished ones asserted shiny; `_apply_look` is driven against a view object
  that refuses transparency, to confirm it still sets the colour.
- **Toolbar groups** — `tests/test_registration.py` asserts every one of the
  16 dropdowns points at commands that actually exist (a group naming a dead
  command renders as a broken dropdown, which the icon and class checks can't
  see, because a group writes `_icon(self.ICON)` rather than a literal), that
  no command is in two groups, that every group's icon file is present, that
  the toolbar stays at 30 buttons or fewer, and that all 99 commands are
  still reachable from a menu or a group — resolving the menu list variables,
  including the ones built by adding lists together. It also checks the
  *names*: a dropdown's name is all a user sees of it until they open it, so
  each must be present, capitalised, under 28 characters, distinct from every
  other group's, carry a real tooltip, and hold at least two commands — a
  one-command dropdown is not worth collapsing. The bars themselves must be
  uniquely named for their stage of work rather than left as "Toolbar 3".
- **Rolled sections carry their root fillets**, so A, I, W_el and W_pl match
  the catalogue rather than a sharp-cornered idealisation. Nine IPE/HEA/HEB
  sizes against published A, I and W_pl: **worst error 0.04 % on area, 0.04 %
  on I, 0.10 % on W_pl**. All thirteen UB sizes return the mass in their own
  name to within 0.68 % (the residual is the name's rounding — 305x165x40 is
  really 40.3 kg/m). The radii were *recovered* from the area gap and then
  confirmed against it: an IPE 300 is 5188 mm² sharp against the catalogue's
  5381, and 4(1−π/4)r² = 193 gives r = 14.99 where the catalogue says 15.
  The same radius reaches **Table 5.2** — the web is c = h − 2t_f − 2r, the
  dimension catalogues print as *d*, and every IPE *d/t_w* matches the
  published figure to 0.03 — and **EN 1993-1-5**, where IPE 600's web
  reduction becomes ρ = 0.9392 instead of 0.8892.
  - Classification was also wrong in **pure compression**: α came from the
    axial force alone, so a uniformly compressed web read α ≈ 0.845 instead
    of 1 and an IPE 600 column classified **Class 2 where c/t = 42.8 puts it
    in Class 4**. Uniform compression is now its own regime; the series
    IPE 200/300/400/500/550/600 gives class 1/2/3/3/4/4 against the
    33-38-42 ε limits exactly.
- **Shear areas** follow EN 1993-1-1 6.2.6(3) and are checked against
  published A_v,z on seven IPE/HEA/HEB sizes — **worst 0.10 %** — and term by
  term against `A − 2b t_f + (t_w + 2r)t_f`, so the formula is pinned and not
  just the answer. The `(2r)t_f` had been left out: on an IPE 300 the fillets
  are **321 mm² of shear area, 15 % of it**. Shear parallel to the flanges is
  now the clause's `A − h_w t_w` rather than the two flange rectangles (3404
  against 3210 mm² for an IPE 300). A hollow box splits `A·h/(b+h)` and
  `A·b/(b+h)`, which are asserted to add back to A; a CHS gets 2A/π.
- **The whole computed pipeline, with the published values switched off**,
  lands within **1.4 %** of catalogue A, I, W_pl, I_t *and* A_v,z on the three
  fully-published UB sections — geometry, integration, torsion solve and
  shear clause together, with nothing to lean on.
- **Springs** — the rate G d⁴/(8D³n) is checked against Castigliano on the
  wire's torsional strain energy (**1e-12**, three springs); Wahl and
  Bergsträsser agree to 1.4 % over index 4–12 and both tend to 1; the surge
  frequency's identity f = ½√(R/m) is checked to be the fixed-fixed standing
  wave c/2L on a steel rod, which is why it gives 181 Hz where the commonly
  quoted constant gives 1.8; the torsion-spring rate E d⁴/(64 D n) is E I/(πD n)
  to 1e-12. The **disc spring** is the striking one: bisecting numerically for
  the h₀/t at which the coded force curve first turns over gives **1.4142**
  against the theoretical √2 — a formula reproducing a threshold it was not
  given is what says it is the right formula.
- **Shaft** — PL³/48EI, PL/4 and PL²/16EI all to **1e-12**; a stepped 40/30
  shaft bracketed by the two uniform ones; and **Maxwell–Betti to 1e-12**
  (load at 150 read at 430 equals load at 430 read at 150) — a property no
  closed form is needed for and nothing but a correct assembly passes. A
  shaft on one bearing is refused as the mechanism it is.
- **Shaft Component Generator** — the Timoshenko-beam engine behind the
  generator, checked against every closed form it has one for and against
  the older shaft solver above where it has none.
  - The four textbook beams: simply supported central load **PL³/48EI**,
    moment PL/4 and end slope PL²/16EI; full UDL **5qL⁴/384EI** and qL²/8;
    cantilever end load **PL³/3EI**, tip slope PL²/2EI and root moment PL;
    cantilever end moment **ML²/2EI** — all to 1e-7. A *Common Load* of the
    same total over the same span gives the identical deflection, because it
    is the same load quoted as a force rather than a rate.
  - The UDL is the telling one: it only comes out at 5qL⁴/384EI if the
    distributed load becomes the element's **consistent nodal loads**,
    fixed-end moments included. Lump it at the nodes instead and the answer
    is low.
  - **Torsion** TL/GI_p and τ = T/W_p; a single torque with nothing
    resisting it is flagged rather than solved.
  - **Shear displacement ratio** β = 1.18: the extra deflection matches
    βPL/4GA to 0.2 % and it is **36 % of the bending deflection on a
    200 × 80 shaft and 0.09 % on a 2000 × 40 one** — which is why the box
    exists. Switched off, Φ = 0 and the element stiffness is the
    Euler–Bernoulli 12EI/L³, 6EI/L², 4EI/L, 2EI/L **exactly**.
  - **Self weight** against a load worked out the long way round — kg/m³ to
    kg/mm³, times the area, times 9.81 m/s² — so it never touches the
    tonne-millimetre units the solver uses and the two routes have to meet.
    They did not at first: the factor was out by a thousand, and a 50 mm bar
    on a 1 m span was sagging 31 mm instead of 0.031.
  - **A step in diameter is exact, not convergent.** Every section end is a
    station and each element takes its properties at its own **midpoint**, so
    a 40/30 stepped shaft gives the Castigliano answer (P/4E)(a³/3)(1/I₁+1/I₂)
    to 1e-8 at 2, 4, 20 and 200 divisions alike. Averaging the two end
    stations instead — which is what it did first — blends the two diameters
    into the element next to the step, where the moment is largest, and
    leaves the answer **1.2 % stiff at the default 200 divisions and still
    0.1 % stiff at 2000**.
  - At the step itself the station reports the **thinner** side. The moment
    is the same either way, so the stress is higher on the thin one — 241 %
    higher at a 40/60 step — and that is the number a shaft has to be
    checked against.
  - **Volume integrated exactly**: cylinder, cone frustum, stepped shaft,
    hexagonal prism and a part-depth bore all to **1e-12**. The area is
    quadratic between breakpoints, so three-point Gauss on each span is the
    exact answer rather than an approximation; the cone contributes
    πh/12 (D₁² + D₁D₂ + D₂²) and not the mean-diameter cylinder it is often
    mistaken for, which is 7.7 % out on a 60/20 cone.
  - **Stresses**: bending M/W with W = I/(D/2); tension N/A; τ_max against
    **VQ/It to 1e-12** solid and hollow, and the familiar 4V/3A on a solid
    circle; HMH √(σ²+3τ²) and Tresca-Guest √(σ²+4τ²), with Tresca always the
    higher of the two; and the ideal diameter put back through 32M/πd³
    returns the 50 N/mm² it was solved for.
  - **Polygon sections** from exact integration of the polygon, not a
    recalled coefficient: a square's I is a⁴/12 **exactly**, a hexagon's area
    1.5√3 R², and I climbs monotonically to 99.9997 % of the circumscribed
    circle's πR⁴/4 by 2000 sides.
  - **Against the other solver**: with the shear box off, the uniform,
    two-step, three-step and hollow shafts agree with the workbench's older,
    separately written Euler–Bernoulli shaft solver at every station to 2e-6
    relative. Two unrelated assemblies agreeing is the only real evidence
    either is right.
  - **Maxwell–Betti to 1e-9** on the new solver too, and the support
    reactions carry the applied load exactly in both planes for point,
    inclined and distributed loads.
  - **The diagrams**: all ten series come back the length of the station list
    with the right unit, and integrating the shear diagram reproduces the
    moment diagram — by the rectangle rule to 8e-11 under point loads, where
    the shear is constant in each element, and by the trapezoid to 7e-10
    under a distributed load, where it is linear. That is also what pins down
    the convention: at an interior station the value reported is the one just
    to the **left**, because at a point load the two sides genuinely differ
    and averaging them would erase the step the diagram exists to show.
  - **The panel itself** is built against a recording Qt stand-in
    (`tests/test_shaft_panel.py`): the three tabs in the generator's order,
    the section and bore toolbars swapping with the drop-down, the feature
    rules per section kind, one feature per edge, the edit dialogs asking for
    the right fields for each section kind and each load, loads snapping to
    position markers, the ten graphs with planes only where they mean
    something, both previews and all 22 graph series drawing without a single
    error, and OK putting the solid and the two sheets in the document while
    Cancel leaves it untouched.
  - **Not validated**: the cut geometry of the features. A chamfer, groove,
    keyway, wrench opening and through hole are cut as real solids, but
    whether each matches its standard's dimensions is not checked — the
    panel takes one size per feature. A **fillet** is recorded and not cut,
    because it needs the two faces it runs between; a **thread** is recorded
    and not cut as a helix. Both say so rather than drawing a plain cylinder
    and calling it threaded.
- **Spur gears** — involute inverse round-trips to 1e-14; an unshifted pair
  gives a_w = m(z₁+z₂)/2 and α_w = α to 1e-12; undercut limit **17.097**
  teeth (textbook 17); a shifted pair satisfies inv(α_w) = inv(α) +
  2(x₁+x₂)tanα/(z₁+z₂) to 1e-12; tooth thickness is m(π/2 + 2x·tanα) at the
  reference circle to 1e-12, falls monotonically outwards and is undefined
  inside the base circle; contact stress is checked to *be* the Hertz line
  solution at the pitch point.
- **Spur gear generator** — the engine behind the component generator, each
  item against a construction that shares no code with it:
  - `inv()` inverted over 0.01–1.41 rad, worst round trip **7.2e-15 rad**.
  - The working pressure angle satisfies its own defining equation to
    **2.1e-17** across external *and* internal pairs.
  - **a·cos α_t = a_w·cos α_wt to 0.0e+00** — the statement that the base
    circles do not move when the centres do, which is what a profile shift
    *is*.
  - The transverse contact ratio equals the path of contact over the base
    pitch to **0.0e+00**, built here from the two tangent lengths rather
    than read from the engine.
  - **A 30/30 pair balances its specific slips at x₁ = x₂** (0.300000), and
    the two slips there are equal to 1e-6 — a symmetric problem must not get
    an asymmetric answer. An 18/54 pair equalises them to 1e-4 with the sum
    preserved to 1e-9.
  - The **base tangent length** is (k−1) base pitches plus the base tooth
    thickness to **2.0e-16**, and m = 1, z = 20 over 3 teeth gives
    **7.660439 mm** against the published **7.6604**.
  - The **pin centre circle** matches a circle nestled into the tooth space
    by brute force — scan, golden-section refine, bisect on the fit — to
    **3.6e-16** over spur, helical, odd and corrected gears. The recommended
    pin runs 1.68–1.77 modules, the ~1.7 the pin tables give, and is derived
    (α_M = α_t + π/2z − 2x·tanα_n/z) rather than tabulated.
  - **ISO contact stress / direct Hertz pressure = Z_ε·Z_β·cos β_b·
    √(cos α_wt/cos α_t) to 2.2e-16.** The two routes are one stress, not two
    opinions, and the panel checks this on every run.
  - **AGMA's Z_I is the Hertzian geometry at the pitch point**, so on a spur
    gear AGMA's contact stress *is* the Hertz pressure to the digit, and on a
    helical one differs only by √(m_N·Z_R·cos β_b) — verified to **3.3e-16**.
  - ISO and AGMA on the same pair give **1204.54** and **1338.13 N/mm²**, an
    11.1 % difference: the contact-ratio credit ISO gives and AGMA does not.
    DIN returns ISO's number *and the notes say so*.
  - **Z_H = 2.4946** against the textbook 2.495. **Z_E = 189.81** at
    E = 206000, which is ISO 6336's 189.8, *and* **191.65** at E = 210000,
    which is the older 191.6 — the same formula at two values of E, checked
    both ways so one remembered number cannot stand in for the formula.
  - **K_v = 1.4203** at ISO grade 11 and 5 m/s against AGMA's chart ≈1.42,
    and K_v **rises** as the ISO grade coarsens (1.077 → 1.420 over grades
    6–11). This ran *backwards* once — AGMA's Q_v counts the opposite way to
    the ISO grade — so the direction is asserted, not just the value.
  - The tooth thickness measured off the **generated outline** agrees with
    the involute formula to **1.2e-04** over six gears at three radii each,
    including 14.5° and 25° teeth. Measured *above* the reference circle on
    purpose: there the thickness is half the circular pitch whatever the
    pressure angle, so a check there passes even on a profile built from the
    wrong angle — and the suite asserts that the wrong unit moves it by
    **41 %**, so the check is a check.
  - A pair whose path of contact comes out **negative** is reported as
    impossible in words — along with a tip circle inside its own base circle
    and a tip shortening of whole modules — rather than printed as a contact
    ratio of −8.8181. A sane internal pair raises nothing.
- **V-belt generator** — the engine behind the component generator. The
  rating side is table data, so the question is whether the tables were
  read correctly; the geometry side is computed, so the question is whether
  it is right. Both are answered by a second construction rather than by
  inspection:
  - **The published rating tables are a closed form, and the fit was the
    audit.** The ISO 5292 form
    `Ps = (C₁ − C₂/d_p − C₃(d_p n)² − C₄·lg(d_p n))·d_p n` is linear in
    C₁…C₄ once you write v = d_p n, so fitting it is least squares. Four
    coefficients a section reproduce **14,106 published values across 21
    sections to a worst error of 0.0060 kW**, against tables printed to
    0.01 kW. That is also how the extraction was checked: a misread cell
    shows up as a 70 kW residual, not a plausible one, and that is how
    three pages of split-digit damage — `11.07` laid down as two touching
    text runs `11.` and `07` — were found. Residuals fell from 77 kW to
    0.005 kW when the runs were merged.
  - **3V, 5V and 8V would not join, and they are exactly the three quoted
    on effective rather than datum diameters.** A fixed offset of 1.2, 2.6
    and 5.0 mm collapses them onto the same form at 0.005 kW. The tables
    hand back the effective-to-pitch difference they were built with
    (0.6, 1.3, 2.5 mm a side) — the misfit was information, not noise.
  - **A CAD vendor's formula and a belt maker's measured table are the
    same function.** Autodesk's `c₁ = 5/4(1 − 5^(−β/180))` reproduces the
    maker's published arc-of-contact table at **all 16 rows to 0.0051**,
    which is the table's own two decimals, and is exactly 1 at β = 180° —
    the formula carries its own reference condition instead of relying on
    a table being normalised. The table's own β column is the **exact**
    `180 − 2·asin((D_d−d_d)/2C)` to 0.49°, while the small-angle form the
    same manual uses on another page is out by **11.1°**, so the exact one
    is what the module computes.
  - **The trajectory is stated twice and agrees twice.** `belt_path` takes
    its length from `sqrt(L² − D²)` and `r·wrap`; `belt_outline` takes it
    from the distance between tangency points it derives from the tangency
    condition. Over five layouts — two pulleys each way round, three with
    an outside idler, three with a reversing idler, four — the outline's
    segments **meet end to end to 0.0e+00 mm** and **sum to the solved
    length to 0.0e+00 mm**, run by run. The two share the run directions
    and nothing else. This is also what the builder draws from, so the
    picture and the solid cannot flatter a trajectory the engine got
    wrong.
  - **The turning invariant is a guard, not a test.** A closed plane curve
    that does not cross itself turns through exactly one revolution, so
    Σσ_j·wrap_j = ±2π for every valid belt. A pulley wrapped from the
    wrong side still solves — the tangents are real, the loop closes to
    0.0e+00 mm, the two length constructions still agree — and what it
    closes into is a **figure of eight**, whose turning comes out
    **−7.1e-17 revolutions** instead of one. `check` reads this before it
    reports anything and stops there, so nothing below the geometry is
    quoted for a curve that is not a belt. A two-pulley test cannot give
    you this.
  - **Non-interference is a separate condition, because the solver cannot
    know about it.** `belt_path` asks only whether a common tangent
    exists, which it does whenever neither circle *contains* the other. A
    50 and a 100 mm-radius pulley at **51 mm centres** passes every test
    the trajectory can make — real tangents, a loop that closes, exactly
    one revolution of turning — and the small pulley is inside the big
    one. So `interference` is checked separately, on the **rim** radius
    (d/2 + h_d) rather than the datum diameter the ratings are quoted on,
    and it passes two pulleys that just touch rather than rejecting them
    too.
  - **The shortest belt that fits is computed, not estimated.** Bisecting
    for the innermost wrappable slide position lands on the closed form
    for two pulleys that just touch to **0.0e+00 mm** (788.0653 mm for
    r = 50 and 100), and adding the 2.80 mm the SPA rim stands proud of
    its datum circle opens the centres by **exactly twice it**. That is
    the number quoted when a chosen belt will not go round: "no" is worth
    little without "the shortest that fits is this".
  - **Fitting a standard length has three outcomes and they are kept
    distinct.** *Exact* — a pulley slid, the 1282 mm belt hit to
    **2.2e-10 mm**. *no_slide* — every pulley fixed, so the geometry keeps
    its 1277.5 mm and the standard length is only the nearest on the
    shelf, which the panel says. *too_short* — refused, with the real
    minimum quoted, and the check **stops** rather than rating a drive
    that cannot exist.
  - **The groove angle is per section, and it is not cosmetic.** 34°
    classical, 36° narrow, 38° wedge, with a cogged variant following the
    section it is cut from. The capstan relation divides the friction
    coefficient by sin(β/2), so at 180° of wrap the tension ratio is
    **5.58 behind 34° against 4.68 behind 38°** — a 19 % difference that
    one number for every section would carry silently.
  - **F₁ − F₂ = F_p = P/v holds for every tension factor from 1.0 to
    3.0, to 1e-9 N.** The first version multiplied *both* sides by k₁,
    which keeps the ratio and breaks the difference: a drive built that
    way transmits k₁ times the power it was asked for and says nothing.
    At k₁ = 1 the slack side sits exactly at the point of slipping; above
    it the ratio across the belt falls **below** the capstan limit, which
    is the grip in hand that tensioning buys.
  - **The slip curve was measured off the source image, not recalled.**
    Frame rows [7, 249] and columns [58, 447]; one pixel is 0.00206 in φ
    and 0.0248 in slip; 317 blue columns resampled at 0.05 intervals. The
    curve goes vertical at **φ = 0.652**. Through the capstan relation
    that is an effective coefficient of 0.496 at 180° of wrap, so 0.161
    behind a 38° groove — rubber on cast iron. The chart is *consistent*
    with the mechanics; it is not derived from them, and this is a sanity
    check, **not a proof**.
  - **The source's own worked example, every step.** Compressor, 3.75 kW
    at 1750 rev/min, 8 h/day, 2:1: Ks 1.30 (1.3), Pd 4.88 (4.88 kW),
    L_d′ 1047.5 (1047.5 mm), C 295.3 (295.4 mm), Ps 2.15 (2.16), Pa 0.37
    (0.37), c₁ 0.955 (0.96), c₃ 0.89 (0.89), Kc 0.850 (0.85), Pc 2.14
    (2.15 kW), **3 belts as printed**. The centre distance is 0.1 mm off
    because the manual solves a quadratic approximation there and this
    inverts the exact length.
  - **All three load types resolve the same triple to 1e-9**, and each
    refuses rather than assuming when the two figures it is named for are
    not both given.
  - **Against two routines written earlier, independently, in a different
    parameterisation.** `_belt_geometry` and `_belt_tensions` predate this
    module and neither calls the other. The multi-pulley solver agrees
    with the first to **4.5e-13 mm** on length and wrap over four
    geometries, and the new tension routine agrees with the second to
    **0.0e+00 N** on T₁, T₂, T_c and the ratio over three load cases.
  - **The 21 rating pages were assigned by data, not by reading
    headers.** Each was verified against the minimum pulley diameter
    published *separately* in another table — Z at 45 and ZX at 40, A at
    71 and AX at 63, B at 112/BX 90, C at 180/CX 140, D 315, E 450, SPZ
    63/SPZX 56, SPA 90/SPAX 71, SPB 140/SPBX 112, SPC 224/SPCX 180, 3V 63,
    5V 140, 8V 315. **21 of 21 verified.**
  - **The standard lengths identify their own column.** Narrow sections
    through `L_a − L_d = 2π·h_d` (13/18/22/30 mm), classical through
    `L_d − L_i` (22/30/43/52/75/82 mm). 1,420 lengths in all, and every
    one passes `L_d ≥ π·d_min` — zero physically impossible entries. Two
    earlier extraction attempts produced SPB starting at 515 mm and SPC at
    508 mm, which is impossible on its face (π × 224 = 704 for SPC), and
    that check is what caught them.
- **Bearing generator** — the engine behind the component generator. The
  question with a bearing calculation is never the arithmetic, it is where
  the numbers came from, so each item below is either derived from a
  second construction or labelled as the catalogue value it is:
  - **The `e` column of ISO 281 is not data — it is continuity.** Below e,
    P = X₁F_r + Y₁F_a; above it, P = X₂F_r + Y₂F_a; P may not jump, so
    e = (X₁−X₂)/(Y₂−Y₁). That one statement reproduces the published deep
    groove column at **all six rows to 0.005** — two-decimal rounding and
    nothing else — *and* returns the standard's own stated
    **e = 1.5 tan α** for a tapered roller bearing to **2.2e-16** over
    8°–45°, with Y = 0.4 cot α exactly. Two unrelated constructions
    agreeing is the only reason to believe either.
  - **P across the transition, in 12 bearings of six families: worst
    relative step 9.9e-10.** For a deep groove bearing e itself depends on
    F_a through Y(F_a/C₀), so the transition is a **fixed point**
    (F_a/F_r = e(F_a)), solved by iteration: the 6208's real transition is
    1383 N, not the 1100 N that probing at e(F_a = 0) suggests. That matters
    — probing there lands in the *same* branch on both sides and makes a
    continuity check pass without testing anything.
  - **The NJ/NUP rule is the exception, and is checked as one.** Its stated
    threshold of 0.12 is *not* a continuity point (continuity would put it
    at 0.40), so P steps **down exactly 5.600 %** there. That is a property
    of the published rule, not of this code; it is asserted to the digit and
    flagged `discontinuous` rather than quietly smoothed.
  - **The duty-cycle p-th power mean *is* Palmgren–Miner.** Derived and
    asserted equal to Miner's own summation to **1e-12** for both life
    exponents, with a one-step cycle reducing exactly to the constant load.
  - **a1 derived from the Weibull slope of 1.5** matches the published
    0.62/0.53/0.44/0.33/0.21 column at all six reliabilities, worst error
    **0.76 %**, and is exactly 1 at 90 %. The table *is* that distribution.
  - **The Walther (ASTM D341) equation reproduces all 13 ISO VG grades at
    both their defining temperatures to 8.0e-12 mm²/s**, and falls
    monotonically between and beyond them — so κ is computed, not eyeballed.
  - **C goes as Z^(2/3) and D_w^1.8, C₀ as D_w² and cos α, each to 1e-9** —
    the ISO 281 / ISO 76 formulas are transcribed, not paraphrased. **P_u**
    from the Hertz stress ratio gives C₀/P_u = 21.95 for a ball and 7.11 for
    a roller against the published ≈23.7 and ≈7.5: within 8 %, and said to
    be within 8 % rather than rounded into agreement.
  - **Inverting ISO 76 against the catalogue gives f₀ = 11.8 to 15.8, not
    the 21 usually quoted.** This is reported as a *disagreement*, because
    that is what it is: the geometry reconstruction is good enough to draw a
    bearing and not good enough to rate one, and the module says which of
    the two it trusts (neither, for rating).
  - **The reconstruction, stated as what it is**: D_w = 0.30(D−d) and
    Z = round(π·d_m/1.6D_w) hit the known internals of a **6204, 6208 and
    6305 within 2 % and one element**, and across all **432** catalogue
    entries leave exactly one element diameter between the two rings — a
    closure check every entry has to pass.
  - **The catalogue audit checks the table against itself**: 432 bearings in
    17 families, every dimension series rising in both C and C₀, with **one
    knowingly-noted exception** (2205, whose C falls as its C₀ rises against
    a 2204 — carried with its reason so a *new* transposed digit still
    fails). This validates against no maker, and says so in those words.
  - **Bearing Design runs the problem backwards and is checked that way**:
    of the 6 bearings with a 40 mm bore, 1 reaches 20000 h at 5 kN, and the
    one offered is the 6408 at 23768 h — the **shortest-lived that passes**,
    which is the smallest bearing that does. Picking the longest-lived would
    pass a weaker test and hand over a bearing twice the size.
  - **The two methods are two calculations.** On one pair of loads
    ANSI/AFBMA 9-1990 gives **8622 h** through a1·a2·a3 and SKF AG gives
    **7243 h** through a1·a_SKF·f_t. Different factors, different answers,
    and neither is the other under another name — which is why choosing the
    method swaps the controls instead of relabelling them.
  - **The d_m·n speed rule lands within a factor of 1.14 of published
    limiting speeds** across eight bearings in five families. It was **2×
    conservative** on the old d·n rule of thumb and was recalibrated against
    real limiting speeds; it is still labelled a rule of thumb.
  - **Each warning fires on its own and a clean case is silent**: an NU
    asked to take thrust, a thrust bearing given radial load, too light a
    load to roll, P over half of C, an a2 above 1 with an a3 below it, a
    bearing with no catalogue C, and an a_SKF off either end of the diagram
    are each reported **in words** — while a sound case, *and the limit
    value itself*, report nothing at all. A pane that always has something
    in it is a pane people stop reading.
- **Disc cam generator** — the engine behind the component generator. The
  motion side is transcription from a published handbook, so the question is
  whether it was transcribed correctly; the geometry side is computed, so the
  question is whether it is right. Neither is answered by inspection:
  - **Every published maximum of every motion is reproduced.** 33 values
    over 12 motions against the handbook's own *Comparison of maximal
    relative values*, worst difference **2.2e-02** — inside the rounding of
    a table printed to two decimals. The numbers being matched are
    Autodesk's, not DynFrame's. The thirteenth motion has no published row,
    so it is held against its own closed form over 7 pairs of band ratios
    (worst **4.4e-16**) and its three pieces are shown to join with no step
    in lift or speed (worst **1.2e-08**).
  - **Speed, acceleration and pulse really are the derivatives of the
    lift.** They are four separate transcriptions from the handbook, so
    differentiating one into the next checks the transcription rather than
    restating it: over **1230 positions across all 13 motions** they agree
    to **3.2e-11, 9.2e-10 and 1.0e-08** relative. The three motions whose
    acceleration is piecewise constant have no pulse to check — the
    handbook says plainly that the true value is infinite and that the
    calculation substitutes zero, and `MAX_RELATIVE` keeps it `None` so no
    report quotes the substitute as a result.
  - **Two published formulas are wrong, and the proof is three-fold.** The
    4th-degree polynomial's second-half pulse `194z − 144` is not the
    derivative of the page's own second-half acceleration (off by up to
    2.0); `192z − 144` is, to **3.2e-09**. Only 192 joins the first half at
    z = ½ (−48.000 both sides), and only 192 reaches the 48 the page's own
    comparison table quotes for that motion. The
    parabolic-with-linear-part band edge printed `r/kz + kl` only joins as
    `k_r/kz + k_l`. Both are used corrected and said at the formula.
  - **The two "requires combination of part 1 and part 2" motions are coded
    once**, as part 2 read backwards and upside down. The handbook's own
    part 1 formulas, transcribed separately for the test only, agree with
    that mirror to **2.7e-14** over all four quantities. A rise on part 1
    followed by a fall on part 2 reverses the follower with the
    acceleration continuous through the peak: part 1 ends at −9.8696 and
    part 2 starts at +9.8696, which cancel once the fall's lift change is
    negative.
  - **The geometry is stated twice, by constructions that do not share a
    formula.** The pressure angle and the curvature both come out of one
    rotating-frame construction — the contact normal is perpendicular to
    `C' − σJC`, the contact point's velocity relative to the cam — which
    is told nothing about how the follower is mounted. Over **8 layouts and
    721 cam positions each** it agrees with Inventor's closed form
    `tanγ = (ds/dφ − e)/(s₀ + s)` to **5.6e-17 rad**, and the signed
    curvature agrees with the polar formula
    `(r²+r'²)^1.5 / (r²+2r'² − r r'')` to **8.5e-14 mm**. Turning the cam
    the other way mirrors the geometry and changes no scalar result, which
    both halves of that comparison are held to — and finding that it did
    *not* is what turned up two sign errors.
  - **A dwell is an arc about the cam axis, and the construction returns
    exactly that**: 70.000 mm at the top of the rise (base + roller + lift)
    and 56.000 mm on the base circle, with the cut surface at 59.000 and
    45.000 mm. A check at a dwell alone would prove nothing, which is why
    the moving part is checked above and the envelope below.
  - **The cut profile really is the roller's envelope.** The surface is
    built by offsetting each roller centre along the contact normal.
    Measured the other way round — the shortest distance from every 7th
    roller centre to the whole delivered profile polyline, over 428 of them
    — it is the roller radius to **1.4e-14 mm**. That is the envelope
    property, and it is not how the profile was built.
  - **Stronger: the motion is got back out of the cam.** Rolling the 11 mm
    roller along the delivered polyline and solving for where the follower
    then sits recovers the commanded lift at 24 cam positions, each
    deliberately half a step off any vertex, to **2.0e-04 mm** — which is
    the chordal error of the model, not an error in the cam. That reads
    only the final surface. Pushing the pitch curve in along the *radius*
    instead, the mistake that hides itself because the two agree at every
    dwell, cuts into itself by **0.659 mm** and hands the follower a lift
    wrong by **0.601 mm**.
  - **Undercut is named, not cut.** A 12 mm roller on a 12 mm base circle
    lifting 30 mm in 45° folds the profile back through itself. The
    generator names it and says where, and the envelope test confirms it
    independently: the delivered profile comes **0.316 mm** closer to a
    roller centre than the roller's own radius, which is a surface that
    cannot exist.
  - **A swinging arm, checked by a route that uses no formula for an arm.**
    The pivot sits 95.0000 mm from the cam axis and 62.0000 mm from the
    roller centre, as asked. The analytic contact normal agrees with one
    taken by central differences off the cam-frame pitch curve to
    **1.0e-07 rad** over 718 positions and both rotation senses. Pushing
    the pivot 200 m away turns the arm into a straight line and the
    pressure angles close on the translating follower's to **2.9e-04 rad**
    — a limit, not an arrangement, because the two mountings are one
    construction.
  - **The force chain and the torque.** `F = F + ma + cy` and
    `Fn = F/cosγ` to **0.0e+00 N** over 720 points. The torque is taken
    from the power balance `T = F ds/dφ`, which is exact — the shaft cannot
    deliver less work than the follower takes. With no eccentricity that is
    Inventor's `T = F r tanγ` to **1.8e-12 N·mm**; with 9 mm of it the two
    differ by exactly `F e`, up to 2376 N·mm, and the power balance is the
    one that is right.
  - **The specific pressure, both contacts.** The line contact is the
    textbook `p = √(Fn E* / (π b R))` with `1/R = 1/r_roller + 1/r_cam`, to
    **1.6e-16** relative over 18 cases including a concave stretch — which
    is the handbook's `1/r_k − 1/r_ci` once r_ci carries the opposite sign.
    A roller sitting in a hollow at least as wide as itself returns **no
    pressure at all** rather than a number, because there is no Hertzian
    line contact to quote.
  - **The ball follower's elliptical contact is checked from first
    principles.** It is solved from the complete elliptic integrals by the
    arithmetic–geometric mean, and reproduces the ball-on-flat closed form
    `(6 Fn E*² / (π³ R²))^(1/3)` to **5.1e-16**. Then, with nothing in the
    solver told to expect it, integrating its own pressure distribution
    over the contact gives a surface that closes the gap to the *same
    approach everywhere inside the ellipse*, to **1.8e-06** relative over
    three very different ellipses. It also matches the published Hertz
    coefficients m and n from 90° down to 30° to 0.0011 and 0.0021 — about
    a quarter of a percent, which is what three-figure tables support, and
    why the table is the secondary check and the integral the primary one.
  - **The real-time chain is the right way up.** At 300 rpm the speed and
    acceleration match the lift differentiated in real time to **3.0e-11**
    and **3.9e-05** relative, over nine positions in five motions — so the
    `360ω/dl` factor and the millimetre-to-metre divide are not inverted.
    Cycle Time and Speed are each other's reciprocal both ways (240 rpm is
    0.25 s a turn), and Velocity is refused in words rather than taken as
    zero.
  - **What is refused is refused in a sentence.** A cycle covering 200°
    instead of 360°, an eccentricity wider than the roller circle, an arm
    that cannot reach the cam, and a follower whose contact force goes to
    **−1176 N** at 900 rpm — the last of which says the follower leaves the
    cam rather than reporting a negative contact force as if it meant
    something.
  - **The panel is tested as a panel.** 19 sections drive the real widget
    tree against a mocked Qt: the motion list's 13 entries, the k_r and k_l
    fields living only on the two motions that read them, the segment
    buttons holding the revolution at 360.000°, each mounting leaving live
    only the fields it reads, the three cycle quantities following one
    another, the material fields locking to the database and freeing on a
    cleared box, 360 × 19 export rows, and the Results pane *leaving out* a
    row that has no value instead of showing it as zero. Two real defects
    came out of it: a message the panel had just composed was being thrown
    away by the recalculation that followed, and the Delete-motion button
    could never fire, because selecting a motion in the list is how a
    segment is given it.
- **Parallel spline generator** — the engine behind the Parallel Splines
  Component Generator. The published page repeats the key page's one real
  error and is otherwise sound, and the sound part is not taken on trust:
  the whole strength method is rebuilt from statics and compared.
  - **The pressure formula is right, and that is shown, not assumed.** The
    page prints `p = T·10³·K_a / (d_s · l_f · (h_st/2) · N · K_m · K)`.
    Built the other way — N flanks each `l_f × h_st`, all bearing `p`, each
    pushing at radius `d_s/2`, so `T = p · l_f · h_st · N · d_s/2` — and
    solved for `p`, the two agree to **1.7e-16 relative on all 35
    tabulated sections of both ISO 14 series**. The page's `d_s · (h_st/2)`
    is the statics' `(d_s/2) · h_st`; they differ by nothing, which is why
    the printed form is correct and why a later reader should not "fix"
    it.
  - **The minimum shaft diameter is short by a factor of ten, again.** The
    spline page makes the identical omission the key page makes, in both
    its metric and its English form. Corrected, it inverts
    `τ = 16T/(πd³)` to **9.9e-14 MPa** over 12 cases; as printed it gives
    **2.57 mm** where **25.7 mm** is needed — a factor of exactly ten,
    which is what dropping 10³ under a cube root does. That the same
    omission appears on two unrelated generators' pages, in two unit
    systems, is itself the corroboration.
  - **The two hollow-shaft rules collapse to one.** `d_min ≤ d_h → 1.1 d_h`
    and `d_min ≤ 1.5 d_h → 1.5 d_h` are checked at every diameter and
    torque tried: read in sequence the second always overtakes the first,
    so the pair is a 1.5 d_h floor. Against a tube solved exactly in
    torsion (`τ = 16 T d_o/(π(d_o⁴ − d_h⁴))`, satisfied to **1.1e-12 MPa**)
    that floor is **light on 5 of 9 cases, worst 4.7 % thin**. The panel
    reports the published number and names the solved one beside it.
  - **Length and pressure are one relation read two ways.** At exactly
    `L_min` the pressure comes out at `p_Dmin / S_v` to **1.5e-16
    relative**, so the governing safety at the minimum length is the
    desired safety to six decimals. Doubling the active length halves the
    pressure exactly.
  - **Fixed and flexible differ in one symbol and nothing else.** The two
    minimum lengths are in exactly the ratio `K_w / K_f`, and where the two
    factors are numerically equal the two joint types give identical
    answers — which is what "the formulas swap `K_f` for `K_w`" has to mean
    if it is true.
  - **The ISO 14 tables check each other.** The standard gives its two
    series the same inner diameters; for all **15 shared diameters** the
    tooth count and the spline width agree between the series and the
    medium series always has the larger outside diameter. Every row of
    both series puts between **44 % and 53 %** of the circumference under
    tooth, a band tight enough that a mistyped width or tooth count would
    stand out. `d`, `D`, `N` and the total tooth width `N·B` all rise down
    each table; `B` alone does not, and must not — it drops from 7 to 6
    where the tooth count steps from 6 to 8, which is the table being
    sensible.
  - **SAE J499 checks itself exactly.** The standard prints the tooth depth
    and the minor diameter as separate ratios of the major diameter. They
    are not independent: `d = D − 2h` must hold, and it holds for **all 11
    spline-count and fit combinations** to machine precision. A mistyped
    ratio could not survive that. Every dimension scales exactly with the
    diameter, the sliding fits cut deeper than the permanent one in order,
    and every tooth count fits round the shaft.
  - **Six refusals are named in words with no number produced**: no
    section, a bore as wide as the spline, a bore wider than it, a zero
    active length, no allowable pressure anywhere, and a chamfer deeper
    than the flank. Each is marked *fatal* — distinct from a spline that
    calculates and fails its strength check, which the generator still
    lets you insert, in red.
  - **The panel is checked separately** (`tests/test_spline_panel.py`, 19
    sections): the two tabs, the Splines Type dialog with its two kinds of
    spline list, the fits the standard really defines, Reference 1
    suggesting rather than retyping, one length across two tabs, the
    chamfer's exact cost, Select Existing locking four controls at once,
    the three load modes, the three strength calculations, two material
    groups with the shaft alone carrying an allowable shear, the Loading
    Conditions dialog, the Results pane leaving out a row that has no
    value, and an OK that builds the right solids. Three real defects came
    out of it: the Design button was live on Check Calculation, which
    designs nothing; the Splines Type dialog opened on whatever landed at
    index 0 rather than on the spline already chosen; and OK built solids
    from a model that had refused to calculate. A fourth was in the test
    harness — `QListWidget.currentItem()` was not modelled, so the
    selected standard came back as a widget and every comparison against
    it was false, which meant the dialog silently took the same branch
    whatever was picked.
- **Involute spline generator** — the engine behind the Involute Splines
  Component Generator. Its pages are longer than any other generator's,
  and six things on them are wrong; each is rebuilt from statics or
  geometry and the printed form is shown to fail, not just replaced.
  - **The flank is an involute, by a second construction.** The outline is
    built from `inv α`; a string unwound from the base circle is built
    independently, and **144 flank vertices lie on it to 7.2e-15 mm**.
    Across **946 outlines** — every type, many tooth counts and modules —
    each spans exactly its root and tip diameters (**2.3e-13 mm**) and is
    star-shaped about the axis: it never steps back (largest step
    **4.4e-16 rad**) and winds exactly once (**7.1e-14** off), so the
    polygon handed to the kernel is simple.
  - **Measurement over pins is checked against a pin laid in the space.**
    The closed formula and a pin dropped into the computed involute space
    agree to **6.0e-07 mm**, which is the flank's sampling; the default
    pin touches on the pitch circle.
  - **The hub's minor diameter tends to the textbook as it must.** As the
    tooth count grows, `D_ii` approaches `m(z − 1)`, `m(z − 0.9)` and
    `m(z − 0.8)` for 30°, 37.5° and 45° (within **5.4e-04 m at z = 4000**).
    ANSI 30°: `(D_ee − D_ii)/2 = 1/P` exactly. CSN: the 0.45 m addendum,
    the 0.83 m and 0.77 m round-bottom dedendums, the 0.9 m overlap and
    tooth = space on the pitch circle all hold.
  - **The ISO 286 deviations are checked against ISO's own formulas.**
    Every step above 3 mm is its formula rounded (within 0.6 µm or 3 %);
    the two exceptions up to 3 mm are ISO's, and are named; past the
    table's 500 mm end the deviation is refused, not extrapolated. `H/d`
    at 44 mm takes `es = −80 µm` and drops the major diameter by
    `|es| / tan α` = **0.1386 mm**.
  - **CSN 01 4950's printed `L2` is not a length.** It carries the spline
    length `L` where the allowable pressure belongs, so it returns MPa and
    moves with the length it is meant to give. Rebuilt — per-tooth force on
    `h_n` by `L` — the pressure at the corrected `L2` (**15.7418 mm**) is
    exactly `p_D`, and the bending stress at `L1` is exactly `σ_D`.
  - **Five ANSI stresses rebuilt, four printed forms disproved.** Root
    shear is a tube in torsion with `J` summed ring by ring
    (**12.3989 MPa**) and falls back to `16T/(πD_re³)` as the bore closes;
    the printed hollow form, `D_re³` on top, is off by `D_re²` — **×900 at
    30 mm, ×3600 at 60 mm**, a force, not a stress. Bursting is a half-ring
    free body with the radial wall `(D_oi − D_ri)/2`; the printed wall
    halves it. Beam loading is the Lewis equation on one carrying tooth;
    the printed `4T/(D²L Y K_s)` is twice it, counting "half the teeth
    carry" once in the 4 and again in `K_s` — which the page's own shear
    formula does not. `K_m` printed on top makes a worse fit (0.6 against
    0.8) pass **25 % more easily**; in the denominator, as the Common
    method on the same pages has it, it raises every stress. The
    centrifugal stress is Lamé's rotating annulus at its bore,
    `(1 − ν)/(3 + ν)` = **0.21212** against the page's 0.212, and the page's
    1.656 is steel at 7825 kg/m³ to **0.5 %**. The compressive constant
    2290 is `√(E*/π)` for steel (**2290.6**); `r₂ = F²/8A` is the circular
    arc through the crown (exact to 4000.0250 mm).
  - **The metric allowable-pressure tables agree once read correctly.**
    The kgf dialog's table, read in printed column order, matches the MPa
    page ×9.81 on **29 of 30 bounds**. The odd one is medium conditions
    sliding under load, where the MPa row rises consistently and the kgf
    row does not, so the MPa page is the one used. Read as labelled, the
    kgf table would forbid hardened flanks from sliding under load.
  - **The Common method is the parallel-spline formula on the overlap**,
    rebuilt as `2T/d_s` over N flanks of `h_st` by `l_f`
    (**28.2049 MPa**), and the default spline opens passing.
  - **Length Design gives the shortest whole millimetre, per method.**
    Common 14 mm, Metric 12 mm, ANSI 9 mm on the defaults — and one
    millimetre less fails each time. Where the ANSI root shear is over its
    allowable no length can help, and the panel says that rather than
    printing one.
  - **The cutter's run-out is the circle, walked.** `L_r = √(h_t(2R − h_t))`
    agrees with a cutter circle stepped along the axis to **2.8e-13 mm**
    over seven radii; a cutter exactly as deep as the space runs out in a
    quarter turn; a very large one tends to the parabola `√(2Rh_t)`. With a
    20 mm cutter the bearing length is `l − 9.6825 mm`, and Length Design
    counts the run-out in: **23 mm passes, 22 does not**.
  - **The panel is checked separately** (`tests/test_involute_panel.py`,
    15 sections): every type under exactly one standard and every one
    building, the size controls following the type, the Tolerances dialog
    of each family, the method radios and the fields each method reads,
    the material database locking and freeing, both Loading Conditions
    dialogs, Length Design per method, the run-out, the Results pane, the
    solids, and Reference 1. Four defects were caught while it was
    written: clearing the cutter radius adopted the derived run-out as if
    it had been typed; the method radios acted on the radio switched off
    as well as the one switched on; a spline whose stresses all passed but
    which failed another check was reported as if its stresses had
    failed; and a refused run-out hid the geometry that showed why.
- **Bolted connection generator** — the engine behind the Bolted
  Connection Component Generator. Its strength side follows Autodesk's
  pages for the Calculation and Fatigue Calculation tabs; two of their
  formulas are wrong, and each is shown to fail before it is replaced.
  - **The thread is built from its triangle, not looked up.** The 60°
    profile's diameters are found by bisection on the fundamental triangle
    — crest flat P/8 for d, tooth = space for d₂, the internal crest flat
    for D₁, a root circle tangent to both flanks for d₃ — and the engine's
    constants match them on **45 threads to 7.1e-15 mm**. The page's
    1.082531 and 0.649519 are 5√3/8 and 3√3/8; ISO's root radius H/6 is
    the published 0.144 P and ASME's minimum UNR radius H/8 is 0.108 P.
    Against tables the engine never saw, the stress areas agree with **22
    ISO 898-1 values to 0.38 %** (the table rounds to three figures) and
    **13 ASME B1.1 UNC values to 0.18 %**; an ISO root on a UNC thread
    would not (0.1438 in² against 0.1419 for ½-13).
  - **The load share is a spring network, solved.** The bolt, and the
    plates split at the two planes where the load enters, are built as
    springs and solved for the change in bolt force. The page's
    `c2/(c1 + c2)` is that network's answer to **6.7e-16** over nine
    joints at n = 0.75, 0.5 and 0.25, and at n = 1 it is bolt and plates in
    parallel (Φ = 0.2102). Under load the bolt carries exactly the working
    force and the clamp left is `F_max − F_a/z` (11 875 N on the default).
    With no axial load the slip safety *is* the tightness factor; k = 1 is
    the point of opening, and below it the joint **opens** under an axial
    load or **slips** under a tangent one (slip safety 0.820) — named in a
    sentence either way, never formatted as a result.
  - **The thread torque is the forces on the flank, resolved.** A nut on a
    right-hand helicoid flank is put in axial balance and its moments taken
    about the axis, with no formula from the page in it. Frictionless, it
    returns F·P/2π, the work balance; with friction `tan(γ + ρ')` agrees
    to **3.3e-04**, the residual being the flank angle measured in the
    normal plane rather than at 30°. The **printed** `tan(p/πd₂ + f₁/cos 30°)`
    adds the two tangents instead of the angles and reads **1.79 % low** at
    f₁ = 0.21; it is not used.
  - **The shank carries the thread torque, not the tightening moment.** A
    free body of the nut: the wrench turns it with `M_u`, its face reacts
    `M_K` into the plate, and only `M_G` (15.454 of 30.961 N·m on the
    default) goes through the thread into the bolt, whose head holds it by
    its own friction (15.51 N·m available). The torsion is therefore
    `16 M_G/(π d_min³)` = **144.87 MPa**. **As printed**, with the whole
    `M_u`, the default bolt would read **587 MPa against 427 allowed** —
    yielded at tightening — where the corrected figure is 393.
  - **The allowable thread pressures are checked against themselves.**
    Each steel-nut value is **0.208 to 0.234** of its class's yield across
    ten classes, which is why 4.8 sits above 5.6 as printed; the "250K"
    printed for 12.9 is 250 (0.231 of 1080); cast iron takes 0.57 to 0.67
    of the steel figure and light alloys 0.36 to 0.45. A blind bolt bears
    on the plate's own thread and takes the plate's row.
  - **Every design is bracketed.** On four joints — the default, a heavy
    axial load, a heavy tangent load and a blind joint in cast iron —
    Diameter Design's thread passes and the next smaller fails, Number
    Design's count passes and one fewer fails, and Material Design's class
    passes and the next weaker fails. When no class passes, it says so.
  - **Fatigue.** The closed-form Haigh strengths for Modified Goodman,
    Gerber and the Virtual Mean Stress method equal the load line walked to
    each curve by bisection (**1.2e-13 MPa**, three methods by five load
    lines); Goodman runs from σ_e to S_u; the virtual-mean line reaches zero
    at σ_F = σ_e/ψ; Gerber lies above Goodman throughout. The life line runs
    from 0.9 S_u at 10³ cycles to σ_e at 10⁶ and falls all the way. The
    bolt's stress amplitude is the spring network's share of `η F_a/z` on
    d_min (9.422 MPa), with the prestress held — redesigning it per load
    would be k/Φ = 7.1 times more.
  - **The fastener tables are checked against each other.** ISO 7089 and
    7092 bores are the ISO 273 close holes at every size; close < normal <
    loose; every washer covers the hexagon above it; ISO 4762 heads are as
    high as the thread is wide; ISO 4035 nuts are 0.5 d from M8 and ISO 4032
    nuts 0.8 d to 0.95 d. The fitted length reaches through the stack and
    the next shorter does not (M12 × 50 for 49.30 mm); a blind bolt in
    aluminium is engaged 2 d, with the thread and then the drill running
    past its end (M10 × 40, 23.00 and 27.50 mm).
  - **The placement is solved a second way.** A Linear placement in a
    plane tilted every way, on two edges meeting at 60° — one lifted off the
    plane — matches 2-D trigonometry in the plane's own frame to
    **8.4e-15 mm**, on both sides of an edge; parallel edges are refused.
    The grip carried along its axis lands on the termination, from either
    side and whichever way its face points; a termination 0.3° off square
    is taken and 1° is refused. A pattern read from holes keeps each hole of
    the size once — a split half-cylinder and the far face's edge are the
    same hole — and one read from edges keeps only the circles in the start
    plane. The build frame is orthonormal and right-handed on 68 axes
    (**4.4e-16**). The list's rules — the bolt first, washers under it,
    washers then the nut below, nothing under the nut, a change only for one
    of its kind, deleting the bolt deleting all — are checked case by case,
    and a template keeps the Design tab and nothing of the calculation.
  - **The panel is checked separately** (`tests/test_bolt_panel.py`, 15
    sections): the three tabs and the two switches that turn them off, the
    four placements and the references each asks for, picking in a fake 3D
    selection, the fastener list and its Table, Modify Length/Hole and
    Modify Hole dialogs, Linear distances, points and holes with Follow
    Pattern, the Templates Library, the four calculation types taken back
    into the fields, the material groups that lock their fields, the factor
    tables, More Options, the fatigue tab and its dialogs, and the solids.
    The build is checked in place: an M10 × 50 shank on the hole's axis
    starting under the washer, the 11 mm clearance tool 1 mm proud of both
    faces, a blind joint's tap drill d − p from the blind start plane with
    its 118° point. Three defects were caught while it was written: a
    connection that failed to build was still reported as "Built 1
    connection", and OK closed the panel over the reasons — it now counts
    what was built, names what was not, leaves no empty group and stays
    open when nothing was made; Apply's recalculation wiped the build's own
    notes before they could be read; and the solids came out in their order
    along the axis, a washer before its bolt, not in the list's order. The
    test harness gained style sheets, tab switching and an iterable vector,
    as Qt and FreeCAD have them: without the first, the check that a failing
    field turns red had been reading back a default the test supplied
    itself, and passed whatever the panel did.
- **Compression spring generator** — the engine behind the Compression
  Spring Component Generator (`dynframe_spring.py`). It follows Autodesk's
  pages for the Calculation and Design tabs and the compression spring
  formulas; one formula is wrong as printed, and is shown to be before it
  is replaced.
  - **The curvature correction is checked against the elasticity
    solution, not against another formula.** A closed coil of round wire
    under an axial force is a ring in torsion. Its stress function is
    solved by a Fourier series round the wire and finite differences across
    it (converged to 1e-4), and the force is taken from the section torque
    T = F R, which a half coil's equilibrium fixes. Against it **Göhner is
    within 0.031 %** for c = 4 to 16, **Bergsträsser within 0.13 %** for
    c = 3 to 16, and **Wahl is conservative by 0.6 to 1.6 %**; at c = 4
    the solution gives K = 1.3828. The page names no list of methods; it
    recommends Göhner for static checks. These four are offered.
  - **The rate is Castigliano's.** G d⁴/(8 D³ n) is the torsional strain
    energy of the wire differentiated, to **1e-12**, and W8 = F8 s8/2000 is
    the integral of F ds (1.2720 J on the default).
  - **The surge frequency is a chain of masses, solved.** The active coils
    cut into 300 masses and springs have their lowest mode at **225.240 Hz**
    against the page's formula's 225.241 Hz (4.5e-6), approached from below
    as the chain is refined.
  - **The page's critical speed is wrong as printed, and is corrected.**
    A speed v sent down the coil as down a rod of impedance √(k m) carries
    a force √(k m) v and so a *nominal* wire stress v √(2 ρ G). The page's
    v = (τ9 − τ8)/√(2 ρ G) uses the *corrected* stresses, which leaves the
    correction factor in: derived from the impedance the default spring's
    speed is **4.1439 m/s**, the engine's to 1e-12, and the page's printed
    form says **4.7441**, K_w = 1.1448 times too fast.
  - **The free length is measured on the coil that is built.** The
    centreline the solid is swept along, measured, stands at
    L0 = t n + (nz1 + nz2 + 1 − zo1 − zo2) d to **1e-9** on three springs,
    and rises one pitch t per active turn.
  - **The endurance limit is the intersection, found again.**
    τ_e = τ_e0/(1 − r (1 − τ_e0/0.8 σ_ult)) is where the load line meets the
    limit line, found by bisection, to **1e-9**. The two buckling curves
    fall monotonically and end where the page's picture ends them
    (L0/D = 7.87 and 7.17); the endurance curves fall with life, shot-peened
    above plain.
  - **The design is bracketed by brute force.** Design type F, Assembly
    Dimensions on the default gives d = 1.6 mm, n = 12, D = 13 mm; all
    **38 228** smaller (wire, coils) pairs, tried with the design conditions
    written out a second time, fail; checked back, the design lands on
    L1 = 48 and L8 = 28 mm. The other two design types pass their own
    checks, and Work Forces Calculation recovers F1 and F8 from the check's
    L1 and L8 to 1e-9. The design walks the ISO 3 R40 series from 0.1 to
    16 mm, 89 sizes, each within 1.26 % of 10^(i/40) — the page does not
    print its list. The page's wire length 3.2 D (n + nz) is 640.00 mm
    against the helix's own 631.60 mm, 1.3 % over: an allowance, kept.
  - **The ground volume has a closed form, checked three ways.** A level
    seat plane cuts the wire's circle, which is square to the wire, along a
    chord parallel to the principal normal — and the principal normal of
    a coil is level. What is kept is therefore symmetric about it, the
    curvature term of the tube's volume element integrates out, and the
    volume is the area of the circle between the two chords integrated
    along the wire (`coil_volume`). Unground it is the wire's area times
    the helix length n √((π D)² + t²) to **1e-12**; a level ring cut by a
    plane is Pappus' 2 π R (r²/2)(α − sin α) to **1e-12**; and five coils
    ground at one or both ends agree with a polar quadrature of the tube's
    volume integral, curvature term (1 − κ ρ cos φ) and all, to
    **8.0e-7**. At the solid length every slice is alike (Cavalieri) and
    the closed form gives L/d turns to 1e-12 — the two ends' cuts are
    complementary there, so that checks the book-keeping, not the chord.
  - **The solid, built in FreeCAD, was wrong, and is now checked against
    that closed form every time.** Built in FreeCAD 26.3 (OpenCascade
    8.0.1), the shipped builder — a circle swept with the Frenet frame
    along one spline of a few hundred spans — gave a tube up to 0.0104 mm
    inside the true one, 0.9 % light, and an **invalid solid for 10 of the
    28 springs tried**, every one of them ground a whole wire at each end.
    Two causes. OpenCascade cannot sweep along a spline of that many spans
    accurately (in the corrected frame it fails outright); swept along one
    edge a span it gives the true tube, its volume the wire's area times
    the spine's length to 1e-6. And
    a ground spring's closed coils touch, and the seat plane meets the two
    touching wires exactly where they touch, so the ground flat is pinched
    to a point there; FreeCAD's boolean cannot cut a solid that touches
    itself, and came back empty, invalid or a few per cent off. Thinning
    the wire by 0.2 % still failed on some springs; by **0.5 %** (10 µm
    on a 2 mm wire, inside EN 10270's wire tolerance) with the spline cut
    halfway between its points, **all 81** springs tried — d from 0.2 to
    16 mm, index 5 to 15, 0.5 to 2.5 closed and 0 to 1 transition coils,
    a quarter to a whole wire ground, each at its solid length, its free
    length and between — came out valid, in one piece and flat on their
    seats — median 0.0014 % off the closed
    form, 90 % within 0.037 %, worst 0.33 % (the source of that last
    difference was not isolated). The builder now does exactly that,
    checks the cut against the closed form to 0.5 %, makes it again with
    the spline cut at its points if it is off, and if that fails too
    builds the spring unground with a note saying so — which also covers
    an older OpenCascade, on which none of this was tried.
    `tests/freecad_spring_solids.py`, run with `freecadcmd`, builds 18
    springs through the generator's own builder — every end type, a
    whole wire ground and one end unground, the solid length, open ends,
    a left hand on a placed axis, d from 0.5 to 6 mm — and finds every
    one valid, in one piece, within **0.07 %** of the closed form, flat
    on its seats to 1e-6 mm and, where unground, standing on them where
    the tilted end of its wire says it must, to 1e-5 mm.
  - **The panel is checked separately** (`tests/test_spring_panel.py`, 17
    sections): the two tabs and the switch that turns the calculation off,
    every drop-down against the engine's list, which fields are inputs and
    which the calculation fills under each calculation, design type,
    length input and assembly input, the diameter conversion, the red
    fields, the three design types with their options and the coil
    rounding taken back into the fields as the engine designs them, the
    four correction methods, the material lock, the two factor dialogs,
    buckling and fatigue, the placement from faces, edges and work
    features, the reference image, and the solid: the centreline is the
    engine's profile point for point on the mean radius, swept with the
    corrected Frenet frame along one edge a span, its circle square to
    the first edge and, ground, 0.5 % under d/2; its ends cut by a
    cylinder of D/2 + d at the installed length; mirrored for a left hand,
    standing on the picked plane and axis and turned by Flip. With the
    boolean's answer stood in for, a cut 0.35 % off the closed form is
    kept and one 1 % off is not; nor is a cut FreeCAD calls invalid, or
    one in two pieces; the second try and the unground fallback, with
    its note word for word, are each checked. Ten deliberate breakages of
    the panel — a computed field left typed, a left hand not mirrored, Flip
    ignored, a dialog's OK dropped, the diameter not converted, the red not
    painted, the grinding cylinder too small, a design not taken back, the
    material lock ignored, the spring placed off the plane — are each
    caught, and so are the sweep and cut breakages listed under the
    extension spring below. Three defects were caught while it was
    written: a spring loaded past solid was refused with "no coil", which
    said nothing — it now names the length it cannot stand at and why; the
    note "built although it does NOT pass — the reasons are below it" was
    put after the reasons; and since OK closes the panel, the verdict now
    also goes in the sheet's title and the Report view.
- **Extension spring generator** — the engine behind the Extension Spring
  Component Generator (`dynframe_spring.py`), from Autodesk's Calculation
  and Design tab pages, the extension spring formulas and the hook page.
  - **The characteristic is one line.** F0, F1, F8 and F9 lie on one line
    through (L0, F0) of slope k = 2.62044 N/mm; τ(F0) is the free-state
    stress τ0 = 300/c + 30 = 67.5 MPa and τ(F9) is τ_A; W8 is the line's
    own integral to 1e-9 J. The page's own free length
    L0 = (L1 (F8 − F0) − L8 (F1 − F0))/(F8 − F1) and the engine's
    L1 − (F1 − F0)/k agree to 1e-9.
  - **The designs are bracketed by brute force.** The five design types,
    pre-stressed by the formula and by a free stress, and one with a half
    hook and a full loop: **192 830** earlier (wire, hook, coils)
    candidates, tried with the conditions written out a second time, all
    fail; each design passes them and, checked back, stands at the lengths
    it was designed for. Where no wire passes at the formula's τ0 (F1 =
    6 N), the corrected pass takes d = 1.9 mm at τ0 = 41.8460 MPa against
    41.8450 MPa found by scanning 60 001 values of the recommended band,
    and no smaller wire passes anywhere in its band. Work Forces
    Calculation recovers F1 and F8 from the check's L1 and L8 to 1e-9, and
    the three length inputs recover one another.
  - **The hooks are geometry, measured.** The page gives each hook a
    height band and no shape; the shapes are this workbench's (see below).
    For every type at the middle of its band, built on the default spring:
    the inside of each hook lies at the free length's end to 1e-5 d, the
    central ones on the axis; the least distance between any two
    stretches of wire, found again from a point cloud of the path, is at
    least the wire plus 0.06 mm; no step turns more than half a degree. A full loop of
    o = 30 d is refused — its loop would come within 1.769 mm (centre to
    centre) of the wire, under the wire's 2 mm; the point cloud finds
    1.780 mm. The coiled part is L_z = 1.03 (n + 1) d long at L0.
  - **The solid, built in FreeCAD.** `tests/freecad_spring_solids.py`
    builds 44 springs through the generator's own builder — the eight hook
    types and five mixed pairs, each at L0, Min. and Max. Load; plain
    ends of height 0; no pre-stress, a left hand on a placed axis; d =
    0.3, 1 and 6 mm — and every one is a valid single solid within
    **0.01 %** of the wire's area times its centreline's length, its
    extent along the axis where the centreline puts it to 2e-3 mm. The
    sweep it replaced (the Frenet frame along one spline) failed outright
    in the corrected frame and was up to 1.6 % off in the Frenet one, and
    neither frame can follow a straight leg inside a spline: straight runs
    are now lines, the rest a spline that leaves and meets them along
    them (with FreeCAD's default tangent scaling the spline overshoots
    them by a tenth of its length).
  - **The panel is checked separately** (`tests/test_extension_panel.py`,
    15 sections): every control of both tabs against the page, which
    fields are inputs under each calculation, design type, length input
    and pre-stress, hook heights that follow their twin, the designs taken
    back into the fields, the dialogs, the calculation off, the preview
    and the reference image, and the solid: the engine's centreline at the
    installed length, one edge a span, each plumb run of a raised hook or a
    bent-up plain end swept as one line from its first point to its last
    (found from the coordinates, not by the builder's own test), the
    splines that meet a line leaving and arriving along it with the
    tangent as given, the circle square to the first edge. 18 deliberate
    breakages of the panel and **30 of the sweep and the cut** — FreeCAD's
    tangent scaling left on, the spline left whole, a straight leg swept
    as a spline, a tangent reversed or held at the wrong end or not
    normalized, the wire not thinned or thinned only in the check, the
    volume, validity or piece count not checked, no second try, the
    fallback thinned or untold, the grinding cylinder too long or too
    narrow — are caught, all but one: bends taken for straight below half
    a degree of turn, which no path the engine draws has.
- **Torsion spring generator** — the engine behind the Torsion Spring
  Component Generator (`dynframe_spring.py`), from Autodesk's Calculation
  and Design tab pages and the torsion spring formulas. One formula is
  wrong as printed, and is shown to be before it is replaced.
  - **The stress factor is checked against the curved bar.** A torsion
    spring's wire is bent, not twisted. The curved bar's own inner-fibre
    stress (Winkler–Bach), integrated across the round section, its
    neutral radius checked against the closed form, puts the page's k_f —
    Wahl's factor for a bent bar — within **0.092 %** for index 3 to 20;
    DIN EN 13906-3's q = (i + 0.07)/(i − 0.75) lies **0.36 to 2.43 %**
    above it. The default spring's σ8 = 825.48 MPa is the curved bar's to
    1e-3.
  - **The deflection is taken again from the strain energy.** The page
    turns the working arm by φ = 3660 M (π D n + R1/3 + R2/3)/(π E d⁴);
    a bar bent by M turns by 64 M L/(π E d⁴) radians, so the exact
    constant is 64 · 180/π = 3666.93 and the page's is **0.189 %** short.
    Against the strain energy along the modelled wire — bent and twisted
    by the moment's two components, so the helix angle counts, ν = 0.3 —
    the page's φ is 0.273 % short on a close-wound coil (a lead of 1.91°)
    and 1.115 % on a loose one of t = 7 mm (6.36°): the helix is longer
    than its plan, and twists as well as bends.
  - **The characteristic is one line through the origin.** φ1 and φ8 lie
    on M = k_φ φ (k_φ = 0.008086 Nm/deg on the default spring); at
    φmax = 113.27° the stress is σA to 1e-12; W8 = 0.38854 J is the line's
    own integral; the page's coil count, with its 1220 = 3660/3, inverts
    the rate it was taken from; the wire length is l = 3.2 D n + l_R1 +
    l_R2 and the mass follows it.
  - **The loaded coil, measured on the path the model is built on.**
    Wound up by φ, every point of the coil lies at one radius to 1e-9
    and its plan is as long as the free coil's to 1e-12 — the same wire
    on n + φ/360 turns of D n/(n + φ/360) — and a close-wound coil grows
    by d φ/360, the page's L8. The page's D28 = D2/(1 + x), with
    x = φ8/(360 n), shrinks the inside diameter as the mean one shrinks,
    and so thins the wire: it is d x/(1 + x) too large — **17.3200 mm
    against 17.2444 mm** on the default spring — so a rod the page lets
    through is gripped sooner. Its D18 = D1/(1 − x) errs the other way,
    on the safe side (22.8991 against 22.8173 mm). The engine takes both
    from the wire.
  - **The arms are measured, not assumed.** On the path, at both ends of
    the spring and for every arm type: the arm ends Lr from the foot of
    the perpendicular dropped from the axis (an axial arm Lr past the
    coil's end face); a force square to it anywhere along its straight
    part has the moment F R about the axis to 1e-9 — the page's
    M = F R/1000; and the centreline is the arm's true length, against
    which the page's l_R is reported. On d = 2, D = 20 mm:

    | arm | Lr (mm) | a force acts at (mm) | centreline (mm) | page's l_R (mm) |
    |---|---|---|---|---|
    | tangential straight | 35 | 0 … 35 | 35.000 | 39.000 |
    | radial external | 32 | 13 … 32 | 24.712 | 25.249 |
    | axial straight | 12 | 9.770 … 11.770 | 15.712 | 16.000 |
    | radial internal | 4 | 4 … 7 | 8.712 | 7.343 |

  - **The model's states.** Between the roots of the arms the angle is
    α0 − φ to **3.4e-13°**, both ways of loading, on whole and part
    turns. Away from the roots the wire turns at most 0.6° from one
    point of a fine path (2000 points a turn) to the next; at a root the
    straight arm meets the helix by its lead angle.
    The least distance between stretches of the wire, found again from a
    point cloud, is at least the wire's diameter and agrees with the
    engine's own check (to 0.01 mm close-wound). Two springs whose arms
    cross — two straight arms on 0.6 of a turn, two inward ones on three
    quarters — are refused, the point cloud agreeing (1.26 mm between
    centrelines on the first, under the 2 mm wire). Min. Load is built at
    φ1, Working Load at φ8, Max. Load at φmax and Custom at the angle
    typed.
  - **The designs are bracketed by brute force.** 307 cases — the four
    design types, close-wound and loose, four arm sets covering every arm
    type, the three corrections, three loads, the diameter and stroke
    options, the mounting, both directions of load, moments typed — are
    walked wire by wire and coil by coil with the conditions written out
    a second time: the engine's design is the brute force's in every
    case (the 5 that ask for the nearest value find one equally near),
    a bent arm gets the least bending radius its stress allows on a
    0.01 mm grid, the design passes its own check, and the 6 that nothing
    carries are refused by name. Work Forces Calculation gives the
    moments of the page's rate (φ1 = 20°, φ8 = 65° → M8 = 0.52557 Nm), and
    moments typed are the same spring as forces typed. Five deliberate
    breakages of the engine — the bend radius, the loose index limit,
    design type 4's rule, the Wahl factor, the D28 formula — are each
    caught.
  - **The solid, built in FreeCAD.** `tests/freecad_spring_solids.py`
    builds 23 torsion springs through the generator's own builder — the
    default at Min., Working and Max. Load, free and at a Custom angle;
    five arm pairs that put every type at both ends, each wound up,
    opened, and loose (t = 7 mm); a left hand on a placed axis; d = 0.5
    and 6 mm — and every one is a valid single solid within **0.001 %**
    of the wire's area times its centreline's length, its extent along
    the axis where the centreline puts it to 2e-3 mm. Two straight arms
    on 0.6 of a turn are refused.
  - **The panel is checked separately** (`tests/test_torsion_panel.py`,
    16 sections): every control of both tabs against the pages, which
    fields are typed and which computed under each calculation, design
    type, length input, load input and assembly input, the work forces,
    the four designs taken back into the fields, the correction, the
    material lock, the two dialogs, the Model and its angle field, the
    calculation off, the build — the engine's centreline at the state
    asked for, its straight runs swept as lines, mirrored for a left
    hand — the preview and the reference image. The values it expects
    are worked out in the test from the formulas, not read from the
    engine. **25 deliberate breakages** of the panel are each caught; one
    — with the calculation off, an L0 that did not follow a typed n —
    got past the first version of the suite, which now checks it.
- **Key connection generator** — the engine behind the component
  generator. The strength side is transcription from a published page, so
  the question is whether it was transcribed correctly; the geometry side
  is computed, so the question is whether it is right. Three of the
  published formulas turned out to be wrong, and each is proved wrong
  rather than quietly replaced:
  - **The minimum shaft diameter is short by a factor of ten.** Restored
    with the 10³ the page omits, it inverts the textbook
    `τ = 16T/(πd³)` exactly (**1.3e-15** over 12 cases). As printed it
    cannot: the page puts the torque in Nm and the answer in mm with
    nothing between them, and N·m/MPa is 10³ mm³, whose cube root is not
    a millimetre — a 98 Nm shaft comes out **2.040 mm** instead of
    **20.40**. The English-unit page makes the identical omission in its
    own units (torque in lb·ft, answer in inches, no factor of 12), and
    **both pages carry the conversion two formulas later**, in F_s and
    F_h, so the convention is the page's own and only this formula
    departs from it.
  - **The hub's force arm is printed with the wrong sign, in both
    languages.** `d/2 − h − t − s` puts the arm at **28.344 mm** on a
    40 mm shaft — a radius of 14.17 mm, inside a shaft whose own radius
    is 20, where a hub cannot reach — and it does that on every section
    tested. Three things settle `+ h`: the printed form is geometrically
    impossible; `+ h` is the only sign that makes the hub formula the
    same construction as the shaft's, which is the sum of its flank's two
    end radii; and the page's own `h_k = h − h_s − 2s` puts the top of
    the hub flank at exactly `d/2 + h − t − s`, which is the radius
    `+ h` produces. The English page repeats the error verbatim,
    subscript included, so it is one mistake translated rather than two.
  - **The minimum key length is the max of the two flanks, not the min.**
    The page prints `L_min = min(L_mins, L_minh)`. On a test joint the two
    flanks ask for **58.988 mm** and **94.677 mm**; at the page's min the
    governing flank's safety is **0.9346** against the **1.50** the length
    was asked to deliver — short by exactly the ratio of the two lengths —
    and at the max it is **1.5000** to the digit. That is the page
    contradicting itself: substitute its own design length into its own
    pressure formula and its own Strength Check, two paragraphs later,
    fails.
  - **The flank geometry is built twice.** Over six DIN sections the flank
    heights agree with the groove drawn as a plane at x = b/2 cut between
    the groove floor, the shaft circle and the key top, to **7.1e-15 mm**,
    and the two flanks plus the two chamfers add up to the key height to
    the same. The force arms are the sums of the radii at the two ends of
    their own flanks to **0.0e+00 mm** — which is what makes the page's
    stray `+ d/2` term readable at all: it is the radius where the flank
    meets the shaft circle, and it is exactly d/2 there.
  - **Length and pressure are each other's inverse.** Designing a length
    and then checking the pressure at it returns the desired safety on the
    governing flank to **1.5e-16** over 8 cases. They are separate
    transcriptions from the page, so that checks the transcription rather
    than restating it.
  - **The simplified calculation is the general one with the geometry
    thrown away**, and that is shown rather than asserted: rebuilding it
    from the general formula with the force at d/2 and the height at
    h_st/2 gives the same number to 1e-12, and against the general
    calculation it is **6.9 %** out because the real flanks are shorter
    than h/2 and sit at different radii.
  - **A hollow shaft is solved as well as ruled.** Bisecting
    `τ = 16 T d_o / (π(d_o⁴ − d_h⁴))` reproduces the tube's own torsion
    stress to 1e-9 on all 15 cases, so it is a second construction and not
    a rearrangement. Against it the published rule — size as solid, floor
    at 1.5 × the bore — is **light on 9 of 15 cases, worst 4.7 %**. The
    panel reports the published number, so it can be compared with
    Inventor's, and names the shortfall. The page's two hollow-shaft rules
    are read in sequence, which collapses them to that floor; read as
    alternatives they are not monotonic — a shaft needing 0.9 d_h would be
    given 1.1 d_h while one needing 1.1 d_h would be given 1.5 d_h — and
    no sizing rule means that.
  - **The four loading factors are the published tables.** Ka reproduces
    all 12 cells of the application table and rises along both axes; Kf
    and Kw hit every table point exactly and read between the decades in
    logs; outside the tables they clamp rather than extrapolate. A fixed
    joint takes Kf and a flexible one Kw, which is what the page's
    *formulas* do — its symbol list says the opposite, and the Loading
    Conditions page settles it by giving Kw in revolutions and noting it
    is "only for flexible joints".
  - **The section tables are checked by the clearance the standard
    schedules.** All 26 DIN 6885-1 rows have `t1 + t2 − h` equal to the
    standard's own clearance over the key (0.2 mm up to h = 3, 0.3 to
    h = 10, 0.4 above), the diameter bands are contiguous with no gap and
    no overlap, the widths rise with them, and no section is as wide as
    the smallest shaft it is listed for. **That check has already earned
    its keep**: the 100 × 50 section went in with t2 = 19.5, which clears
    the key by 0.5 mm where every other tall section clears it by 0.4 and
    where every other large t2 in the standard's own column ends in .4.
    It was a transcription slip and is now 19.4. The 25 ANSI rows carry
    exactly 1/64 in of clearance, the square series is square on every row
    and the rectangular one never is.
  - **Two keys give 1.5 times one, not twice**, to 1e-12 — which is
    Km = 0.75 doing its job and is where the page's own "1.5 times" comes
    from. A rounded end carries nothing, and the flank pressure moves by
    exactly the bearing-length ratio to 1e-12.
  - **The panel is tested as a panel.** 19 sections drive the real widget
    tree against a mocked Qt: the three standards and what each gives a
    40 mm shaft, the Update button lighting only when the section is off
    the diameter, the length list narrowing to the section's band, the
    angle live only for two keys, each groove type's bearing length, an
    existing groove taking four controls out of your hands, the derived
    load going grey and being written back, the material fields locking to
    the database and keeping your own number through a material change,
    the Loading Conditions dialog's four tables, and the Results pane
    *leaving out* a row that has no value instead of showing it as zero.
    Three real defects came out of it: a profile frame whose three axes
    were not independent — which lays the key's outline down on a line and
    which nothing downstream noticed — a spin box range that could not be
    read back at all, and a "nothing was built, see the messages above"
    note that erased the messages above. All three are fixed, and the
    first two are now refused at source rather than left to be noticed.

- **Cams** — every law moves the follower exactly h; only cycloidal and the
  polynomials start **and** finish at zero acceleration; peak accelerations
  are asserted in order (parabolic 40.5 < harmonic 50.0 < 3-4-5 58.5 <
  cycloidal 63.7 < 4-5-6-7 76.1), which is the trade the choice is about; v
  and a agree with a finite difference of s to 6e-5 and 8e-6 (the parabolic
  *acceleration* is excluded on purpose — it steps at mid-rise, which is the
  law, not an error); and the peak pressure angle falls 31.8° → 15.9° as the
  base circle grows. This routine and the one below predate the disc cam
  generator and are kept, because they exercise the older `DiscCam` path and
  because an independent second check of the same physics costs nothing.
- **Generated gear geometry** — the tooth is drawn and then *measured*: the
  thickness is read off the generated outline by counting where the polygon
  crosses a circle, and compared with s_y = d_y(s/d + inv α − inv α_y), which
  shares no code with it. Six gears from m = 1, z = 127 to m = 8, z = 11 at
  shifts −0.2 to +0.5 agree to **under 6e-4 of a module** (0.04 to 0.54 µm) at
  the reference circle, and the outline reaches its tip and root circles to
  1e-9. The residual is the chord sagging inside the involute, and it is held
  to that claim three ways: it **halves** each time the flank sampling doubles
  (1.4e-3 → 7.9e-5), it is the **same fraction of the module** at m = 1, 2, 4
  and 8 to within 2 % — which is what a chord error must do and a formula
  error need not — and its **sign is always the same**, the drawn tooth
  always the thin one, which is the safe side. Tip shortening is checked to
  move the tip and leave the root alone.
- **Mono-symmetry in M_cr** — `z_j` was computed and then dropped, on the
  grounds that its sign wasn't known. Dropping it is **not neutral**: it
  overstates M_cr for the orientation that puts the smaller flange in
  compression, which is the one that buckles first. The three-factor form
  (C₂z_g − C₃z_j) is now in, M_cr is evaluated **both ways up**, and the check
  takes the lower. Every doubly symmetric section has z_j = 0 and both
  orientations return the identical value — bit for bit what it returned
  before — and so does a channel, whose asymmetry belongs to the shear centre
  and not to z_j. On the mono-symmetric ones the two orientations straddle
  the old answer and show how far the wrong side of it it was: **T 100×100×10
  15 % high, T 120×120×12 19 %, L 100×100×10 24 %**, with M_cr ratios of
  1.33 to 1.54 between the two ways up. The sign z_j carries is confirmed
  against which half of the section actually has the greater ∫x²dA, worked
  out by clipping the section at its centroid — two unrelated routes to the
  same fact, which is what makes the sign something other than a
  recollection. The formula is checked to be C₁t₁(√(a + (C₃z_j)²) + C₃z_j) to
  1e-6 at four values of z_j, C₃ is checked to enter only as the product
  C₃z_j, and load height and mono-symmetry are checked to combine as the
  single term they are.
- **Rolled radii on channels, angles and tees** — a section is now described
  once, as its sharp outline plus a radius per corner, and one rounding
  routine serves concave root fillets and convex toes alike. A right-angle
  fillet moves exactly (1−π/4)r², checked convex on a square at three radii
  and concave on an L (one fillet) and a channel (two). The routine
  reproduces the hand-built, separately validated IPE 300 fillets to
  **0 mm²** at the default sampling — two unrelated constructions, one
  answer. Radius 0 is the *identity*, so every sharp section in the library
  is byte-for-byte what it was. A radius too big for its corner is cut to the
  largest that fits (r = 400 at a heel with 90 mm of edge each side gives
  exactly the r = 90 fillet) rather than crossing the next edge. The radii
  themselves are **not** in the library for the standard channels and
  angles — that is table data, and a recalled table is worse than none — but
  a `sections_user.csv` row carrying them now reaches the section properties.
  The channel's flange taper is given as the two *thicknesses* it is, at the
  web face and at the toe, deliberately not as a slope: that choice came out
  of making the error first, since a tapered channel's catalogue thickness is
  quoted partway along the flange, and pairing it with the standard's 8 %
  slope loses a tenth of the area.
- **Generated cam geometry** — the dwells are the check: while the follower
  sits still the surface *is* the base circle, so three rise/return law
  combinations all come back to a cut radius of exactly **40.000000000** and
  **65.000000000** mm for R_b = 40, h = 25, to 1e-9, with nothing in the
  construction told to do that. With the follower offset 8 mm the pitch curve
  runs R_b+R_r to √((s₀+h)²+e²) and not s₀ to s₀+h — the roller centre is off
  the radius — and the cut profile still returns to exactly 40. **The check a
  cam profile cannot fake**: no roller centre may come closer to the finished
  surface than the roller's own radius. The generated surface is touched at
  exactly **10.000000 mm** and never entered. Offsetting the pitch curve along
  the *radius* instead — which looks plausible and passes every dwell check
  above — lets the roller cut **2.35 mm** into the cam. That is how the error
  was found: it survived the dwell tests and died on the envelope test.
- **Pins** — area, 2×0.6A·f_up/γ_M2, M_Rd = 1.5W_el·f_yp and
  M_Ed = F(b+4c+2a)/8 to 1e-6, and closing a 1 mm gap drops the bending
  utilisation 0.387 → 0.364.
- **Power transmission** — **Hertz** line contact: the two expressions for p_max
  agree to 1e-12 and integrating the semi-elliptical pressure returns the
  load exactly. **Key**: a round-ended 12×8×56 has 44 mm effective and the
  bearing/shear ratio is exactly b/(h/2). **Spline**: k is exactly a divisor,
  so k = 0.75 costs a third more pressure than k = 1. **Belt**: the exact
  open-belt length against the series formula everyone quotes (−0.105 % at a
  tight centre distance), the two wrap angles summing to 2π, P = (T1−T2)v and
  T_c = m′v² to 1e-6, and the capstan ratio exp(fθ/sin(β/2)) exactly — with a
  flat belt of the same friction and wrap needing 1344 N where the V-belt
  needs 855. These two routines predate the V-belt generator and are kept,
  because they are now its outside check: the multi-pulley solver and the
  generator's tension routine are asserted against them, and nothing in
  either calls the other. **O-ring**: the 85 % fill the groove width was solved for comes
  back out of it.
- **Tolerance stack-up** — worst case ±0.300 exactly on three ±0.1
  contributors; RSS σ equals 0.1√3/3 to 1e-12; 400k Monte Carlo samples land
  0.1 % from it (they must, since RSS *is* the independent-normal answer); an
  asymmetric +0.20/−0.00 band keeps its nominal in the worst case and centres
  at 10.10 for RSS; Cpk equals Cp when centred and drops to 1.155 (0.20 → 266
  ppm) when the mean shifts 0.1.
- **Load height for M_cr is measured from the shear centre**, not taken as
  half the depth from the centroid. Unchanged on every I, channel and tube
  (a channel is symmetric about the axis it bends about, so its shear centre
  is at mid-depth too) and asserted so to 1e-9; on a tee it moves from 50.0
  to **5.54 mm**, because the shear centre sits up at the flange so a load on
  that flange is applied almost *at* it. M_cr over 6 m goes 16.85 → 17.92 kNm.
- **An exact polygon monomial integrator** backs the third moments: checked
  against a 10×10 square by hand to the fourth order, with a hole subtracted
  correctly, and asserted to reproduce the section engine's own A, I_z and
  I_y on six section kinds to **2e-15** — the same numbers already checked
  against the catalogue. The **mono-symmetry parameter z_j** built on it
  comes out zero on all **177 symmetric sections** in the library (worst
  6e-16 of the depth) and substantial where it should be: 31.7 mm for a tee,
  −33.0 mm for an angle. It is computed and stored but *not* yet applied to
  M_cr — its sign follows which flange the moment puts in compression, which
  the member check does not track, and applying it inverted would **raise**
  M_cr on the very sections where it matters.
- **Warping constant and shear centre, from the mid-line.** I_w for a
  *channel* had been taken from the doubly-symmetric I formula
  t_f b³(h−t_f)²/24 — not an approximation but the wrong formula, since a
  channel's shear centre is not at its centroid. DynFrame now computes the
  thin-walled definition directly: walk the mid-line accumulating the
  sectorial coordinate, move the pole to the shear centre (the pole making
  the normalised coordinate orthogonal to both x and y), integrate
  ∫ω̄²t ds — every integrand at most quadratic along a straight segment, so
  each is integrated in closed form. It is validated where theory gives the
  answer outright: a doubly-symmetric I reproduces the closed form to
  **1e-12** on five sizes with the shear centre on the centroid (and that
  closed form is within 0.5 % of published I_w); a tee and both an equal and
  an **unequal** angle — the unequal one has I_xy ≠ 0, which is the case that
  actually tests the pole solve — put the shear centre **exactly on the
  junction** of their mid-lines (to 1e-14 mm) where theory requires I_w = 0,
  and it comes out 1e-22. A UPN 200's shear centre lands 22 mm beyond the
  back of the web, and its I_w was **32 % low**.
- **Torsion constant, solved rather than summed.** The Prandtl stress
  function is solved on the real section outline (∇²φ = −2, φ = 0 on the
  boundary, I_t = 2∫φ dA) by finite volume with conjugate gradient, using
  the *real* distance to the boundary wherever it falls between grid lines.
  Validated first where the answer is **exact, not published**: a circle
  against πd⁴/32 (−0.016 %), an ellipse against πa³b³/(a²+b²) (−0.017 %),
  a square against 0.140577a⁴ (+0.010 %) and a 10:1 rectangle against
  0.3123bt³ (+0.134 %). On rolled sections it then lands within **2.2 %** of
  published I_t (IPE 200/300/400/600, HEA 200, HEB 200/300) where the
  thin-walled (1/3)Σbt³ was **17–29 % low** — the suite asserts both, and
  that the old sum really was the lower of the two. A closed SHS is checked
  to keep Bredt's 4A²t/U untouched, and I_w was already exact. About 0.1 s
  per section, cached.
- **Section catalogue** — every family is reachable and none is listed twice
  under one standard; a family published under several (IPE is DIN 1025-5 and
  EN 10365 alike) is reachable under each. Every user-table row is validated
  with a reason — too few columns, an unknown shape, a missing, zero or
  non-numeric dimension, a missing name, a name that clashes with a built-in
  size — and a good row is checked to land in the library for real: Round D777
  comes out with A = 474168 mm² against πd²/4 = 474168 and sits at its own
  category/standard/family. The shipped `sections_user.csv` is asserted to
  contain no data rows, i.e. no invented section dimensions.
- **Materials** — every one of the 87 densities is converted back to kg/m³
  and required to be physical (370–11340 across the table), every E, G and
  strength positive, every ν below 0.5, and G checked against E/2(1+ν) —
  E/16 for timber, which gives C24 688 MPa against EN 338's 690, and E/2.4
  for concrete. Mass per metre is checked against hand figures: SHS 100x100x6
  comes out 17.71 kg/m on 2256 mm² (100²−88², by hand) and a 300×300 C30/37
  column 225.0 kg/m (0.09 m² × 2500). **This caught a real bug**: the three
  concretes carried 2.5e-9 kg/mm³ where steel carried 7.85e-6, so every
  concrete member was a thousand times too light — no self weight and no
  seismic mass. Densities are now written in kg/m³ and converted once.
- **Equivalence is tested, not assumed**: the same model through both routes
  agrees to 9.4e-12 on frequencies and 1e-5 on mode shapes, with supported
  DOFs exactly zero in both. Banded buckling matches dense to 1.1e-12.
- **Lanczos** (shift-invert, M-inner-product, twice-reorthogonalised) is exact
  to 2e-15 given a large enough Krylov space, M-orthonormal, monotone in the
  Krylov size, and honestly not-converged when cramped. `_frame_eigen` takes
  it when it certifies itself and falls back to subspace iteration otherwise,
  so an uncertified answer is never returned while a certified one exists.
- **Buckling** cannot reuse the vibration solvers, which factorise the
  projected mass: the geometric stiffness is indefinite as soon as a
  structure carries tension. It projects first and factorises the projected
  *stiffness* instead. Verified against dense with Kg up to 50 % negative,
  with the returned pairs satisfying K·φ = λ·G·φ, and an all-tension frame
  correctly reporting no buckling at all.
- Convergence flags are **contract-tested**: a flag may legitimately read
  False on a hard case, but it must never claim convergence the residual does
  not support.

## 3. Scope and honest limits

DynFrame reproduces **Robot's workflow and core engineering** on FreeCAD's
kernel. Known gaps (see the README): warping torsion is a separate
closed-form command for the standard cases, not a general 7-DOF warping
element, and is not folded into the member code check; the Table-6.6 α
effective-length chart (enter l_eff manually for a row beside the
beam flange); pile groups are analysed under a rigid cap, so their
geotechnical capacity and group (shadowing) effects are still EN 1997 work
done separately; automatic code detailing/drawings. CFD stays with OpenFOAM
(see `CFD_with_OpenFOAM.md`).

### What the spur gear generator does *not* do

Said here rather than left to be discovered:

- **The full ISO 6336 life, lubricant and surface factor set is not
  implemented.** Z_NT, Z_L, Z_V, Z_R, Z_W, Z_X, Y_NT, Y_drelT, Y_RrelT and
  Y_X default to 1.0, and so do AGMA's Z_N, Y_N, Z_W, Y_θ and Y_Z. They are
  editable in the Factors dialog, and **every one still at 1.0 is named in
  the Summary of Messages on every run** with what it covers. A safety
  factor computed with them at unity is an endurance-limit figure at
  reference conditions, not a life calculation, and the Required Life field
  records the requirement without yet feeding a life factor.
- **DIN 3990 and CSN 01 4686 return the ISO 6336 numbers.** The Method B
  equations are shared — ISO 6336 was developed from DIN 3990 — and those
  are what run. What separates the standards in practice is their own life
  and material data (DIN's Z_NT/Y_NT curves and its Part 41 vehicle-gear
  annex, CSN's material tables), and none of that is implemented. The panel
  says so in the Summary of Messages rather than letting three menu entries
  imply three calculations. Only the CSN **accuracy grades** come from its
  own table.
- **AGMA's Y_J is derived, not charted.** It is computed from the tooth root
  section this pair actually has, via Y_J = cos β/(Y_F·Y_S·Y_β·Y_ε), so both
  routes measure the same tooth. AGMA's charted J assumes the load at the
  highest point of single tooth contact with AGMA's own tip-relief
  assumptions, so a value off the chart can sit **20–40 % above** this one
  and give a lower bending stress. The notes say this every run.
- **The material figures are indicative, not certified.** 15 grades with ISO
  6336-5 quality MQ values at a stated hardness: a group minimum, close to
  measured values for those grades but not a certificate for the steel you
  will buy. The panel carries the warning and the row unlocks for the
  producer's own data.
- **Heat treatment is recorded, not applied.** Choosing a treatment stores
  it; it does not alter the allowable stresses or switch factors on. Pick a
  material whose treatment matches.
- **Feature placement is not an assembly feature.** FreeCAD has no assembly
  context here, so a gear set to *Feature* is placed as its own solid at the
  same position. The geometry is identical; the parent link is not — and the
  panel says so.
- **Facewidth, bore, hub and web are not strength-checked as a blank.** The
  tooth is checked; the body carrying it is not.
- **The teeth-mesh and rack animations are kinematic pictures**, drawn from
  the geometry at a sequence of angles. They are not a contact analysis and
  show no load, deflection or transmission error.

### What the V-belt generator does *not* do

- **Belt mass per metre is not carried for any section.** It is a maker's
  figure and the sections carry none, so the centrifugal tension F_c = m′v²
  takes it as an argument. Left blank, F_c is **taken as zero and the panel
  says so** — the tight side is understated by that much. The field is white
  and empty for exactly that reason.
- **4 of the 21 sections have no standard length list yet** — 3V, 5V, 8V and
  E. Their ratings, widths and minimum pulleys are all carried; what is
  missing is the published length table, so the panel offers "none
  published" rather than a plausible series. The drive is still solved and
  still built — the geometry, the wrap, the centre distance and the turning
  are all reported, and the belt is named for the length the geometry gives
  — but there is nothing to fit it to, so it is not rated. That is a gap
  here and not a fault in the drive, and the message says which: returning
  one failure for this and for pulleys that reach inside one another meant
  a 3V drive was told its pulleys overlapped when they did not.
- **The rating is withheld outside the published span, not extrapolated.**
  The tables for a section run over a fixed diameter and speed range; past
  either end `basic_power_rating` returns `None` and the Summary of Messages
  names the span. The (d_p·n) term is cubed, so extrapolating it would not
  go gently wrong.
- **c₃ falls back to 1.0 for a length the table does not cover, and says
  so.** 1.0 is the factor *at the base length*, not a safe default: a belt
  well away from the base length is worth noticeably more or less than that.
  The message says which belt and which length.
- **The groove angle carries the common value per section, not the diameter
  threshold.** The published tables narrow the groove below a stated
  diameter, because a small pulley splays the belt's flanks. This module
  carries one angle a section and does not claim the refinement.
- **The pulley solid is a drawing of a pulley, not a rated one.** The rim
  stands h_d proud of the datum and the groove is revolved to the datum line
  — so the datum diameter is right by construction — but the hub, the web,
  the keyway, the balance and the rim stress are not there. Nothing in the
  calculation is read off the solid.
- **The slip curve is read, and the exploitation factor with it.** The slip
  comes off the published curve by interpolation between measured points,
  not from a creep model of the cords. Past φ = 0.652 the curve is vertical
  and the engine returns no slip at all rather than a number off the end of
  it.
- **A reversing idler bends the belt backwards and that cost is not
  modelled.** The geometry handles it — a pulley wrapped from outside the
  loop is solved correctly and the turning invariant confirms the result is
  still a belt — and the service factor's idler addition is the only place
  it is paid for. The extra flex fatigue in the cords is not computed.
- **Belt flex frequency is reported against a flat limit.** `f_b = kv/L_d`
  against 100 s⁻¹, which is the usual figure; it is not a fatigue
  calculation and it does not vary with section or construction.
- **The friction coefficient is one number per pulley.** Its default,
  0.1614, is the value that puts the published slip curve's runaway point
  where it is — it is not a round number because it is not a guess — and
  "Modify friction with belt speed" applies a linear change you supply. It
  is not derived from the belt's compound, the pulley's finish or the
  temperature.
- **A flat pulley transmits nothing, and a drive of nothing but flat
  pulleys is said rather than raised.** It rides on the belt's face, so it
  is an idler and no more; the rating is read on the smallest *grooved*
  diameter, not on whatever happens to be smallest. With no grooved pulley
  at all the geometry still stands and there is simply no drive to rate —
  which used to be a `ValueError` from `min()` on an empty sequence, printed
  by the panel as "min() iterable argument is empty".
- **Insert as decides whether a pulley is built.** Component is built,
  Existing is taken to be in the document already and Virtual was never
  meant to be in the model — and all three are in the belt, the wrap and
  the rating. Building all three, as this first did, makes two of the three
  choices decorations and drops a second pulley on top of the one you
  pointed at.
- **Fixed position by selected geometry is a placement mode, not a
  constraint.** Choosing it records the intent and the pulley stays where
  its coordinates put it; this workbench does not read a face out of the
  document and attach the pulley to it.

### What the bearing generator does *not* do

- **C and C₀ are catalogue values, and 102 of the 432 bearings do not have
  them here.** Where this workbench carries a capacity the field is grey and
  read-only; where it does not, the field is white and empty and the panel
  **declines to produce a life** until you type your maker's figure. The
  values that are carried are representative of the series, not a particular
  maker's current catalogue, and the audit above checks them against each
  other and against nobody.
- **The generated solid is a drawing, not a rated bearing.** Internal
  proportions are reconstructed from the boundary dimensions, which is why
  inverting ISO 76 through them gives f₀ = 11.8–15.8 against the quoted 21.
  `build_geometry` draws; `rating_dynamic` and `rating_static` run only from
  numbers you give them, and the module will not feed one into the other.
- **a_SKF is read off the diagram, not computed.** The hard half — κ, from
  the oil's actual viscosity at temperature and the viscosity the bearing
  needs at this size and speed — *is* computed, by ASTM D341. The last step
  from (κ, η_c·P_u/P) to a_SKF is yours to read off the diagram; the control
  is bounded to the 0.1–50 the diagram covers, and the engine re-checks both
  ends for callers that drive it from a script instead.
- **a2 and a3 are judgements, and are left as judgements.** Material and
  operating-condition factors come from the user with guide text beside
  them; Inventor does not compute them either. An a2 above 1 with an a3
  below it is flagged, because that combination usually means the two have
  been read off the wrong rows.
- **No ISO 281:2007 integral life.** The life is the modified rating life
  with factors, not the a_ISO integral over the stress distribution inside
  the contact. For the bearings and loads this panel is for, the two routes
  are the same calculation with different factor curves — but it is the
  factor route that is implemented, and a_SKF is SKF's curve for it.
- **Fits are tabulated, not solved.** Shaft and housing tolerances come from
  the four ISO 286 seat tables with the loading band read off your own C/P;
  the resulting interference, the hoop stress it puts in the ring and the
  internal clearance it eats are not computed.
- **Friction and limiting speed are rules of thumb and are labelled as
  such.** A constant friction coefficient per family and a d_m·n speed limit
  calibrated to published values within a factor of 1.14 — enough to size a
  motor and to catch a bearing being run twice as fast as it should be, not
  a power-loss or a thermal calculation.
- **Life is fatigue life.** It says nothing about the seal, the grease's own
  life, or the cage — and when κ < 1 the panel says in words that wear will
  end the bearing before fatigue does, so the life number above it is not
  the one to design to.

### What the parallel spline generator does *not* do

- **The ISO 14 tables were not read off the standard.** No licensed copy of
  ISO 14, BS 5686 or DIN 5462/5463 was reachable from this machine; two
  attempts to fetch published reproductions were refused. What is checked
  is the two series against each other and each row against the
  circumference, which catches a mistyped width, a mistyped tooth count and
  a transposed row. It would **not** catch an outside diameter wrong by a
  millimetre in both series at once. Check a dimension against the standard
  before cutting metal. SAE J499 does not have this problem: it is defined
  by ratios, and the ratios check each other exactly.
- **The heavy series and the other national standards are not here.** DIN
  5464 heavy, DIN 5471 and 5472 (machine-tool splines), GOST 1139 and JIS
  B 1601 are real standards this generator does not offer. They are left
  out rather than reconstructed from memory: a wrong dimension produces a
  wrong part, and the internal checks that make ISO 14 and SAE J499
  defensible have no counterpart for a table that stands alone.
- **The chamfer is a default, not a table lookup.** `h_st = h − 2s` is the
  page's, but `s = 0.3 mm` is this panel's choice. On a small spline it
  carries a quarter of the capacity, so it is drawn in the preview and
  named in the Summary rather than left to be discovered.
- **No tolerances and no fit.** The teeth are built to the nominal section
  with no side clearance. ISO 14 centres a spline on its inner diameter and
  tolerances the width separately; neither is in this table. Inventor's
  tolerance dialogs are for involute splines, and there is no parallel-spline
  equivalent in its help.
- **The grooves are tool solids, not cuts.** There is no shaft and no hub in
  the document to cut. A generator that invented one would put a part there
  nobody asked for.
- **Select Existing records intent; it does not measure.** Nothing goes and
  reads the groove already on the shaft.
- **Shear across the teeth is not checked.** The published method is a
  pressure method. A spline's teeth are short and wide and pressure governs
  in practice, but that is a judgement this generator inherits rather than
  one it verifies.
- **The involute spline generator is a separate tool and is not this one.**
  ANSI B92.1, ANSI B92.2M, ISO 4156, CSN and GOST involute splines, the
  crowned joint type, the tooth-side contact factor K_s and the five
  tolerance dialogs belong to it.

### What the involute spline generator does *not* do

- **The standards were not read off licensed copies.** What is built is
  what Inventor's help pages give, and the relations those pages state are
  checked against each other and against geometry. A dimension the pages
  do not state is not invented: check a drawing against the standard
  before cutting metal.
- **The tolerance class does not change the solids.** The help says every
  class shares the same maximum-material limits; the class goes into the
  designation and the dialog says so. The fit does move the solids — the
  shaft's tooth and major diameter shift by the fundamental deviation.
- **The involute is a close polyline.** Exact at every vertex, straight
  between them; the Results pane names the approximation.
- **The cutter's run-out is modelled along the root only.** Its arc up
  the flanks is not, and the build note says so.
- **There is no hub groove Radius.** The help page shows one, but an
  internal spline is broached or shaped through, not hobbed, so it has no
  run-out to model; the Hub Groove group explains this instead of
  offering a control that would do nothing.
- **DIN 5480's finishing of flanks is not modelled.** The pages give no
  values to model it with.
- **The Metric method's allowable bending stress is typed, not looked
  up.** The CSN tables behind it are not on the pages. Left at zero,
  bending is not checked and the Summary says so.
- **The kgf allowable-pressure table is not used.** Its units and columns
  are mislabelled; the MPa page is used instead. The one bound on which the
  two disagree is named above.
- **Splines are tool solids, not cuts**, for the same reason as the
  parallel splines: there is no shaft or hub in the document to cut.
- **Select Existing records intent; it does not measure.** It does not read
  the groove already on a shaft.

### What the key generator does *not* do

- **The section tables are a transcription, not a reading of the
  standards.** DIN 6885-1 and ANSI B17.1 are not reachable from this
  workbench. What is checked is each table's internal consistency — the
  clearance schedule, contiguous bands, rising widths — which catches a
  mistyped depth, a dropped band and a transposed section, and which did
  catch one. It cannot catch a row that is wrong in b and h together.
- **The allowable pressures are classical practice and are not
  validated.** They sit at roughly Re/2.7 for a fixed steel joint, and
  nothing here validates that constant; a check that divided Re by 2.7 and
  found Re/2.7 would be arithmetic, not validation. What *is* checked are
  bounds a wrong row would break: every allowable shear is below its own
  material's von Mises shear yield, every allowable shear is below that
  material's allowable pressure, every allowable pressure for a ductile
  material is below its yield, and both rise with Re across the steels.
  **DIN 6892's support-factor route gives a figure around three times
  higher**, so this table is the conservative one and the two are not
  interchangeable. Autodesk says the same of its own database — empirical,
  minimum for a group of materials, replace it with the producer's data
  for a final calculation — and the panel's grey/white convention is there
  so you can.
- **The key is not checked for shear, in the safeties.** The published
  method checks flank pressure and nothing else. The shear across the
  key's width is computed and reported beside the safeties, but it does
  not enter them, because folding it in would stop the numbers being
  comparable with Inventor's. On a normally proportioned key the pressure
  governs anyway; on a very short, very wide one it may not, and then the
  reported shear is the number to look at.
- **Nothing checks the shaft for anything but torsion.** The minimum shaft
  diameter is a pure torsion sizing with the application and life factors
  on it. Bending, combined stress, the stress concentration the keyway
  itself puts in the shaft, and fatigue at the groove's corner radius are
  all outside it — and the keyway is one of the sharper notches a shaft
  carries, so a shaft that passes here can still fail there. The shaft
  generator is where that calculation lives.
- **The grooves are tool solids, not cuts, and not constraints.** There is
  no shaft and no hub in the document to cut, so the generator makes the
  solids to boolean out with and says so. Inventor's own fixing of the
  shaft and hub grooves to one another by a constraint has no equivalent
  here: FreeCAD has no assembly feature this could attach to, so Reference
  1, Reference 2 and Orientation record the intent and place the geometry
  rather than binding it.
- **Select Existing does not read a groove out of the document.** Choosing
  it records that the groove is not the generator's to make, takes the
  groove type and the cutter radius out of your hands and stops the shaft
  groove being generated. It does not go and measure the groove that is
  there; the section on the Calculation tab is still the one the
  calculation uses.
- **The key is assumed to bear over its whole functional length.** A key
  longer than about 1.6 times the shaft diameter does not: the shaft
  twists away from the far end and the near end takes nearly everything.
  Nothing here models that, so a long key's safety is optimistic, and a
  second key or a spline is the answer rather than a longer one.
- **No fits, no tolerances, no press-fit share.** The section is nominal
  throughout. A key is in practice a transition or interference fit in the
  shaft groove and a clearance fit in the hub, and an interference hub
  carries part of the torque by friction before the key sees it; none of
  that is here, and all of it makes the real joint stronger than this
  says.
- **Kf and Kw are life factors, not a life.** They take the capacity down
  for a number of cycles or revolutions you supply. The panel reports a
  safety at that factor; it does not report a life, and running past the
  cycle count you entered is not a result it can give you.

### What the disc cam generator does *not* do

- **The motion library is the handbook's, and the handbook is a cam
  handbook, not a standard.** The thirteen functions and their maxima come
  from Autodesk's published formula page, which is itself a transcription of
  the classical literature. Matching it to 2.2e-02 means this workbench
  agrees with that page; it does not make either of us a normative source,
  and the two formulas corrected above are a reminder that the page can be
  wrong.
- **The torque is the power balance, not Inventor's formula, and they
  differ.** `T = F ds/dφ` is exact. Inventor prints `T = F r tanγ`, which
  is that expression's zero-eccentricity case; on an eccentric follower the
  two differ by exactly `F e` — up to 2376 N·mm on the test cam. Numbers
  from this panel will therefore not match Inventor's on an eccentric
  layout, and the deviation is stated in the Summary of Messages rather
  than hidden.
- **A spherical follower's pressure is not the handbook's.** The handbook
  prints only the line-contact formula and offers it for both follower
  shapes. A ball has no width, so this workbench solves Hertz's elliptical
  point contact instead and says so. On the same cam that is 2014 MPa
  against 314 — a factor of six, so the two cannot both be used for
  comparison, and the line formula is the one not to use for a ball.
- **Swinging-arm lift is measured along the arm.** `h = l_a Δθ`. The
  handbook does not say which arm the lift is quoted on — the arm to the
  roller centre or the reaction arm — and the choice scales every lift. The
  panel states which it used.
- **The blank radius and the groove depth are not generator inputs.** An
  inner or both-path cam has to be cut from a blank, and a groove has to
  have a depth; the generator's Design tab offers neither. This workbench
  derives both from the profile it just computed and names the value it
  chose in the Summary, which is the honest form of a number nobody asked
  for.
- **A spring is a rate and a preload, not a spring.** Follower force takes
  `c` and the preload as given. It does not check the spring, its natural
  frequency, or whether it surges — and follower lift-off is reported from
  the static force balance at the quoted speed, so a cam that holds contact
  on the balance may still skip on a resonance this does not look for.
- **Contact pressure is Hertzian and therefore elastic.** It carries no
  lubricant film, no EHL correction, no surface finish, no subsurface shear
  and no contact fatigue life. The material table's allowable pressure is
  an indicative figure at a stated condition, not a certified one, and a
  margin against it is a sizing check rather than a durability prediction.
- **The follower is rigid and the cam is rigid.** There is no shaft
  torsion, no follower bending, no backlash and no clearance in the guide,
  so the acceleration the panel reports is the cam's command and not what a
  real follower would be measured doing at speed.
- **The cut solid is a prism.** The profile is extruded to the roller
  width; it carries no lead-in, no chamfer, no hub, no keyway and no bore
  unless something else puts one there. It is the cam surface, correctly
  built, and not a finished part drawing.
- **Insert as decides whether a solid is built.** Component is built, No
  Model keeps every number and builds nothing, and the panel says which it
  did. Neither is an assembly constraint: FreeCAD has no assembly feature
  this could attach to, and selecting a cylindrical face or a start plane
  records the intent and places the cam, rather than binding it.

### What the bolted connection generator does *not* do

- **There is no Content Center.** The library is this workbench's own:
  ISO 4014, 4017 and 4762 bolts, ISO 7089 and 7092 washers and ISO 4032
  and 4035 nuts, M3 to M36. The dimensions were not read off licensed
  copies of the standards; they are checked against each other above,
  which catches a mistyped row but not a table wrong in every row at once.
  An ANSI thread is calculated but has no fasteners to add, and its
  clearance hole is about 1.1 d rather than a table value; the list says so.
- **No countersunk or counterbored holes, no flanged, round or square
  heads, no sheet-metal nuts, no locking elements.** The hole list has one
  clearance row through the whole grip and, for a blind joint, the
  threaded hole. Per-plate holes and threaded through holes are not
  modelled.
- **No 3D grips and no drag-and-drop.** The Linear distances are spin
  boxes and the length is changed in its dialogs; templates are reordered
  by deleting and adding, not by dragging.
- **Some figures are this workbench's choices, not the pages'.** The
  lengths offered run from 2 d to 10 d (at most 300 mm) in ISO 888 steps;
  the thread engages 1 d in steel, 1.25 d in cast iron and 2 d in light
  alloys; the socket is cut 0.5 d deep; the finite-life line is Basquin's,
  straight on log-log axes from 0.9 S_u at 10³ cycles (the page says only
  that a finite life is calculated); the stroke factors are ISO 6336-1's
  application factors and the thread notch factors Shigley's (the page
  gives neither table's values). The plates' compliance is the page's cone
  model and the head's friction radius the page's 0.7 d, both as printed —
  the spring network above checks how the compliances are used, not the
  cone itself.
- **Fatigue is normal stress only**, by three methods, for one plate
  material. Torsion and bending in the bolt under the working load are not
  in it.
- **Threads are not modelled on the solids.** The bolt is its plain
  shank and the nut its plain bore, as a cosmetic thread would show them.
- **The holes are tool solids, not cuts.** The plates are the user's; a
  generator that cut them would be editing parts it was not given. By Hole
  uses the hole that is there and makes no clearance tool.
- **Placement is recorded, not constrained.** The fasteners are placed at
  the references picked; FreeCAD has no assembly constraint for them to
  hold, so moving the plates afterwards does not move the bolts.


### What the compression spring generator does *not* do

- **The ultimate tensile stresses are typical values, not the page's.**
  Inventor's material table gives the allowable stress as a fraction of
  the ultimate stress and never the ultimate stress itself, because drawn
  wire gets stronger as it gets thinner. The figures here (1800, 1700,
  1800, 1600, 800 and 600 MPa) are typical for wire of about 2 mm, put
  there so the generator opens on a working example; the Database box's
  tooltip says to take the figure on the wire's certificate instead.
- **The two charts are read off the page's pictures.** The buckling chart
  and the basic endurance limit chart are images on the page; they were
  digitized pixel by pixel (the grid lines located, the curve pixels
  averaged) and stored as tables, so they are as good as about a pixel —
  roughly 1 % of each axis — and no better. The endurance curves are the
  page's, for steel; they are applied to the bronze and brass wires as
  they stand.
- **Three readings of the page are this workbench's.** The Installed
  Length's choices are read as Min. Load = L1, Work Load = L8 and Max. Load
  = L9, because the page's own text describing them contradicts itself.
  The design condition printed as "12 d ≤ t < D" is read as 1.2 d. The
  life N is entered in thousands of deflections, the page's unit for it,
  though its chart's axis is in cycles.
- **The transition coils are modelled inside the active coils.** Their
  pitch ramps from d to t over the coils given, so the count of active
  coils is the one the calculation used and the free length is the
  page's formula exactly; the page does not say how they are drawn.
- **Metric only.** There is no English-unit material table or inch wire
  series; the 31.5 in limit on L0 is applied in millimetres.
- **There is no report.** The results go to the Results pane, the Summary
  of Messages and a spreadsheet; Inventor's HTML report is not produced,
  as for the other generators.
- **A ground spring's wire is modelled 0.5 % thin.** Its closed coils
  touch, and FreeCAD cannot cut a solid that touches itself flat at the
  point where it touches; the wire is made 10 µm thinner on a 2 mm wire
  so the cut can be made, and the Summary says so. The mass and the
  calculation use the true wire; only the solid is thin. If even that cut
  fails the check against the closed form, the spring is built unground.
- **The test battery cannot run the solid.** It checks what the builder
  asks FreeCAD for — the centreline, the edges, the section, the grinding
  cylinder — and stands in for the boolean's answer. Whether FreeCAD can
  actually make it is checked by `tests/freecad_spring_solids.py`, which
  needs FreeCAD and is run by hand, on FreeCAD 26.3 so far.
- **Placement is recorded, not constrained.** The spring is placed on the
  axis and plane picked; moving them afterwards does not move it.

### What the extension spring generator does *not* do

- **The hooks' shapes are this workbench's.** The hook page gives each
  type a height band and a picture, not a shape. Here a central hook
  crosses to the axis on a climbing half circle of D/4 and then loops in
  the plane of the axis, a raised hook bends up on 0.3 D, runs straight
  and turns over, and so on (`_hook_local` says how). So the modelled
  wire of a hook is not the page's developed length l0 — a full loop
  here is 54.5 mm of wire against half the page's l0, 46.3 mm, on the
  default spring — and the wire length and mass in the results are the
  page's, not the model's.
- **The hooks are not checked for strength.** The page checks the coils;
  a hook's bending stress, which is often what breaks first, is not
  calculated, by Inventor or here.
- **Some readings of the pages are this workbench's.** "o ≈ D2" and
  "o ≈ D" in the hook page are read as ±10 %. The design condition printed
  as "L0 ≤ D" is read as L0 ≥ D — a free length under the diameter is
  the warning. Where a design type designs the hook, its height is put
  in the middle of the type's band; where it chooses the hook, it takes
  the first type in the page's order that fits the least wire before it
  takes fewer coils. A min. load under the initial tension is a warning
  (the spring stays shut at L1), not an error. The spring pre-stress
  that uses the formula is called "Recommended Pre-stress" here; no page
  read prints its name.
- **A design that moves τ0 leaves the panel on Free Pre-stress.** When no
  wire passes at the formula's τ0, the design is made again with τ0 moved
  within the page's band; the stress it settles on is put in the Free
  State Stress field and the pre-stress switched to Free, so that a
  check afterwards keeps it, and the Summary says so.
- **The results leave out L_minf.** The page's results list carries the
  compression spring's "Limit Test Length of Spring (L minf)"; an
  extension spring has none, and the page's formulas give none.
- **A double twisted loop's load lies off the axis.** Its second turn is
  1.05 d beside the first, so the loop the load bears on is up to about
  a wire's diameter off the spring's axis.
- **Two of the page's notes are not followed to the letter.** Its Loads
  note says the force fields are enabled under Work Forces Calculation,
  which is the one calculation that works them out; here they are
  locked there, as every computed field is. And it calls F0 the "Initial
  Extension", though it is a force; the name is kept.
- **The Spring Reference Image is a fixed key.** It names the basic
  dimensions and dimensions the diameter typed, as Inventor's does; it is
  not a drawing of the spring in the panel — the preview is.
- **Placement is recorded, not constrained**, as for the compression
  spring.

### What the torsion spring generator does *not* do

- **The arms' shapes are this workbench's.** The pages name four arm
  types and give their lengths and a figure, not a shape. Here a bent arm
  runs half a wire straight out of the coil, bends on a centreline radius
  of r + d/2 and runs straight; an axial arm's length is how far its
  tip's centreline stands past the coil's face, and its force acts at the
  radius it stands at, √((D/2)² + (d/2 + r + d/2)²) ± d/2. The wire
  length and mass in the results are the page's, l = 3.2 D n + l_R1 +
  l_R2. The page gives l_R for a straight arm (√(R² − (D/2)²) + 2 d, the
  arm and 2 d) and a hook arm (R − D1/2 + 2 d), R the distance from the
  axis to the arm's end; read the same way, an inward arm is
  D2/2 − R + 2 d and an axial one Lr + 2 d.
- **Some readings of the pages are this workbench's.** The page names
  the arms by what they do (R1 and r1 the working arm, R2 and r2 the
  support arm) and the Design tab by where they are: the start arm is
  taken as the working arm. α is measured between the arms' roots, from
  the working arm round to the support arm the way the load turns it.
  Max. Load builds the spring at φmax. The two Loads options are
  described the other way round from their names on the page; the names
  are followed ("Calculate the Moments" types the forces). The page's
  curvature-correction text is the compression page's and names no
  method for a bent wire: the page's own k_f is offered as "Wahl", with
  DIN EN 13906-3's beside it and none. A design's loose pitch is the
  least the page allows, max(0.3 D, 1.2 d); design type 4 takes, on each
  wire, the least φ8 that leaves φ1 = φ8 − φh at least 2° (the page's
  "about 2°") and tries no other. The More option the
  page prints as "Design of Working Stoke Angle" is named "Design of
  Working Stroke Angle".
- **The deflection constant is the page's.** 3660 is kept, 0.19 % under
  the exact constant, because the page's coil count and its designs are
  built on it; the true helix turns 0.3 % (close-wound) to 1.1 % (t =
  7 mm) further than the page's φ, as validated above.
- **The allowable bending stress is a recommendation, not the page's.**
  The page asks for it and does not tabulate it; the database fills
  0.7 × the wire's typical tensile strength (DIN EN 13906-3's static
  allowance), to be replaced by the figure on the wire's certificate, as
  for the compression spring.
- **The arms are not checked against the parts around them.** Spring
  Mounting checks the loaded coil against the rod and the housing's
  diameter and length; where the arms go is for the model to show.
- **The Spring Reference Image is a key, drawn from a fixed spring.** It
  changes with the arm types, the direction of load and the coil
  direction, as the page says Inventor's does, but not with the wire,
  the lengths or the loads — the preview does.
- **Placement is recorded, not constrained**, as for the compression
  spring.

On the generated gear and cam solids: the **profiles** are validated above
without FreeCAD, which is where the geometry actually lives. The few lines
that hand those points to the modelling kernel — make a face, extrude it,
cut the bore — cannot run in a plain Python test, so they are not asserted
here. Rather than leave that unchecked, both builders work out the volume
the blank *ought* to have from the exact polygon area and print it beside
the volume the kernel reports, so the two are compared every time a solid
is made and any disagreement shows up in the summary the user is reading.
The root flank below the base circle is a **circular fillet solved tangent**
to the involute and the root circle, not the hob's trochoid: the trochoid
depends on the cutter rather than the gear, it is what a drawing specifies
anyway, and the two differ by a few hundredths of a millimetre. A shifted
pair's solids are correct gears at the correct centre distance, correctly
phased; zero-backlash contact for an arbitrary pair of shifts is not
claimed.
